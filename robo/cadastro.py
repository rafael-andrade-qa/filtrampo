"""O cadastro da pessoa: nomes de cargo, e a troca entre arquivos privados, banco e regras."""
import re

from .texto import normalizar

_NADA = re.compile(r"(?!)")

# Tudo o que depende do cargo fica aqui. Para atender outra área, acrescente uma entrada (e a mesma em docs/cadastro.js).
CARGO_PADRAO = "QA / Testes de software"
CARGOS = {
    CARGO_PADRAO: {
        "nome": "QA de software",
        # nome mostrado no app -> variações aceitas no título (texto já normalizado)
        "diretos": {
            "QA": "qa|quality assurance|quality engineer",
            "Tester": "tester|test engineer",
            "Testador": "testador[a]?",
            "Analista de testes": "analista de testes?",
            "SDET": "sdet",
            "Engenheiro de testes": "engenheir[oa] de testes?",
            "Automação de testes": "automacao de testes?|testes automatizados",
            "Qualidade de software": "qualidade de software|testes? de software",
        },
        # só valem quando a descrição fala da área
        "com_contexto": {
            "Analista de qualidade": "(analista|especialista) (de |em |da )?(qualidade|testes?)",
            "Engenheiro de qualidade": "engenheir[oa] (de |em |da )?(qualidade|testes?)",
        },
        "contexto": re.compile(r"\b(software|selenium|cypress|playwright|postman|scrum|casos de teste|testes automatizados)\b"),
        # QA de atendimento avalia conversas com clientes: só vale se a descrição falar da área
        "engano": re.compile(r"\b(support|suporte|atendimento|customer|call center|contact center|sac)\b"),
        "buscas": ("QA", "testes", "tester", "qualidade de software"),
    },
}
TODOS_OS_TERMOS = [*CARGOS[CARGO_PADRAO]["diretos"], *CARGOS[CARGO_PADRAO]["com_contexto"]]


def cargo_de(config):
    """As regras do cargo da pessoa. Cargo sem entrada acima usa só os nomes que ela escreveu."""
    nome = config.get("cargo") or CARGO_PADRAO
    return CARGOS.get(nome) or {"nome": nome, "diretos": {}, "com_contexto": {}, "contexto": _NADA, "engano": _NADA,
                                "buscas": tuple(config.get("termos") or ())[:6]}


def buscas(configs):
    """O que procurar nos sites para atender todas as pessoas, sem repetir."""
    unicas = {}
    for config in configs:
        for busca in cargo_de(config)["buscas"]:
            unicas.setdefault(normalizar(busca), busca)
    return list(unicas.values())


_REGRAS = ("cargo", "niveis", "termos", "modelos", "cidade", "contratos", "pisos", "ingles", "bloqueio", "nota_minima")


def padroes_do_titulo(termos=None, cargo=CARGOS[CARGO_PADRAO]):
    """(certo, só com contexto). Nome que não está no dicionário é procurado como foi escrito."""
    diretos, com_contexto = cargo["diretos"], cargo["com_contexto"]
    termos = [*diretos, *com_contexto] if termos is None else termos
    certos = [diretos.get(t) or re.escape(normalizar(t)) for t in termos if t not in com_contexto and normalizar(t)]
    talvez = [com_contexto[t] for t in termos if t in com_contexto]
    return tuple(re.compile(rf"\b({'|'.join(p)})(?![a-z0-9])") if p else _NADA for p in (certos, talvez))


def aplicar(linha, grupos, config, perfil, curriculo=None):
    """O cadastro do banco vale mais que os arquivos. Sem cadastro, valem os arquivos."""
    if not linha:
        return config, perfil, curriculo
    habilidades = [dict(h, situacao="falta", prova="Você desmarcou no cadastro") if h.get("desligada") else h
                   for h in linha["habilidades"]]
    return (dict(config, grupos=grupos, **{c: linha[c] for c in _REGRAS}),
            {"habilidades": habilidades}, linha.get("curriculo") or curriculo)


def dos_arquivos(config, perfil, curriculo=None):
    """A primeira linha do cadastro, com as regras que já valiam nos arquivos."""
    return {"cargo": CARGO_PADRAO, "niveis": list(config["pisos"]), "termos": TODOS_OS_TERMOS, "modelos": ["remoto"], "cidade": None,
            "contratos": ["PJ", "CLT"], "pisos": config["pisos"], "ingles": "nao", "bloqueio": config["bloqueio"],
            "habilidades": perfil["habilidades"], "curriculo": curriculo, "nota_minima": config["nota_minima"]}
