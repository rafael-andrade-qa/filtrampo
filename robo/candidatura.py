"""Decide o que o bot escreve em cada campo de uma candidatura. Não abre navegador: isso fica em navegador.py.

Regra central: só fatos do currículo e respostas que a pessoa escreveu. Na dúvida, o campo fica em branco
e vai para a lista do que falta. Aceite de termos é sempre da pessoa.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import regras
from .texto import normalizar

# Cada dado e os nomes de campo que o pedem, já sem acento e pontuação. Só nome inteiro: "nome da mãe" não é "nome".
_CAMPOS = {
    "sobrenome": r"sobrenome|ultimo nome|last name|surname|family name|apellidos?",
    "primeiro_nome": r"primeiro nome|first name|given name",
    "nome": r"nome|nome completo|full name|name|your name|seu nome|seu nome completo|nombre|nombre completo",
    "email": r"(seu )?e ?mail|email address|endereco de e ?mail|correo( electronico)?",
    "telefone": r"(numero de )?(telefone|celular)( celular)?( com ddd)?|(mobile )?phone( number)?|telefono",
    "linkedin": r"(seu |your )?linkedin( url| profile| profile url)?|(qual e o )?(seu )?(url|link|perfil)( do| no)? linkedin",
    "github": r"(seu |your )?github( url| profile)?|(url|link|perfil)( do| no)? github",
    "portfolio": r"portfolio( url)?|(link do )?portfolio",
    "cidade": r"cidade|city|location city|localizacao cidade|current location|localizacao atual|cidade atual|cidade onde (voce )?mora",
    "pais": r"pais|country|pais de residencia|country of residence",
    "empresa_atual": r"empresa atual|current company|current employer",
}
_CAMPOS = {dado: re.compile(rf"(?:{padrao})") for dado, padrao in _CAMPOS.items()}
_CURRICULO = re.compile(r"(resume|cv|curriculo|curriculum)\b")
_NAO_E_CURRICULO = re.compile(r"\b(cover|carta|laudo|portfolio)\b")
_ATUAL = re.compile(r"\b(atual|atualmente|presente|hoje|present|current)\b")
_PAISES = {"brasil": ("Brasil", "Brazil")}
SITES = {"greenhouse.io": "Greenhouse", "lever.co": "Lever", "ashbyhq.com": "Ashby"}


def pergunta_limpa(rotulo):
    """O texto do campo sem asterisco nem marca de opcional."""
    texto = re.sub(r"\((optional|opcional)\)", " ", rotulo or "", flags=re.I)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#]+", " ", normalizar(texto))).strip()


def dados_da_pessoa(curriculo, extras=None):
    """Fatos do currículo mais o que ela escreveu em candidatura.json, que vale mais."""
    partes = curriculo["nome"].split()
    dados = {"nome": curriculo["nome"], "primeiro_nome": partes[0] if partes else "", "sobrenome": " ".join(partes[1:])}
    for contato in curriculo["contato"]:
        limpo = contato.strip()
        if re.fullmatch(r"\S+@\S+\.\S+", limpo):
            dados["email"] = limpo
        elif "linkedin.com/" in limpo.lower() or "github.com/" in limpo.lower():
            dados["linkedin" if "linkedin.com/" in limpo.lower() else "github"] = limpo if limpo.lower().startswith("http") else f"https://{limpo}"
        elif re.fullmatch(r"\+?[\d\s().-]{10,20}", limpo):
            dados["telefone"] = limpo
        elif normalizar(limpo) in _PAISES:
            dados["pais"] = limpo
        elif re.fullmatch(r"[^\d,/]{3,40}[,/-]\s*[A-Z]{2}", limpo):
            dados["cidade"] = limpo
    atuais = [e["empresa"] for e in curriculo["experiencias"] if _ATUAL.search(normalizar(e["periodo"]))]
    if len(atuais) == 1:  # com dois empregos ao mesmo tempo, quem escolhe é a pessoa
        dados["empresa_atual"] = atuais[0]
    dados.update({c: str(v).strip() for c, v in ((extras or {}).get("dados") or {}).items() if str(v or "").strip()})
    return dados


def respostas_prontas(extras):
    return {pergunta_limpa(p): str(r).strip() for p, r in ((extras or {}).get("perguntas") or {}).items() if str(r or "").strip()}


def opcao_certa(resposta, opcoes):
    """A opção igual à resposta. Parecida não serve: 'Sim' não é 'Sim, com visto'."""
    iguais = [o for o in opcoes if normalizar(o) == normalizar(resposta)]
    return iguais[0] if len(iguais) == 1 else None


def opcao_do_lugar(dado, valor, opcoes):
    """País e cidade vêm com complemento ('Brazil +55', 'Recife, Pernambuco, Brasil'). Se mais de uma serve, nenhuma."""
    partes = [normalizar(p) for p in re.split(r"[,/]|\s-\s", valor) if p.strip()]
    if not partes:
        return None
    if dado == "pais":
        nomes = [normalizar(n) for n in _PAISES.get(partes[0], (valor,))]
        servem = [o for o in opcoes if re.sub(r"[^a-z ]", "", normalizar(o)).strip() in nomes]
    else:
        servem = [o for o in opcoes if re.split(r"\s*[,/-]\s*", o.strip()) and normalizar(re.split(r"\s*[,/-]\s*", o.strip())[0]) == partes[0]]
        estado = _ESTADOS.get(partes[1], partes[1]) if len(partes) > 1 else None
        if estado:
            servem = [o for o in servem if re.search(rf"\b({re.escape(estado)}|{re.escape(partes[1])})\b", normalizar(o))]
    return servem[0] if len(servem) == 1 else None


_ESTADOS = dict(zip(
    "ac al ap am ba ce df es go ma mt ms mg pa pb pr pe pi rj rn rs ro rr sc sp se to".split(),
    ("acre", "alagoas", "amapa", "amazonas", "bahia", "ceara", "distrito federal", "espirito santo", "goias", "maranhao", "mato grosso",
     "mato grosso do sul", "minas gerais", "para", "paraiba", "parana", "pernambuco", "piaui", "rio de janeiro", "rio grande do norte",
     "rio grande do sul", "rondonia", "roraima", "santa catarina", "sao paulo", "sergipe", "tocantins")))


def decidir(campos, dados, prontas):
    """[(campo, valor ou None, dado)]. None quer dizer: falta a resposta da pessoa.

    Campo: {"n", "tipo", "rotulo", "obrigatorio", "opcoes"}. Tipos: texto, longo, numero, lista, busca, escolha, varias, aceite, arquivo.
    """
    tem_sobrenome = any(_CAMPOS["sobrenome"].fullmatch(pergunta_limpa(c["rotulo"])) for c in campos)
    curriculo_foi, saida = False, []
    for campo in campos:
        pergunta, tipo, valor, dado = pergunta_limpa(campo["rotulo"]), campo["tipo"], None, None
        if tipo == "arquivo":
            if not curriculo_foi and _CURRICULO.match(pergunta) and not _NAO_E_CURRICULO.search(pergunta):
                valor, dado, curriculo_foi = "curriculo", "curriculo", True
        elif tipo == "aceite":
            pass
        elif pergunta in prontas:
            valor = prontas[pergunta]
            if tipo in ("lista", "escolha", "varias"):
                valor = opcao_certa(valor, campo["opcoes"])
        elif tipo in ("texto", "longo", "busca", "lista"):
            dado = next((d for d, padrao in _CAMPOS.items() if padrao.fullmatch(pergunta)), None)
            if dado == "nome" and tem_sobrenome:
                dado = "primeiro_nome"
            if tipo in ("busca", "lista") and dado not in ("cidade", "pais"):
                dado = None
            valor = dados.get(dado)
            if valor and tipo == "lista":
                valor = opcao_do_lugar(dado, valor, campo["opcoes"])
        if tipo == "numero" and valor and not re.fullmatch(r"\d+([.,]\d+)?", valor):
            valor = None
        saida.append((campo, valor or None, dado))
    return saida


# ---------- Antes de abrir e depois de preencher ----------

def site_do_formulario(endereco):
    """Greenhouse, Lever ou Ashby; None para qualquer outro."""
    partes = urlsplit(endereco or "")
    host = (partes.hostname or "").lower()
    return next((nome for raiz, nome in SITES.items() if partes.scheme == "https" and (host == raiz or host.endswith("." + raiz))), None)


def endereco_do_formulario(link):
    """A página em que o formulário aparece. No Lever e no Ashby ele fica em um endereço próprio."""
    site, limpo = site_do_formulario(link), link.split("#")[0].split("?")[0].rstrip("/")
    if site == "Lever":
        return limpo if limpo.endswith("/apply") else limpo + "/apply"
    if site == "Ashby":
        return limpo if limpo.endswith("/application") else limpo + "/application"
    return link


def empresa_do_link(link):
    """O código da empresa no endereço, para conferir o bloqueio mesmo sem a vaga no app."""
    partes = urlsplit(link)
    codigo = (parse_qs(partes.query).get("for") or [""])[0]
    return codigo or next((p for p in partes.path.split("/") if p and p != "embed"), "")


def impedimento(vaga, bloqueio, ja_feitas):
    """O motivo para não candidatar, ou None. Bloqueio e repetição valem sempre."""
    if regras.empresa_bloqueada(vaga.get("empresa"), bloqueio) or regras.empresa_bloqueada(empresa_do_link(vaga["link"]), bloqueio):
        return "empresa bloqueada no seu cadastro"
    citada = regras.bloqueada_citada(vaga.get("descricao") or "", bloqueio)
    if citada:
        return "o anúncio cita uma empresa bloqueada no seu cadastro"
    if any(f.get("enviada_em") and (f["link"] == vaga["link"] or f.get("chave") == vaga["chave"]) for f in ja_feitas):
        return "você já se candidatou a esta vaga"
    return None


def registros(pasta):
    feitos = []
    for arquivo in sorted(Path(pasta).glob("*.json")):
        try:
            feitos.append(json.loads(arquivo.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return feitos


def registrar(pasta, vaga, preenchidos, faltam, pdf, enviada=False, agora=None):
    """Guarda o que foi escrito, para a pessoa conferir depois. Uma vaga, um arquivo."""
    quando = (agora or datetime.now(timezone.utc)).isoformat()
    arquivo = Path(pasta) / f"{vaga['chave'][:12]}.json"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    dados = {"vaga": vaga["titulo"], "empresa": vaga.get("empresa"), "link": vaga["link"], "chave": vaga["chave"], "curriculo": str(pdf),
             "preenchida_em": quando, "enviada_em": quando if enviada else None,
             "respostas": [{"pergunta": c["rotulo"], "resposta": v} for c, v in preenchidos],
             "faltam": [{"pergunta": c["rotulo"], "obrigatoria": c["obrigatorio"], "opcoes": c["opcoes"]} for c in faltam]}
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return arquivo
