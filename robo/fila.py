"""A fila que o Muse atende sozinho e as dúvidas que a pessoa responde no app. Sem rede: quem fala com o banco é o `banco` recebido.

O Filtrampo fica no centro: o Muse lê `fila.json`, trabalha em uma vaga por vez e conta o que fez por arquivo. A dúvida que só a
pessoa resolve vira pergunta no app, na própria vaga; quando ela responde, a vaga volta para a fila com as respostas.
Os arquivos levam só dados. As ordens que o Muse segue são as que a pessoa deu a ele (veja MUSE.md).
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import candidatura

# No banco, a dúvida é uma linha de `respostas` com este começo: vaga:<id da vaga>:<pergunta limpa>. O app usa o mesmo (docs/dados.js).
DUVIDA = "vaga:"
NOVA, COM_O_MUSE, ESPERANDO, CONTINUAR, REVISAO, TRAVOU = "nova", "com_o_muse", "esperando_a_pessoa", "continuar", "em_revisao", "travou"
# Liberada para enviar. Daqui ela nunca volta para a fila: sem confirmação, enviar de novo poderia duplicar a candidatura.
ENVIANDO, SEM_CONFIRMACAO, ENVIADA = "enviando", "sem_confirmacao", "enviada"
_PARADO = timedelta(minutes=30)  # sem notícia por esse tempo, o Muse foi interrompido: a vaga volta para a fila
_LIMITE_DE_DUVIDAS = 15
_LIMITE_DE_ANTERIORES = 60
_TIPOS = {"longo": "longo", "numero": "numero", "lista": "escolha", "escolha": "escolha"}


def chave_da_duvida(vaga_id, pergunta):
    return f"{DUVIDA}{vaga_id}:{candidatura.pergunta_limpa(pergunta)}"[:400]


def linhas_das_duvidas(vaga_id, duvidas):
    """As perguntas do Muse prontas para a tabela `respostas`. O que não dá para entender fica de fora."""
    linhas = {}
    for duvida in duvidas if isinstance(duvidas, list) else []:
        pergunta = " ".join(str(duvida.get("pergunta") or "").split())[:400] if isinstance(duvida, dict) else ""
        if not candidatura.pergunta_limpa(pergunta):
            continue
        opcoes = [str(o)[:200] for o in duvida.get("opcoes") or [] if str(o).strip()] if isinstance(duvida.get("opcoes") or [], list) else []
        opcoes = list(dict.fromkeys(opcoes)) if 1 < len(opcoes) <= 40 else []
        tipo = "escolha" if opcoes else _TIPOS.get(duvida.get("tipo"), "texto")
        chave = chave_da_duvida(vaga_id, pergunta)
        linhas.setdefault(chave, {"chave": chave, "pergunta": pergunta, "opcoes": opcoes, "tipo": "texto" if tipo == "escolha" and not opcoes else tipo})
    return list(linhas.values())[:_LIMITE_DE_DUVIDAS]


# ---------- Em que ponto está cada vaga, na pasta privada ----------

def _arquivo(pasta, codigo):
    return Path(pasta) / "muse" / f"{codigo}-estado.json"


def _gravar(arquivo, dados):
    """De uma vez, para o Muse nunca ler pela metade."""
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    provisorio = arquivo.with_suffix(".tmp")
    provisorio.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    provisorio.replace(arquivo)


def _ler(arquivo):
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def marcar(pasta, codigo, estado, agora=None):
    _gravar(_arquivo(pasta, codigo), {"estado": estado, "desde": (agora or datetime.now(timezone.utc)).isoformat()})


def guardado(pasta, codigo):
    """O último ponto gravado, sem olhar o tempo nem as respostas."""
    return _ler(_arquivo(pasta, codigo)).get("estado") or NOVA


def recomecar(pasta, codigo):
    """Pedido novo começa do zero."""
    _arquivo(pasta, codigo).unlink(missing_ok=True)


def estado(pasta, codigo, duvidas=(), agora=None):
    """duvidas: as linhas desta vaga no banco. Respondidas todas, a vaga volta para o Muse."""
    anotado = _ler(_arquivo(pasta, codigo))
    atual = anotado.get("estado") or NOVA
    if atual == ESPERANDO:
        return CONTINUAR if all(d.get("resposta") or d.get("dispensada") for d in duvidas) else ESPERANDO
    if atual in (COM_O_MUSE, ENVIANDO) and (agora or datetime.now(timezone.utc)) - datetime.fromisoformat(anotado["desde"]) > _PARADO:
        return CONTINUAR if atual == COM_O_MUSE else SEM_CONFIRMACAO
    return atual


def montar(pasta, vagas, duvidas, agora=None):
    """O conteúdo de fila.json. vagas: as que esperam o Muse, da mais antiga para a mais nova.

    `proxima` fica vazia enquanto ele trabalha em uma: uma vaga por vez, mesmo que duas tarefas agendadas se cruzem."""
    itens = []
    for vaga in vagas:
        codigo = vaga["chave"][:12]
        pacote = Path(pasta) / f"{codigo}-pacote.json"
        if not pacote.exists():
            continue
        dela = [d for d in duvidas if d["chave"].startswith(f"{DUVIDA}{vaga['id']}:")]
        ponto = estado(pasta, codigo, dela, agora)
        item = {"codigo": codigo, "titulo": vaga["titulo"], "empresa": vaga.get("empresa"), "estado": ponto, "pacote": str(pacote)}
        if ponto in (CONTINUAR, COM_O_MUSE) and dela:
            item["respostas_da_pessoa"] = [{"pergunta": d["pergunta"], "resposta": d["resposta"]} if d.get("resposta")
                                           else {"pergunta": d["pergunta"], "decida": True} for d in dela if d.get("resposta") or d.get("dispensada")]
        itens.append(item)
    ocupado = any(i["estado"] in (COM_O_MUSE, ENVIANDO) for i in itens)
    # Quem já respondeu está esperando: a vaga que continua passa na frente da nova.
    livres = sorted((i for i in itens if i["estado"] in (CONTINUAR, NOVA)), key=lambda i: i["estado"] != CONTINUAR)
    return {"proxima": livres[0]["codigo"] if livres and not ocupado else None, "vagas": itens}


def guardar(pasta, fila):
    """Só grava se mudou. Devolve True se gravou."""
    arquivo = Path(pasta) / "fila" / "fila.json"
    if _ler(arquivo) == fila:
        return False
    _gravar(arquivo, fila)
    return True


def anotar_erros(pasta, vaga, erros, agora=None):
    """O que o Muse contou que não funcionou, para quem conserta o Filtrampo ler depois. Devolve quantos entraram."""
    textos = [" ".join(e.split())[:500] for e in erros if isinstance(e, str) and e.strip()] if isinstance(erros, list) else []
    if textos:
        arquivo = Path(pasta) / "fila" / "erros.json"
        antigos = _ler(arquivo).get("erros") or []
        quando = (agora or datetime.now(timezone.utc)).isoformat()
        _gravar(arquivo, {"erros": (antigos + [{"em": quando, "vaga": f"{vaga['titulo']} · {vaga.get('empresa') or ''}", "erro": t} for t in textos])[-100:]})
    return len(textos)


_NUMERO = re.compile(r"^\s*\d{1,2}\s*[.)]\s+")


def anteriores(pasta):
    """[{pergunta, resposta, empresa}]: o que a pessoa respondeu no app e só valia para aquela vaga. É exemplo para o Muse adaptar."""
    return _ler(Path(pasta) / "fila" / "anteriores.json").get("respostas") or []


def _guardar_anteriores(pasta, respondidas, vaga):
    """Fica só na pasta privada. Dado sensível ligado a uma vaga não entra."""
    antigas = anteriores(pasta)
    novas = [{"pergunta": d["pergunta"], "resposta": d["resposta"], "empresa": vaga.get("empresa")} for d in respondidas
             if not candidatura._SENSIVEL.search(candidatura.pergunta_limpa(d["pergunta"]))]
    novas = [n for n in novas if n not in antigas]
    if novas:
        _gravar(Path(pasta) / "fila" / "anteriores.json", {"respostas": (antigas + novas)[-_LIMITE_DE_ANTERIORES:]})


def _guardar_respostas(banco, pasta, dela, vaga):
    """Assim que a pessoa responde, e não no fim: o que ela disse não se perde se a candidatura parar no meio."""
    respondidas = [d for d in dela if d.get("resposta")]
    novas = aprender(respondidas, vaga)
    if novas:
        ja = banco.respostas_prontas()
        faltam = {c: l for c, l in novas.items() if c not in ja}
        if faltam:
            banco.perguntar_no_app([{c: v for c, v in l.items() if c != "resposta"} for l in faltam.values()])
            banco.guardar_aprendidas({c: l["resposta"] for c, l in faltam.items()})
    _guardar_anteriores(pasta, [d for d in respondidas if not aprender([d], vaga)], vaga)


def aprender(respondidas, vaga):
    """{chave: linha} das dúvidas respondidas que servem iguais para outras vagas, inclusive as sensíveis: foi a pessoa quem respondeu, no app."""
    linhas = {}
    for d in respondidas:
        chave = d.get("resposta") and candidatura.chave_da_resposta({"rotulo": d["pergunta"], "tipo": "texto", "opcoes": []}, vaga, {}, dela=True)
        if chave and not chave.startswith(candidatura.DADO):
            linhas[chave] = {"chave": chave, "pergunta": _NUMERO.sub("", d["pergunta"]).rstrip(" *"), "tipo": d.get("tipo") or "texto", "resposta": d["resposta"],
                             "opcoes": opcoes if len(opcoes := d.get("opcoes") or []) > 1 else []}  # uma só era a sugestão do Muse para confirmar
    return linhas


def para_confirmar(vaga_id, itens):
    """A resposta que o Muse deduziu vira pergunta: a pessoa confirma ou muda, e em branco vale a dele.

    itens: [{"rotulo", "valor", "tipo", "opcoes"}]. No texto, a resposta dele vai como opção única, e o app a mostra já escrita."""
    linhas = {}
    for item in itens:
        opcoes = item.get("opcoes") or []
        opcoes = opcoes if 1 < len(opcoes) <= 40 else [item["valor"]]
        chave = chave_da_duvida(vaga_id, item["rotulo"])
        linhas[chave] = {"chave": chave, "pergunta": item["rotulo"].strip()[:400], "opcoes": opcoes, "tipo": "escolha" if len(opcoes) > 1 else _TIPOS.get(item.get("tipo"), "texto")}
    return list(linhas.values())


def atualizar(banco, pasta, agora=None):
    """Junta o banco e os arquivos em fila.json. Guarda o que a pessoa respondeu e só depois apaga a dúvida que já serviu."""
    ids = banco.candidaturas_do_muse()
    duvidas = banco.duvidas()
    if not ids and not duvidas:
        guardar(pasta, {"proxima": None, "vagas": []})
        return
    por_id = {v["id"]: v for v in banco.vagas_por_id(ids) if v["status"] == "aprovada"}
    vagas = [por_id[i] for i in ids if i in por_id]
    for vaga in vagas:
        codigo = vaga["chave"][:12]
        if guardado(pasta, codigo) == ENVIANDO and estado(pasta, codigo, (), agora) == SEM_CONFIRMACAO:
            marcar(pasta, codigo, SEM_CONFIRMACAO, agora)
            banco.situar_candidatura(vaga["id"], situacao="muse", faltam=0,
                                     recado="Não recebi a confirmação do envio. Confira no site antes de tentar de novo. Se foi enviada, toque em Já enviei.")
    guardar(pasta, montar(pasta, vagas, duvidas, agora))
    for id_ in {d["chave"].split(":")[1] for d in duvidas}:
        vaga, dela = por_id.get(id_), [d for d in duvidas if d["chave"].startswith(f"{DUVIDA}{id_}:")]
        respondeu = any(d.get("resposta") for d in dela)
        if respondeu and (dona := vaga or next(iter(banco.vagas_por_id([id_])), None)):
            _guardar_respostas(banco, pasta, dela, dona)
        if vaga is None:  # enviada, cancelada ou recusada
            banco.apagar_duvidas(id_)
            continue
        if estado(pasta, vaga["chave"][:12], dela, agora) == REVISAO:
            banco.apagar_duvidas(id_)
