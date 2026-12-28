"""Decide se uma vaga serve e que nota ela recebe. Sem rede e sem banco.

Uma vaga é um dicionário com: titulo, empresa, link, canal, descricao, local,
modalidade ('remoto', 'hibrido', 'presencial' ou None), pais, salario_max, publicada_em.
"""
import hashlib
import re
from datetime import datetime, timezone

from .texto import (compactar, esta_em_ingles, frases, maior_salario, normalizar, semelhanca)

_QA_CERTO = re.compile(
    r"\b(qa|sdet|quality assurance|quality engineer|test engineer|tester|testador|"
    r"testes? de software|testes automatizados|automacao de testes?|analista de testes?|"
    r"engenheir[oa] de testes?|qualidade de software|engenheir[oa] de qualidade de software)\b")
_QA_TALVEZ = re.compile(r"\b(analista|engenheir[oa]|especialista) (de |em |da )?(qualidade|testes?)\b")
_CONTEXTO_SOFTWARE = re.compile(
    r"\b(software|selenium|cypress|playwright|postman|scrum|casos de teste|testes automatizados)\b")
_ATENDIMENTO = re.compile(r"\b(support|suporte|atendimento|customer|call center|contact center|sac)\b")

# Textos da mesma empresa costumam repetir benefícios e apresentação; só quase idênticos são repetidos.
_LIMITE_REPETIDA, _LIMITE_MESMA_EMPRESA = 0.85, 0.97

_NIVEL_FORA =re.compile(
    r"\b(jr|junior|estagi[a-z]*|trainee|aprendiz|gerente|coordenador[a]?|head|diretor[a]?)\b")
_SENIOR = re.compile(r"\b(sr|senior|especialista|iii)\b")
_PLENO = re.compile(r"\b(pl|pleno|ii|mid level)\b")

_SO_PCD = re.compile(r"\bexclusiv[oa]s?\b.*\b(pcds?|pessoas? com defici)")

_DESEJAVEL = re.compile(r"\b(desejave(l|is)|diferencia(l|is)|sera um plus|e um plus|nice to have)\b")
_REMOTO = re.compile(r"\b(remot[oa]s?|remote|home office|anywhere)\b")
_REMOTO_TOTAL = re.compile(r"\b(100 remot[oa]|totalmente remot[oa]|full remote|remote first)\b")
_NAO_REMOTO = re.compile(
    r"\b(modelo|regime|trabalho|formato|forma|atuacao|vaga) (de trabalho )?(e )?"
    r"(100 |totalmente |integralmente )?(hibrid[oa]|presencial)\b")


# Usados só quando a fonte não informa o país (Greenhouse, Ashby e alertas).
_ACEITA_BRASIL = re.compile(
    r"\b(brasil|brazil|br|latam|latin america|america latina|south america|america do sul|americas|"
    r"worldwide|global|anywhere|sao paulo|rio de janeiro|belo horizonte|curitiba|porto alegre|florianopolis|"
    r"recife|campinas|brasilia|fortaleza|salvador)\b")
_LOCAL_FORA = re.compile(
    r"\b(argentina|buenos aires|chile|santiago|colombia|bogota|medellin|mexico|peru|lima|uruguay|uruguai|montevideo|"
    r"costa rica|ecuador|equador|united states|estados unidos|usa|us|new york|nova york|san francisco|miami|"
    r"washington|boston|chicago|austin|seattle|los angeles|canada|toronto|vancouver|"
    r"united kingdom|reino unido|uk|england|london|londres|ireland|irlanda|dublin|portugal|lisbon|lisboa|"
    r"spain|espanha|barcelona|madrid|germany|alemanha|berlin|munich|france|franca|paris|italy|italia|"
    r"netherlands|holanda|amsterdam|poland|polonia|romania|romenia|europe|europa|emea|apac|"
    r"india|bangalore|bengaluru|singapore|singapura|malaysia|japan|japao|tokyo|hong kong|china|philippines|"
    r"australia|sydney|israel|tel aviv|united arab emirates|emirados arabes|dubai)\b")


def local_fora_do_brasil(local):
    """Só descarta quando o local cita outro lugar e nada nele inclui o Brasil."""
    t = normalizar(local)
    return bool(_LOCAL_FORA.search(t)) and not _ACEITA_BRASIL.search(t)


_LOCAL_AMPLO = re.compile(
    r"\b(brasil|brazil|br|latam|latin america|america latina|south america|america do sul|americas|"
    r"worldwide|global|anywhere|todo o|qualquer lugar)\b")
DESCONTO_SEM_MODALIDADE = 1.0


def cita_cidade(local):
    """O local traz algo além de um país ou região ampla, como 'São Paulo, Brazil'."""
    return bool(_LOCAL_AMPLO.sub(" ", normalizar(local)).strip())


def nivel_da_vaga(titulo):
    t = normalizar(titulo)
    fora = {m.group() for m in _NIVEL_FORA.finditer(t)}
    if fora and fora <= {"jr", "junior"} and _PLENO.search(t):
        return "pleno"  # "QA Júnior/Pleno/Sênior" também aceita Pleno
    if fora:
        return "fora"
    if _SENIOR.search(t):
        return "senior"
    if _PLENO.search(t):
        return "pleno"
    return None


def contratos_da_vaga(texto):
    t = normalizar(texto)
    achados = []
    if re.search(r"\b(pj|pessoa juridica)\b", t):
        achados.append("PJ")
    if re.search(r"\bclt\b", t):
        achados.append("CLT")
    return achados


def piso_salarial(pisos, nivel, contratos):
    """Menor piso aplicável. Sem nível ou contrato definido, usa o mais baixo possível."""
    niveis = [nivel] if nivel in pisos else list(pisos)
    tipos = contratos or ["PJ", "CLT"]
    return min(pisos[n][c] for n in niveis for c in tipos)


def empresa_bloqueada(empresa, bloqueio):
    nome, junto = normalizar(empresa), compactar(empresa)
    if not nome:
        return None
    for item in bloqueio:
        if any(nome == normalizar(e) for e in item.get("nome_exato", [])):
            return item["nome"]
        for termo in item.get("contem", []):
            if re.search(rf"\b{re.escape(normalizar(termo))}\b", nome):
                return item["nome"]
            if len(compactar(termo)) >= 6 and compactar(termo) in junto:
                return item["nome"]
    return None


def bloqueada_citada(descricao, bloqueio):
    """Empresa bloqueada citada no texto: pode ser consultoria contratando para ela."""
    t = normalizar(descricao)
    for item in bloqueio:
        for termo in item.get("contem", []):
            if re.search(rf"\b{re.escape(normalizar(termo))}\b", t):
                return item["nome"]
    return None


def exige_ingles(descricao):
    """'sim', 'talvez' ou 'nao'."""
    resultado = "nao"
    for frase in frases(descricao):
        t = normalizar(frase)
        if not re.search(r"\b(ingles|english)\b", t):
            continue
        if _DESEJAVEL.search(t) or re.search(r"\bnao (e )?(exig|necess|obrig|precis)", t):
            continue
        if re.search(r"\b(fluente|fluencia|avancado|intermediario|obrigatori[oa]|conversacao|fluent|advanced)\b", t):
            return "sim"
        resultado = "talvez"
    return resultado


def modalidade_da_vaga(vaga):
    if vaga.get("modalidade"):
        return vaga["modalidade"]
    cabecalho = normalizar(f"{vaga.get('titulo', '')} {vaga.get('local', '')}")
    texto = normalizar(vaga.get("descricao", ""))
    if re.search(r"\bhibrid[oa]\b", cabecalho):
        return "hibrido"
    if re.search(r"\bpresencial\b", cabecalho):
        return "presencial"
    if _REMOTO.search(cabecalho) or _REMOTO_TOTAL.search(texto):
        return "remoto"
    if _NAO_REMOTO.search(texto):
        return "hibrido"
    if _REMOTO.search(texto):
        return "remoto"
    return None


def chave(vaga):
    """Identifica a mesma vaga vinda de canais diferentes."""
    if normalizar(vaga.get("empresa")):
        base = f"{compactar(vaga['empresa'])}|{normalizar(vaga['titulo'])}"
    else:
        base = vaga["link"].split("?")[0]
    return hashlib.sha1(base.encode()).hexdigest()


def padrao_da_habilidade(hab):
    return re.compile(r"\b(" + "|".join(re.escape(normalizar(s)) for s in hab["sinonimos"]) + r")(?![a-z0-9+#])")


def _requisitos(descricao, perfil, respostas):
    """Cruza o que a vaga pede com o que o currículo comprova."""
    lista = frases(descricao)
    normalizadas = [normalizar(f) for f in lista]
    # Depois de um título como "Diferenciais", as linhas seguintes são desejáveis.
    opcional, em_opcional = [], False
    for t in normalizadas:
        if len(t.split()) <= 4 and _DESEJAVEL.search(t):
            em_opcional = True
        elif len(t.split()) <= 5 and re.search(r"\b(requisitos|beneficios|responsabilidades|oferecemos|atividades)\b", t):
            em_opcional = False
        opcional.append(em_opcional or bool(_DESEJAVEL.search(t)))

    saida = []
    for hab in perfil["habilidades"]:
        padrao = padrao_da_habilidade(hab)
        onde = [i for i, t in enumerate(normalizadas) if padrao.search(t)]
        if not onde:
            continue
        nome = hab["nome"]
        situacao, prova = hab["situacao"], hab.get("prova", "")
        if respostas.get(nome) is not None and situacao != "atende":
            anos = respostas[nome]
            situacao = "atende" if anos > 0 else "falta"
            prova = f"Você informou {anos} ano{'s' if anos != 1 else ''}" if anos > 0 else "Você informou que não tem experiência"
        saida.append({"nome": nome, "situacao": situacao, "prova": prova,
                      "desejavel": all(opcional[i] for i in onde)})
    return saida


_VALOR = {"atende": 1.0, "parcial": 0.6, "falta": 0.0}


def avaliar(vaga, config, perfil, respostas=None, conhecidas=(), agora=None):
    """Devolve a vaga com status, nota, motivo, requisitos e avisos."""
    respostas = respostas or {}
    agora = agora or datetime.now(timezone.utc)
    descricao = vaga.get("descricao") or ""
    tudo = f"{vaga['titulo']}\n{vaga.get('local') or ''}\n{descricao}"
    titulo = normalizar(vaga["titulo"])
    nivel = nivel_da_vaga(vaga["titulo"])
    contratos = contratos_da_vaga(tudo)
    maximo = vaga.get("salario_max") or maior_salario(descricao)
    modalidade = modalidade_da_vaga(vaga)
    ingles = exige_ingles(descricao)
    avisos = []

    saida = dict(vaga, chave=chave(vaga), nivel=nivel if nivel != "fora" else None,
                 contrato="/".join(contratos) or None, salario_max=maximo, nota=None,
                 requisitos=[], avisos=avisos, preliminar=False)

    def descartar(motivo):
        return dict(saida, status="descartada", motivo=motivo)

    if not (_QA_CERTO.search(titulo) or
            (_QA_TALVEZ.search(titulo) and _CONTEXTO_SOFTWARE.search(normalizar(descricao)))):
        return descartar("Não é vaga de QA de software")
    # QA de atendimento avalia conversas com clientes. Sem descrição (alerta), fica para o dono decidir.
    if _ATENDIMENTO.search(titulo) and descricao and not _CONTEXTO_SOFTWARE.search(normalizar(descricao)):
        return descartar("Não é vaga de QA de software")
    bloqueada = empresa_bloqueada(vaga.get("empresa"), config["bloqueio"])
    if bloqueada:
        return descartar(f"Empresa bloqueada: {bloqueada}")
    if nivel == "fora":
        return descartar("Nível fora de Pleno e Sênior")
    if vaga.get("pais") and vaga["pais"].upper() not in ("BR", "BRA", "BRASIL", "BRAZIL"):
        return descartar("Vaga fora do Brasil")
    if not vaga.get("pais") and local_fora_do_brasil(vaga.get("local")):
        return descartar("Vaga fora do Brasil")
    if modalidade in ("hibrido", "presencial"):
        return descartar("Não é remota")
    if esta_em_ingles(descricao):
        return descartar("Anúncio em inglês")
    if ingles == "sim":
        return descartar("Exige inglês")
    if maximo is not None:
        piso = piso_salarial(config["pisos"], nivel, contratos)
        if maximo < piso:
            return descartar(f"Salário abaixo do mínimo (R$ {maximo:,.0f})".replace(",", "."))
    for outra in conhecidas:
        empresa = compactar(vaga.get("empresa"))
        mesma = bool(empresa) and empresa == compactar(outra.get("empresa"))
        limite = _LIMITE_MESMA_EMPRESA if mesma else _LIMITE_REPETIDA
        if outra.get("chave") != saida["chave"] and semelhanca(descricao, outra.get("descricao")) >= limite:
            return descartar(f"Parece a mesma vaga de {outra.get('empresa') or 'outra empresa'}")

    citada = bloqueada_citada(descricao, config["bloqueio"])
    if citada:
        avisos.append({"grave": True, "texto": f"O texto cita {citada}. Pode ser para essa empresa."})
    if _SO_PCD.search(titulo):
        avisos.append({"grave": True, "texto": "Vaga exclusiva para pessoas com deficiência."})
    if not normalizar(vaga.get("empresa")):
        avisos.append({"grave": True, "texto": "Empresa não informada. Confira o bloqueio antes de enviar."})
    # Alerta sem descrição não perde ponto: a falta de informação é do e-mail, não da vaga.
    desconto = 0
    if modalidade is None:
        texto = "Não diz se é remota."
        if descricao.strip() and cita_cidade(vaga.get("local")):
            desconto = DESCONTO_SEM_MODALIDADE
            texto = f"Não diz se é remota e cita {vaga['local'].strip()}. Perdeu 1 ponto."
        avisos.append({"grave": True, "texto": texto})
    if ingles == "talvez":
        avisos.append({"grave": False, "texto": "Cita inglês sem dizer o nível."})
    if maximo is None:
        avisos.append({"grave": False, "texto": "Salário não informado."})
    if not contratos:
        avisos.append({"grave": False, "texto": "Não diz se é PJ ou CLT."})

    requisitos = _requisitos(descricao, perfil, respostas)
    saida["requisitos"] = requisitos
    bonus = (0.4 if "PJ" in contratos else 0) + (0.3 if nivel else 0) + (0.3 if _recente(vaga, agora) else 0)
    if len(requisitos) >= 2:
        pesos = [0.5 if r["desejavel"] else 1.0 for r in requisitos]
        cobertura = sum(p * _VALOR[r["situacao"]] for p, r in zip(pesos, requisitos)) / sum(pesos)
        nota = 1 + 3 * cobertura + bonus
    else:
        saida["preliminar"] = True
        nota = 3.0 + bonus
        avisos.append({"grave": False, "texto": "Descrição curta demais. A nota é preliminar."})
    saida["nota"] = round(max(min(nota, 5) - desconto, 0), 1)

    if saida["nota"] < config["nota_minima"]:
        return descartar(f"Nota {saida['nota']} abaixo da mínima".replace(".", ","))
    return dict(saida, status="nova", motivo=_motivo(requisitos))


def _recente(vaga, agora):
    try:
        publicada = datetime.fromisoformat(vaga["publicada_em"])
    except (KeyError, TypeError, ValueError):
        return False
    if publicada.tzinfo is None:
        publicada = publicada.replace(tzinfo=timezone.utc)
    return (agora - publicada).total_seconds() <= 24 * 3600


def _motivo(requisitos):
    atende = [r["nome"] for r in requisitos if r["situacao"] == "atende"]
    falta = [r["nome"] for r in requisitos if r["situacao"] == "falta"]
    partes = []
    if atende:
        partes.append("Você comprova " + ", ".join(atende[:3]))
    if falta:
        partes.append("falta " + ", ".join(falta[:2]) if partes else "Falta " + ", ".join(falta[:2]))
    return "; ".join(partes) or "Abra para conferir os detalhes"


def perguntas_pendentes(vagas, perfil, respostas):
    """Habilidades que alguma vaga pede e o currículo só cita na lista de ferramentas."""
    perguntaveis = {h["nome"] for h in perfil["habilidades"] if h["situacao"] == "parcial"}
    nomes = {r["nome"] for v in vagas if v["status"] == "nova" for r in v["requisitos"]}
    return sorted(n for n in nomes & perguntaveis if n not in respostas)
