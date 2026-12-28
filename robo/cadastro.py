"""O cadastro da pessoa: nomes de cargo, e a troca entre arquivos privados, banco e regras."""
import re

from .texto import normalizar

# Nome mostrado no app -> variações aceitas no título (texto já normalizado).
TERMOS_DIRETOS = {
    "QA": "qa|quality assurance|quality engineer",
    "Tester": "tester|test engineer",
    "Testador": "testador[a]?",
    "Analista de testes": "analista de testes?",
    "SDET": "sdet",
    "Engenheiro de testes": "engenheir[oa] de testes?",
    "Automação de testes": "automacao de testes?|testes automatizados",
    "Qualidade de software": "qualidade de software|testes? de software",
}
# Só valem quando a descrição fala de software.
TERMOS_COM_CONTEXTO = {
    "Analista de qualidade": "(analista|especialista) (de |em |da )?(qualidade|testes?)",
    "Engenheiro de qualidade": "engenheir[oa] (de |em |da )?(qualidade|testes?)",
}
TODOS_OS_TERMOS = [*TERMOS_DIRETOS, *TERMOS_COM_CONTEXTO]

_REGRAS = ("niveis", "termos", "modelos", "cidade", "contratos", "pisos", "ingles", "bloqueio", "nota_minima")


def padroes_do_titulo(termos=None):
    """(certo, só com contexto). Nome que não está no dicionário é procurado como foi escrito."""
    termos = TODOS_OS_TERMOS if termos is None else termos
    certos = [TERMOS_DIRETOS.get(t) or re.escape(normalizar(t)) for t in termos if t not in TERMOS_COM_CONTEXTO and normalizar(t)]
    talvez = [TERMOS_COM_CONTEXTO[t] for t in termos if t in TERMOS_COM_CONTEXTO]
    return tuple(re.compile(rf"\b({'|'.join(p)})(?![a-z0-9])" if p else r"(?!)") for p in (certos, talvez))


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
    return {"niveis": list(config["pisos"]), "termos": TODOS_OS_TERMOS, "modelos": ["remoto"], "cidade": None,
            "contratos": ["PJ", "CLT"], "pisos": config["pisos"], "ingles": "nao", "bloqueio": config["bloqueio"],
            "habilidades": perfil["habilidades"], "curriculo": curriculo, "nota_minima": config["nota_minima"]}
