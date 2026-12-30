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
    "email": r"(seu )?(melhor )?e ?mail|email address|endereco de e ?mail|correo( electronico)?",
    "telefone": r"(numero de )?(telefone|celular)( celular)?( com ddd)?|(mobile )?phone( number)?|telefono",
    "linkedin": r"(seu |your )?linkedin( url| profile| profile url)?|(qual e o )?(seu )?(url|link|perfil)( do| no)? linkedin",
    "github": r"(seu |your )?github( url| profile)?|(url|link|perfil)( do| no)? github",
    "portfolio": r"portfolio( url)?|(link do )?portfolio",
    "cidade": r"cidade|city|location city|localizacao cidade|current location|localizacao atual|cidade atual|cidade onde (voce )?mora",
    "pais": r"pais|country|pais de residencia|country of residence",
    "empresa_atual": r"empresa atual|current company|current employer",
    "origem": r"(como|onde|por onde) (voce )?(ficou sabendo|soube|tomou conhecimento|encontrou|viu|conheceu) (d?essa|d?esta|da|a|sobre esta|sobre a) (vaga|oportunidade)"
              r"|how did you (hear|find out|learn) about (this|our) (job|role|position|opportunity|job opening|opening)",
    "ingles": r"(qual )?(e )?(o )?(seu )?nivel (de |do |no |em )?(ingles|(fluencia|proficiencia)( em| no| na lingua)? ingles[a]?)"
              r"|(what is your )?(level of english( proficiency)?|english( proficiency)? level|english proficiency)",
    "inicio": r"(qual )?(e )?(a )?(sua )?disponibilidade (de|para) (inicio|comecar)( imediato)?|(a partir de )?quando (voce )?(pode|poderia) (comecar|iniciar)"
              r"|when can you start|(what is your )?(earliest|available) start date",
}
_CAMPOS = {dado: re.compile(rf"(?:{padrao})") for dado, padrao in _CAMPOS.items()}
_PRETENSAO = re.compile(r"(?:qual )?(?:e )?(?:a )?(?:sua )?(?:pretensao|expectativa) salarial(?: mensal)?(?: em reais)?(?: (?:como |em |no regime |para )?(?P<contrato>pj|clt))?(?: r)?"
                        r"(?: para (?:esta|essa|a) (?:posicao|vaga))?")
_ANOS = re.compile(r"(?:ha )?quantos anos (?:de experiencia )?(?:voce )?(?:tem |possui |trabalha |atua )?(?:de experiencia )?(?:com|em|usando) (?P<o_que>.+)"
                   r"|how many years (?:of experience )?(?:do you have )?(?:of experience )?(?:with|in|using) (?P<o_que_en>.+)")
NIVEIS_DE_INGLES = ("Não falo", "Básico", "Intermediário", "Avançado", "Fluente")  # iguais aos de docs/respostas.js
INGLES = {"nao falo": ("nao falo", "nao falo ingles", "nenhum", "sem ingles", "nao possuo", "none", "i don t speak english"), "basico": ("basico", "basic"),
          "intermediario": ("intermediario", "intermediate"), "avancado": ("avancado", "advanced"), "fluente": ("fluente", "fluent")}
NOMES_DO_CADASTRO = {"remoto": "Remoto", "hibrido": "Híbrido", "presencial": "Presencial", "estagio": "Estágio", "junior": "Júnior", "pleno": "Pleno", "senior": "Sênior"}
DADO = "dado:"  # no banco, a chave de um dado; as outras chaves são a pergunta já limpa
_DO_APP = ("telefone", "cidade", "linkedin", "github", "portfolio", "ingles", "inicio", "pretensao_pj", "pretensao_clt")
# O bot e o Muse não deduzem nem perguntam por conta própria. Só vira resposta pronta se a pessoa responder no app (`dela`).
_SENSIVEL = re.compile(r"\b(raca|cor|etnia|etnico|race|racial|ethnic\w*|color|genero|gender|sexo|sex\w*|orienta\w+|pronom\w+|pronoun\w*|trans\w*|cis\w*|lgbt\w*|deficien\w+|pcd|disabilit\w*|"
                       r"neurodiver\w+|acessibilidade|adaptac\w+|accessibility|accommodation|laudo|saude|health|doenca|gestante|gravid\w+|religi\w+|sindica\w+|politic\w+|veteran\w*|"
                       r"cpf|rg|cnh|passaporte|passport|pis|ssn|nascimento|birth\w*|idade|age|mae|pai|filh\w+|estado civil|marital|endereco|address|cep|zip|antecedentes|criminal|"
                       r"demogra\w+|diversidade|diversity|autodeclar\w+|declare)\b")
# Nem respondido no app se guarda: número de documento, nome dos pais e antecedentes.
_DOCUMENTO = re.compile(r"\b(cpf|rg|cnh|passaporte|passport|pis|ssn|mae|pai|antecedentes|criminal)\b")
# A resposta muda de uma empresa ou vaga para outra, ou só faz sentido junto da pergunta de cima.
_SO_DESTA_VAGA = re.compile(r"^(se (sim|respond\w+|voce)|caso|if)\b|\b(anterior|acima|abaixo|previous|above|below|noss[oa]s?|nos|conosco|gente|aqui|here|our|us|we|est[ae]|ess[ae]|dest[ae]|dess[ae]|nest[ae]|this|these|"
                            r"por que|porque|why|motiv\w+|excites?|interes\w+|joining|indic\w+|refer\w+|parent\w+|relatives?|conhece alguem|funcionari\w+|colaborador\w*|empresa|company|employ\w+|"
                            r"cargo|posicao|position|vaga|role|escola|school|data|date|presencial|hibrid[oa]|authoriz\w+|sponsor\w*|visa|onsite|on site|hybrid|office|escritorio|location|relocat\w+|pais onde|country|"
                            r"pretensao|expectativa|salary|compensation|conhecimento sobre|hear about|concord\w+|consent\w*|autorizo|agree|acknowledge|declaro|confirm\w*|privac\w+|termos|terms|lei|leis)\b")
_CURRICULO = re.compile(r"(?:anexar )?(resume|cv|curriculo|curriculum)\b")
_NAO_E_CURRICULO = re.compile(r"\b(cover|carta|laudo|portfolio)\b")
_ATUAL = re.compile(r"\b(atual|atualmente|presente|hoje|present|current)\b")
_PAISES = {"brasil": ("Brasil", "Brazil")}
SITES = {"greenhouse.io": "Greenhouse", "lever.co": "Lever", "ashbyhq.com": "Ashby"}
# Sites em que a pessoa entra na conta dela, e a candidatura passa por mais de uma página.
COM_CONTA = {"solides.com.br": "Sólides", "gupy.io": "Gupy"}
AVISO_DA_CONTA = {
    "Sólides": "Aberta no computador. Entre na sua conta e clique em Quero me candidatar. Atenção: na Sólides esse clique já pode enviar.",
    "Gupy": "Aberta no computador. Entre na sua conta e toque em Candidatar-se. Eu acompanho as perguntas."}
# Anúncio que abre no navegador da pessoa: o site recusa janela controlada por programa, ou ela já está na conta lá.
ANUNCIO_FORA = {"himalayas.app": "Himalayas", "linkedin.com": "LinkedIn", "indeed.com": "Indeed"}
AVISO_DO_ANUNCIO = "O anúncio abriu no computador. Clique em Apply now ou Candidatar-se, copie o endereço da página da empresa e cole na janela do bot."
_NAO_E_EMPRESA = ("www", "perfil", "auth", "portal", "login", "vagas", "app")
# Fora da pré-candidatura, nome, e-mail e cidade já são os da conta, e um campo "Nome" pode ser do curso ou de quem indicou.
_DA_CONTA = ("nome", "primeiro_nome", "sobrenome", "email", "cidade", "pais", "empresa_atual")


def pergunta_limpa(rotulo):
    """O texto do campo sem asterisco, marca de opcional nem o número da pergunta ("1. ")."""
    texto = re.sub(r"\((optional|opcional)\)|^\s*\d{1,2}\s*[.)]\s+", " ", rotulo or "", flags=re.I)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#]+", " ", normalizar(texto))).strip()


INGLES_DO_CADASTRO = {"nao": "Não falo", "le": "Intermediário", "conversa": "Intermediário"}  # como em docs/dados.js
_INGLES_NO_CURRICULO = re.compile(r"\bingles[^a-z0-9\n]{1,4}(?:nivel )?(basico|intermediario|avancado|fluente)\b")
_CIDADE = re.compile(r"[^\d,/]{3,40}[,/-]\s*[A-Z]{2}")


def ja_informado(config, curriculo, vaga):
    """O que o cadastro já responde, para não perguntar de novo. As regras são as de jaInformado, em docs/dados.js.

    A pretensão é o salário mínimo do nível da vaga. Se o título não diz o nível, vale o maior, para não pedir menos."""
    sabido, config = {}, config or {}
    if _CIDADE.fullmatch((config.get("cidade") or "").strip()):
        sabido["cidade"] = config["cidade"].strip()
    texto = "\n".join(normalizar(t) for t in [*(curriculo.get("formacao") or []), *(curriculo.get("competencias") or [])])
    dito = _INGLES_NO_CURRICULO.search(texto)
    nivel = next((n for n in NIVEIS_DE_INGLES if dito and normalizar(n) == dito[1]), None) or INGLES_DO_CADASTRO.get(config.get("ingles"))
    if nivel:
        sabido["ingles"] = nivel
    aceitos = config.get("niveis") or list(config.get("pisos") or {})
    da_vaga = regras.nivel_da_vaga((vaga or {}).get("titulo") or "", aceitos)
    for contrato in ("PJ", "CLT"):
        valores = {n: ((config.get("pisos") or {}).get(n) or {}).get(contrato) or 0 for n in aceitos}
        valores = {n: v for n, v in valores.items() if 1000 <= v <= 99999}
        if valores:
            sabido[f"pretensao_{contrato.lower()}"] = str(int(valores.get(da_vaga) or max(valores.values())))
    return sabido


def dados_da_pessoa(curriculo, respostas=None, vaga=None, anos=None, config=None):
    """Fatos do currículo, do cadastro e da vaga, mais o que a pessoa escreveu em Respostas prontas, que vale mais.

    respostas: {chave: resposta}, da tabela `respostas`. anos: {habilidade: anos}, da tabela `perguntas`. config: o cadastro.
    """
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
        elif _CIDADE.fullmatch(limpo):
            dados["cidade"] = limpo
    atuais = [e["empresa"] for e in curriculo["experiencias"] if _ATUAL.search(normalizar(e["periodo"]))]
    if len(atuais) == 1:  # com dois empregos ao mesmo tempo, quem escolhe é a pessoa
        dados["empresa_atual"] = atuais[0]
    vaga = vaga or {}
    if vaga.get("canal") in ("LinkedIn", "Indeed", "Himalayas", "Jobicy", "Gupy", "Sólides"):
        dados["origem"] = vaga["canal"]
    dados.update(ja_informado(config, curriculo, vaga))
    # O que ela aceita e procura vai para o Muse; o bot não escreve isso em campo nenhum.
    dados.update({campo: ", ".join(NOMES_DO_CADASTRO.get(v, v) for v in ([valor] if isinstance(valor, str) else valor))
                  for campo in ("contratos", "modelos", "niveis", "cargo") if (valor := (config or {}).get(campo))})
    dados["contrato"] = {"PJ": "pj", "CLT": "clt"}.get(vaga.get("contrato"))
    dados["anos"] = {pergunta_limpa(h): str(n) for h, n in (anos or {}).items()}
    dados.update({c.removeprefix(DADO): r.strip() for c, r in (respostas or {}).items() if c.startswith(DADO) and (r or "").strip()})
    sigla = normalizar(re.split(r"[,/-]", dados.get("cidade") or "")[-1])
    if sigla in _ESTADOS and (sigla not in _TAMBEM_NOS_EUA or re.match(r"\+\s*55", dados.get("telefone") or "")):  # "Recife, PE" já diz o país
        dados.setdefault("pais", "Brasil")
    return dados


def respostas_prontas(respostas):
    """As respostas a perguntas de formulário, pela pergunta já limpa. A dúvida de uma vaga só ("vaga:") não serve para as outras."""
    return {c: r.strip() for c, r in (respostas or {}).items() if not c.startswith((DADO, "vaga:")) and (r or "").strip()}


def menor_pretensao(dados):
    """Sem saber se é PJ ou CLT, vale o menor valor que a pessoa informou: a ideia é chegar a mais entrevistas."""
    valores = [v for v in (dados.get("pretensao_pj"), dados.get("pretensao_clt")) if (v or "").isdigit()]
    return min(valores, key=int, default=None)


def dado_pedido(pergunta, dados):
    """(dado, valor) que a pergunta pede, ou (None, None)."""
    for dado, padrao in _CAMPOS.items():
        if padrao.fullmatch(pergunta):
            return dado, dados.get(dado)
    pretensao = _PRETENSAO.fullmatch(pergunta)
    if pretensao:
        contrato = pretensao["contrato"] or dados.get("contrato")
        return (f"pretensao_{contrato}", dados.get(f"pretensao_{contrato}")) if contrato else ("pretensao", menor_pretensao(dados))
    anos = _ANOS.fullmatch(pergunta)
    habilidade = anos and (anos["o_que"] or anos["o_que_en"])
    if habilidade in dados.get("anos", {}):
        return "anos", dados["anos"][habilidade]
    return None, None


def opcao_de_ingles(nivel, opcoes):
    """'Avançado' serve em 'Advanced' e em 'Avançado: participo de reuniões'. Se mais de uma serve, nenhuma."""
    nomes = INGLES.get(normalizar(nivel), ())
    servem = [o for o in opcoes if pergunta_limpa(re.split(r"[.:;(,/–-]", o)[0]) in nomes]
    return servem[0] if len(servem) == 1 else None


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
        servem = [o for o in opcoes if re.sub(r"[^a-z ]", "", normalizar(re.sub(r"\(.*?\)", "", o))).strip() in nomes]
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
_TAMBEM_NOS_EUA = ("al", "ma", "ms", "mt", "pa", "sc")  # "Boston, MA" não é Maranhão


# Onde cada dado pode entrar. O que não está aqui só entra em campo de escrever.
_TIPOS = {"cidade": ("texto", "longo", "busca", "lista"), "pais": ("texto", "longo", "busca", "lista"),
          "ingles": ("texto", "longo", "busca", "lista", "escolha"), "origem": ("texto", "longo", "busca", "lista", "escolha"),
          **dict.fromkeys(("anos", "pretensao", "pretensao_pj", "pretensao_clt"), ("texto", "longo", "numero"))}


def opcao_do_campo(dado, valor, opcoes):
    """A opção do site que diz o mesmo que o valor, ou None."""
    if dado in ("cidade", "pais"):
        return opcao_do_lugar(dado, valor, opcoes)
    return opcao_de_ingles(valor, opcoes) if dado == "ingles" else opcao_certa(valor, opcoes)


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
        else:
            dado, valor = dado_pedido(pergunta, dados)
            if dado == "nome" and tem_sobrenome:
                dado, valor = "primeiro_nome", dados.get("primeiro_nome")
            if tipo not in _TIPOS.get(dado, ("texto", "longo")):
                dado = valor = None
            elif valor and tipo in ("lista", "escolha"):
                valor = opcao_do_campo(dado, valor, campo["opcoes"])
            elif valor and (dado or "").startswith("pretensao") and tipo != "numero":
                valor = f"R$ {int(valor):,}".replace(",", ".") if valor.isdigit() else None
        if tipo == "numero" and valor and not re.fullmatch(r"\d+([.,]\d+)?", valor):
            valor = None
        saida.append((campo, valor or None, dado))
    return saida


def chave_da_resposta(campo, vaga, dados, dela=False):
    """Onde guardar a resposta desta pergunta para as próximas vagas, ou None quando ela não serve para outras.

    dela: a pessoa respondeu no app, sabendo que fica guardado. Aí o dado sensível também serve; documento, nunca."""
    pergunta = pergunta_limpa(campo["rotulo"])
    dado, _ = dado_pedido(pergunta, dados)
    if dado in _DO_APP:
        return DADO + dado if campo["tipo"] in _TIPOS.get(dado, ("texto", "longo")) else None
    sensivel = bool(_SENSIVEL.search(pergunta))
    if sensivel and (not dela or _DOCUMENTO.search(pergunta)):
        return None
    if dado or campo["tipo"] in ("arquivo", "aceite", "varias") or not pergunta or len(pergunta.split()) < 3 and not sensivel or len(pergunta) > 300:
        return None
    empresa = pergunta_limpa(vaga.get("empresa"))
    citada = empresa and re.search(rf"\b{re.escape(empresa.split()[0])}\b", pergunta)
    return None if citada or _SO_DESTA_VAGA.search(pergunta) else pergunta


def para_perguntar(faltam, vaga, dados):
    """As perguntas obrigatórias sem resposta que valem para outras vagas, prontas para a tabela `respostas`."""
    linhas = {}
    for campo in faltam:
        chave = campo["obrigatorio"] and chave_da_resposta(campo, vaga, dados)
        if not chave or dados.get(chave.removeprefix(DADO)):
            continue
        opcoes = [] if chave.startswith(DADO) or len(campo["opcoes"]) > 40 else campo["opcoes"]
        linhas.setdefault(chave, {"chave": chave, "pergunta": campo["rotulo"].strip()[:400], "opcoes": opcoes,
                                  "tipo": "escolha" if opcoes else campo["tipo"] if campo["tipo"] in ("longo", "numero") else "texto"})
    return list(linhas.values())


def aprendidas(perguntadas, escritos, vaga, dados):
    """{chave: resposta} do que a pessoa respondeu na janela, só para as perguntas que já iriam para o app."""
    esperadas, saida = {p["chave"] for p in perguntadas}, {}
    for campo in escritos:
        chave, valor = chave_da_resposta(campo, vaga, dados), (campo["valor"] or "").strip()
        if chave not in esperadas or not valor or len(valor) > 1500:
            continue
        if chave.startswith(DADO + "pretensao"):
            valor = re.sub(r"\D", "", re.sub(r",\d\d$", "", valor))
            if not 4 <= len(valor) <= 5:  # anual, por hora ou em outra moeda: não serve para as próximas
                continue
        elif chave == DADO + "ingles":
            valor = next((nome for nome in NIVEIS_DE_INGLES if opcao_de_ingles(nome, [valor])), None)
        if valor:
            saida[chave] = valor
    return saida


# ---------- Antes de abrir e depois de preencher ----------

def _site(endereco, sites):
    partes = urlsplit(endereco or "")
    host = (partes.hostname or "").lower()
    return next((nome for raiz, nome in sites.items() if partes.scheme == "https" and (host == raiz or host.endswith("." + raiz))), None)


def site_do_formulario(endereco):
    """Greenhouse, Lever ou Ashby; None para qualquer outro."""
    return _site(endereco, SITES)


def site_com_conta(endereco):
    """Sólides ou Gupy; None para qualquer outro."""
    return _site(endereco, COM_CONTA)


def anuncio_fora(endereco):
    """Himalayas, LinkedIn ou Indeed; None para qualquer outro."""
    return _site(endereco, ANUNCIO_FORA)


def outro_site(endereco):
    """True se é um site que não conhecemos: nem os de formulário, nem os de conta, nem os de anúncio."""
    return urlsplit(endereco or "").scheme == "https" and not (site_do_formulario(endereco) or site_com_conta(endereco) or anuncio_fora(endereco))


def pagina_da_conta(endereco, campos):
    """O que a página pede: "pre" (pré-candidatura da Sólides, com os dados da pessoa), "perguntas", "perfil" ou None, em que nada se escreve.

    Ficam de fora a entrada, as buscas e, na Sólides, o "alguém te indicou?", que pede nome e e-mail de outra pessoa."""
    site, partes = site_com_conta(endereco), urlsplit(endereco or "")
    if site == "Gupy":
        if re.match(r"/candidates/applications/\d+/steps/\d+/form\b", partes.path):
            return "perguntas"
        return "perfil" if re.match(r"/candidates/(applications/\d|jobs/\d+/apply|curriculum)", partes.path) else None
    if site == "Sólides":
        if (partes.hostname or "").startswith("perfil."):
            return "perfil"
        pedidos = {pergunta_limpa(c["rotulo"]) for c in campos}
        return "pre" if "/vaga/" in partes.path and {"cpf", "data de nascimento"} <= pedidos else None
    return None


def dados_na_conta(tipo, dados):
    return dados if tipo in ("pre", "geral") else {k: v for k, v in dados.items() if k not in _DA_CONTA}


def perguntas_da_pagina(tipo, campos):
    """O que pode virar resposta pronta. No perfil e em site desconhecido há campos de curso e de emprego: ali, só o que é pergunta."""
    return [c for c in campos if tipo in ("pre", "perguntas") or c["rotulo"].strip().endswith("?")]


def _numero_na_solides(link):
    achado = re.search(r"/vaga/(\d+)", urlsplit(link or "").path)
    return achado[1] if achado and site_com_conta(link) == "Sólides" else None


def confirma_envio(metodo, endereco, status, corpo, link):
    """True se esta é a resposta da Sólides dizendo que recebeu a candidatura.

    Na Gupy não há sinal seguro: ela dá o currículo por concluído antes das perguntas da empresa. Lá, a pessoa marca no app."""
    if not 200 <= status < 300 or metodo != "POST" or site_com_conta(endereco) != "Sólides" or not urlsplit(endereco).path.endswith("/applicants/apply-job"):
        return False
    esperada = _numero_na_solides(link)
    try:  # na mesma janela dá para abrir outra vaga
        return not esperada or str(json.loads(corpo or "{}").get("vacancyId")) == esperada
    except (ValueError, AttributeError):
        return False


def mesma_vaga_na_solides(endereco, link):
    return bool(_numero_na_solides(link)) and _numero_na_solides(endereco) == _numero_na_solides(link)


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
    if site_com_conta(link):
        nome = (partes.hostname or "").split(".")[0]
        return "" if nome in _NAO_E_EMPRESA else nome
    codigo = (parse_qs(partes.query).get("for") or [""])[0]
    return codigo or next((p for p in partes.path.split("/") if p and p != "embed"), "")


class Parou(Exception):
    """A candidatura não seguiu. O texto é para a pessoa ler, na janela do comando ou no app."""


def impedimento(vaga, bloqueio, ja_feitas):
    """O motivo para não candidatar, ou None. Bloqueio e repetição valem sempre."""
    site = re.sub(r"[.-]", " ", urlsplit(vaga["link"]).hostname or "")  # careers.empresa.com
    if any(regras.empresa_bloqueada(nome, bloqueio) for nome in (vaga.get("empresa"), empresa_do_link(vaga["link"]), site)):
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
             # origem: só aparece quando não foi o bot que respondeu; revisar: o que a pessoa deve olhar
             "respostas": [{"pergunta": c["rotulo"], "resposta": v, **{x: c[x] for x in ("origem", "revisar", "corrigir", "fonte") if c.get(x)}} for c, v in preenchidos],
             "faltam": [{"pergunta": c["rotulo"], "obrigatoria": c["obrigatorio"], "opcoes": c["opcoes"], "tipo": c.get("tipo") or "texto"} for c in faltam]}
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return arquivo
