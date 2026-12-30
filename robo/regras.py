"""Decide se uma vaga serve e que nota ela recebe. Sem rede e sem banco.

Uma vaga é um dicionário com: titulo, empresa, link, canal, descricao, local,
modalidade ('remoto', 'hibrido', 'presencial' ou None), pais, salario_max, publicada_em.
"""
import hashlib
import re
from datetime import datetime, timezone

from . import cadastro
from .cadastro import cargo_de, padroes_do_titulo
from .texto import (compactar, esta_em_ingles, frases, idioma, maior_salario, normalizar, semelhanca)

FORA_DO_CARGO = "Não é vaga de "  # começo do motivo; estas nem vão para o banco
OUTRO_PAIS, INTERNACIONAL = "Vaga fora do Brasil", "Vaga internacional"
NAO_GRAVAR = (FORA_DO_CARGO, OUTRO_PAIS, INTERNACIONAL)

# Textos da mesma empresa costumam repetir benefícios e apresentação; só quase idênticos são repetidos.
_LIMITE_REPETIDA, _LIMITE_MESMA_EMPRESA = 0.85, 0.97

_LIDERANCA = re.compile(r"\b(gerente|coordenador[a]?|head|diretor[a]?)\b")
# Cargos com nome de chefia que não chefiam.
_NAO_LIDERA = re.compile(cadastro.expandir(
    r"\b(gerente~(contas?|projetos?|produtos?|programas?|relacionamento|negocios|comunidades?)|coordenadora?~(pedagogic[oa]|curso)|diretora?~arte)\b"))
_FLEXAO = re.compile(r"(?<=\w)\s?\((a|o|as|os|a/o|o/a)\)|(?<=[a-z])/(a|o)\b", re.I)  # "Vendedor(a)" e "Vendedor/a"
NIVEIS = {  # do mais baixo ao mais alto
    "estagio": re.compile(r"\b(estagi[a-z]*|trainee|aprendiz)\b"),
    "junior": re.compile(r"\b(jr|junior)\b"),
    "pleno": re.compile(r"\b(pl|pleno|ii|mid level)\b"),
    "senior": re.compile(r"\b(sr|senior|especialista|iii)\b"),
}
_NIVEIS_PADRAO = ("pleno", "senior")

# Vaga reservada a um grupo, dita no título ou em uma frase do anúncio que comece por isso.
# "Temos vagas afirmativas" e "aberta também a PCD" não reservam esta vaga.
_RESERVADA = re.compile(r"\b(exclusiv[oa]s?|afirmativ[oa]s?)\b")
_RESERVADA_NO_TEXTO = re.compile(
    r"^((esta|essa) (e )?(uma )?|a )?(vaga|oportunidade|posicao) (e |sera )?(uma )?(vaga )?(exclusiva|afirmativa)\b")
GRUPOS = {
    "negras": ("pessoas negras", re.compile(r"\b(negr[oa]s?|pret[oa]s?|pard[oa]s?)\b")),
    "indigenas": ("pessoas indígenas", re.compile(r"\bindigenas?\b")),
    "pcd": ("pessoas com deficiência", re.compile(r"\b(pcds?\b|pessoas? com defici)")),
    "mulheres": ("mulheres", re.compile(r"\bmulher(es)?\b")),
    "lgbt": ("pessoas LGBTQIA+", re.compile(r"\blgbt[a-z]*")),
    "50mais": ("pessoas 50+", re.compile(r"\b50( ?\+| anos)")),
}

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


_BRASILEIRO = re.compile(r"\b(brasil|brazil|br|sao paulo|rio de janeiro|belo horizonte|curitiba|porto alegre|florianopolis|recife|campinas|brasilia|fortaleza|salvador|"
                         r"goiania|manaus|vitoria|joinville|blumenau|maringa|londrina|uberlandia|ribeirao preto|sao jose dos campos|barueri|osasco|sorocaba|belem|joao pessoa|cuiaba|sp|rj|mg)\b")
_SEM_LUGAR = re.compile(r"\b(remot[oa]s?|remote|hybrid|hibrid[oa]|on ?site|presencial|home office|any location|full time)\b")
_AMPLO = re.compile(r"\b(latam|latin america|america latina|south america|america do sul|americas|worldwide|global|anywhere|mundo)\b")


def origem(vaga):
    """'brasil', 'mundo' (de fora, mas aceita quem mora aqui) ou 'fora' (só para quem mora em outro país)."""
    pais, local = (vaga.get("pais") or "").upper(), normalizar(vaga.get("local"))
    if pais and pais not in ("BR", "BRA", "BRASIL", "BRAZIL") or not pais and local_fora_do_brasil(vaga.get("local")):
        return "fora"
    lingua = idioma(vaga.get("descricao"))
    if lingua in (None, "pt"):
        return "brasil"
    # anúncio em outra língua que cita um lugar, e o lugar não é daqui
    if not pais and _SEM_LUGAR.sub(" ", local).strip() and not _BRASILEIRO.search(local) and not _AMPLO.search(local):
        return "fora"
    varios = _AMPLO.search(local) or (_BRASILEIRO.search(local) and _LOCAL_FORA.search(local))
    return "mundo" if varios else "brasil"


_LOCAL_AMPLO = re.compile(
    r"\b(brasil|brazil|br|latam|latin america|america latina|south america|america do sul|americas|"
    r"worldwide|global|anywhere|todo o|qualquer lugar)\b")
DESCONTO_SEM_MODALIDADE = 1.0


def cita_cidade(local):
    """O local traz algo além de um país ou região ampla, como 'São Paulo, Brazil'."""
    return bool(_LOCAL_AMPLO.sub(" ", normalizar(local)).strip())


def fora_da_cidade(local, cidade):
    """O local cita uma cidade, e não é a da pessoa. 'Curitiba, PR' vira só 'Curitiba' na comparação."""
    lugar = re.sub(r"\b(hibrid[oa]|presencial|remot[oa])\b", " ", normalizar(local))
    minha = normalizar(re.split(r"\s+-\s+|[,/(]", cidade or "")[0])
    return cita_cidade(lugar) and not re.search(rf"\b{re.escape(minha)}\b", lugar)


def nivel_da_vaga(titulo, aceitos=_NIVEIS_PADRAO):
    """O nível aceito que o título cita, 'fora' se só cita outros, ou None se não cita nenhum."""
    t = _NAO_LIDERA.sub(" ", normalizar(_FLEXAO.sub("", titulo)))
    if _LIDERANCA.search(t):
        return "fora"
    citados = [n for n, padrao in NIVEIS.items() if padrao.search(t)]
    servem = [n for n in citados if n in aceitos]
    if not servem:
        return "fora" if citados else None
    # "Júnior/Pleno/Sênior" é vaga aberta a vários níveis: vale o menor aceito
    return servem[0] if "junior" in citados else servem[-1]


def grupos_da_vaga(titulo, descricao=""):
    """Grupos a que o título ou o anúncio reserva a vaga."""
    textos = [t for t in [normalizar(titulo)] if _RESERVADA.search(t)]
    textos += [t for t in map(normalizar, frases(descricao)) if _RESERVADA_NO_TEXTO.search(t)]
    return [g for g, (_, padrao) in GRUPOS.items() if any(padrao.search(t) for t in textos)]


def contratos_da_vaga(texto):
    t = normalizar(texto)
    achados = []
    if re.search(r"\b(pj|pessoa juridica)\b", t):
        achados.append("PJ")
    if re.search(r"\bclt\b", t):
        achados.append("CLT")
    return achados


def piso_salarial(pisos, nivel, contratos, aceitos=_NIVEIS_PADRAO):
    """Menor piso aplicável. Sem nível ou contrato definido, usa o mais baixo possível. Piso vazio vale zero."""
    niveis = [nivel] if nivel else aceitos
    tipos = contratos or ["PJ", "CLT"]
    return min((pisos.get(n) or {}).get(c) or 0 for n in niveis for c in tipos)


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
        if respostas.get(nome) is not None and situacao != "atende" and not hab.get("desligada"):
            anos = respostas[nome]
            situacao = "atende" if anos > 0 else "falta"
            prova = f"Você informou {anos} ano{'s' if anos != 1 else ''}" if anos > 0 else "Você informou que não tem experiência"
        saida.append({"nome": nome, "situacao": situacao, "prova": prova,
                      "desejavel": all(opcional[i] for i in onde)})
    return saida


_VALOR = {"atende": 1.0, "parcial": 0.6, "falta": 0.0}


def titulo_limpo(titulo):
    return normalizar(_FLEXAO.sub("", titulo))


# ---------- O assunto do título ----------

_LIGA = frozenset("de da do das dos e em para com a o the of and for in with na no".split())
# Palavras de título que não dizem o assunto da vaga: função, nível, modelo, contrato e chamada.
_GENERICA = frozenset("""analista analistas especialista tecnico tecnica engenheiro engenheira engineer analyst specialist desenvolvedor desenvolvedora developer consultor consultora assistente auxiliar
    coordenador coordenadora lider lead tech pessoa profissional junior jr pleno pl senior sr i ii iii iv mid level middle estagio trainee remoto remota remote hibrido hibrida hybrid presencial home office
    anywhere brasil brazil latam clt pj cooperado freelancer temporario temporaria contract full part time vaga vagas banco talentos talento pool oportunidade afirmativa exclusiva pcd pessoas deficiencia mulheres urgente novo nova
    squad area projeto projetos cliente segmento portugues portuguese qa quality assurance qualidade teste testes test testing tester software sistema sistemas ti
    automacao automation automatizado automatizada automatizados automatizador automatizadora manual manuais funcional funcionais""".split())


def assunto(vaga, area):
    """O que o título tem de próprio e o anúncio repete: "QA Salesforce" -> ["salesforce"]. É o centro da vaga, mesmo fora do dicionário da área."""
    partes = re.split(r"[()|,;:/]|\s[-–—]\s", re.sub(r"\[[^\]]*\]|\([ao]s?\)", " ", vaga.get("titulo") or ""))
    titulo = " | ".join(titulo_limpo(p) for p in partes)
    for padrao in padroes_do_titulo(None, area):
        titulo = padrao.sub(" | ", titulo)
    fora = _GENERICA | set(normalizar(f"{vaga.get('empresa') or ''} {vaga.get('local') or ''}").split())
    anuncio, grupos = set(normalizar(vaga.get("descricao")).split()), [[]]
    for palavra in titulo.split():
        if palavra in _LIGA:
            if grupos[-1]:
                grupos[-1].append(palavra)
        elif palavra in fora or palavra.isdigit() or len(palavra) < 2 or palavra not in anuncio:
            grupos.append([])
        else:
            grupos[-1].append(palavra)
    achados = []
    for grupo in grupos:
        while grupo and grupo[-1] in _LIGA:
            grupo.pop()
        if grupo:
            achados.append(" ".join(grupo))
    return list(dict.fromkeys(achados))


def _como_no_titulo(termo, titulo):
    """O termo com as maiúsculas e os acentos do título."""
    palavras, n = titulo.split(), len(termo.split())
    return next((" ".join(palavras[i:i + n]).strip("()[],;:|/-") for i in range(len(palavras)) if normalizar(" ".join(palavras[i:i + n])) == termo), termo)


# Ramo do cliente: conhecer ajuda, mas não é o que a vaga exige de quem testa.
_RAMO = frozenset("""financeiro financeira financas bancario bancaria banking varejo varejista mineracao saude hospitalar seguros seguradora educacao educacional industria industrial agro agronegocio
    logistica telecom telecomunicacoes energia governo publico juridico imobiliario ecommerce pagamentos""".split())


def assunto_que_falta(vaga, area, perfil, respostas):
    """O centro da vaga, com as letras do título, se nada dele está no currículo. Sem currículo, não dá para dizer."""
    if not perfil.get("palavras"):
        return []
    centrais = [t for t in assunto(vaga, area) if not set(t.split()) - _LIGA <= _RAMO]
    tem = [padrao_da_habilidade(h) for h in perfil["habilidades"]
           if not h.get("desligada") and (h["situacao"] != "falta" or (respostas.get(h["nome"]) or 0) > 0)]
    faltam = [t for t in centrais if not set(t.split()) - _LIGA <= perfil["palavras"] and not any(p.search(t) for p in tem)]
    return [_como_no_titulo(t, vaga["titulo"]) for t in faltam] if len(faltam) == len(centrais) else []


# ---------- Avaliação ----------

_RESERVA = re.compile(r"\b(banco|pool|pipe|pipeline) de (talentos|curriculos)\b|\btalent pool\b")
_FORMANDO_RESERVA = re.compile(r"\b(formando|criando|montando|construindo|para (o )?nosso) (um |o |nosso )?(novo )?(banco|pool|pipe|pipeline) de (talentos|curriculos)\b")
_NIVEL_NO_TEXTO = re.compile(r"(?:senioridade|nivel(?: da vaga| do cargo| de senioridade| hierarquico)?) (?=(?:estagi|trainee|jr|junior|pl|pleno|sr|senior|especialista))(.+)")
DESCONTO_DO_ASSUNTO = 1.0
TEXTO_CURTO = 400  # letras; abaixo disso o anúncio não diz o bastante para julgar
POUCOS_REQUISITOS = 3


def nivel_no_texto(descricao, aceitos=_NIVEIS_PADRAO):
    """O nível de uma linha como "Senioridade: Júnior". Vale só quando o título não diz."""
    for frase in frases(descricao):
        achado = _NIVEL_NO_TEXTO.fullmatch(normalizar(frase))
        if achado and len(achado[1].split()) <= 4:
            return nivel_da_vaga(achado[1], aceitos)
    return None


def avaliar(vaga, config, perfil, respostas=None, conhecidas=(), agora=None):
    """Devolve a vaga com status, nota, motivo, requisitos e avisos."""
    respostas = respostas or {}
    agora = agora or datetime.now(timezone.utc)
    descricao = vaga.get("descricao") or ""
    tudo = f"{vaga['titulo']}\n{vaga.get('local') or ''}\n{descricao}"
    titulo = titulo_limpo(vaga["titulo"])
    # Sem cadastro, valem as preferências do dono do projeto: remoto, Pleno ou Sênior, PJ ou CLT, sem inglês.
    aceitos = config.get("niveis") or _NIVEIS_PADRAO
    modelos = config.get("modelos") or ["remoto"]
    meus_contratos = config.get("contratos") or ["PJ", "CLT"]
    meu_ingles = config.get("ingles") or "nao"
    meus_grupos = config.get("grupos") or []
    cargo = cargo_de(config)
    certo, talvez = padroes_do_titulo(config.get("termos"), cargo)
    fala_da_area = cargo["contexto"].search(normalizar(descricao))
    nivel = nivel_da_vaga(vaga["titulo"], aceitos) or nivel_no_texto(descricao, aceitos)
    contratos = contratos_da_vaga(tudo)
    maximo = vaga.get("salario_max") or maior_salario(descricao)
    modalidade = modalidade_da_vaga(vaga)
    ingles = exige_ingles(descricao)
    de_onde = origem(vaga)
    avisos = []

    saida = dict(vaga, chave=chave(vaga), nivel=nivel if nivel != "fora" else None,
                 contrato="/".join(contratos) or None, salario_max=maximo, nota=None,
                 requisitos=[], avisos=avisos, preliminar=False, modalidade=modalidade, internacional=de_onde == "mundo")

    def descartar(motivo):
        return dict(saida, status="descartada", motivo=motivo)

    if cargo["fora"].search(titulo) or not (certo.search(titulo) or (talvez.search(titulo) and fala_da_area)):
        return descartar(FORA_DO_CARGO + cargo["nome"])
    # Sem descrição (alerta), fica para a pessoa decidir.
    if cargo["engano"].search(titulo) and descricao and not fala_da_area:
        return descartar(FORA_DO_CARGO + cargo["nome"])
    bloqueada = empresa_bloqueada(vaga.get("empresa"), config["bloqueio"])
    if bloqueada:
        return descartar(f"Empresa bloqueada: {bloqueada}")
    if nivel == "fora":
        return descartar("Nível fora do que você procura")
    if de_onde == "fora":
        return descartar(OUTRO_PAIS)
    if de_onde == "mundo" and config.get("onde") != "fora":
        return descartar(INTERNACIONAL)
    if modalidade and modalidade not in modelos:
        return descartar("Não é remota" if modelos == ["remoto"] else "Modelo de trabalho fora do que você procura")
    if modalidade in ("hibrido", "presencial") and fora_da_cidade(vaga.get("local"), config.get("cidade")):
        return descartar("Fora da sua cidade")
    servem = [c for c in contratos if c in meus_contratos]
    if contratos and not servem:
        return descartar(f"Só contrata {'/'.join(contratos)}")
    if meu_ingles == "nao" and esta_em_ingles(descricao):
        return descartar("Anúncio em inglês")
    if meu_ingles != "conversa" and ingles == "sim":
        return descartar("Exige inglês")
    # Só vê vaga afirmativa quem marcou o grupo dela. O app esconde estes motivos até das descartadas.
    grupos = grupos_da_vaga(vaga["titulo"], descricao)
    reservada = "Vaga exclusiva para " + ", ".join(GRUPOS[g][0] for g in grupos)
    if grupos and not set(grupos) & set(meus_grupos):
        return descartar(reservada)
    sem_grupo = not grupos and re.search(r"\bafirmativa\b", titulo)
    if sem_grupo and not meus_grupos:
        return descartar("Vaga afirmativa")
    if maximo is not None:
        piso = piso_salarial(config["pisos"], nivel, servem or meus_contratos, aceitos)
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
    if grupos:
        avisos.append({"grave": False, "texto": f"{reservada}."})
    if sem_grupo:
        avisos.append({"grave": True, "texto": "Vaga afirmativa. Confira para qual grupo."})
    if not normalizar(vaga.get("empresa")):
        avisos.append({"grave": True, "texto": "Empresa não informada. Confira o bloqueio antes de enviar."})
    if _RESERVA.search(titulo) or _FORMANDO_RESERVA.search(normalizar(descricao)):
        avisos.append({"grave": True, "texto": "Banco de talentos: pode não haver vaga aberta agora."})
    # Alerta sem descrição não perde ponto: a falta de informação é do e-mail, não da vaga.
    desconto = 0
    if modalidade is None and modelos != ["remoto"]:
        avisos.append({"grave": True, "texto": "Não diz se é remota, híbrida ou presencial."})
    elif modalidade is None:
        texto = "Não diz se é remota."
        if descricao.strip() and cita_cidade(vaga.get("local")):
            desconto = DESCONTO_SEM_MODALIDADE
            texto = f"Não diz se é remota e cita {vaga['local'].strip()}. Perdeu 1 ponto."
        avisos.append({"grave": True, "texto": texto})
    falta_o_assunto = assunto_que_falta(vaga, cargo, perfil, respostas)
    if falta_o_assunto:
        desconto += DESCONTO_DO_ASSUNTO
        avisos.append({"grave": True, "texto": f"Vaga centrada em {', '.join(falta_o_assunto)}, que não está no seu currículo. Perdeu 1 ponto."})
    if de_onde == "mundo":
        avisos.append({"grave": False, "texto": "Vaga de fora do Brasil que aceita quem mora aqui." + (" O anúncio é em espanhol." if idioma(descricao) == "es" else "")})
    if ingles == "talvez":
        avisos.append({"grave": False, "texto": "Cita inglês sem dizer o nível."})
    if maximo is None:
        avisos.append({"grave": False, "texto": "Salário não informado."})
    if not contratos:
        avisos.append({"grave": False, "texto": "Não diz se é PJ ou CLT."})

    requisitos = _requisitos(descricao, perfil, respostas)
    saida["requisitos"] = requisitos
    bonus = (0.4 if "PJ" in contratos else 0) + (0.3 if nivel else 0) + (0.3 if _recente(vaga, agora) else 0)
    if requisitos and all(r["situacao"] == "falta" for r in requisitos):
        bonus = 0  # PJ, nível e data não salvam a vaga em que nada combina
    curto = len(descricao.strip()) < TEXTO_CURTO
    if len(requisitos) >= 2 or (requisitos and not curto):
        pesos = [0.5 if r["desejavel"] else 1.0 for r in requisitos]
        # Em anúncio longo, poucos requisitos reconhecidos provam pouco: o que falta para o mínimo conta pela metade.
        duvida = 0 if curto else max(0, POUCOS_REQUISITOS - sum(pesos))
        cobertura = (sum(p * _VALOR[r["situacao"]] for p, r in zip(pesos, requisitos)) + 0.5 * duvida) / (sum(pesos) + duvida)
        nota = 1 + 3 * cobertura + bonus
    else:
        saida["preliminar"] = True
        nota = 3.0 + (bonus if curto else 0)
        avisos.append({"grave": False, "texto": "Descrição curta demais. A nota é preliminar." if curto else "Não reconheci o que a vaga pede. A nota é preliminar: leia o anúncio."})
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
