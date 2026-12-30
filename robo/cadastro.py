"""O cadastro da pessoa: nomes de cargo, e a troca entre arquivos privados, banco e regras."""
import json
import re
from pathlib import Path

from .texto import normalizar

_NADA = re.compile(r"(?!)")

# Tudo o que depende da área está em docs/areas.js, que o app também usa.
CARGO_PADRAO = "QA / Testes de software"
_LIGACAO = " (?:(?:de|da|do|das|dos|em|e|a|para|com|no|na|jr|junior|pl|pleno|sr|senior|i|ii|iii|trainee) )*"


def expandir(padrao):
    """'analista~dados' aceita 'analista de dados' e 'analista pleno de dados'."""
    return padrao.replace("~", _LIGACAO)


def _inteiras(padrao):
    return re.compile(rf"(?<![a-z0-9])({expandir(padrao)})(?![a-z0-9+#])") if padrao else _NADA


def _ler_areas(arquivo=Path(__file__).resolve().parents[1] / "docs" / "areas.js"):
    areas = json.loads(arquivo.read_text(encoding="utf-8").split("\nexport default", 1)[1])["areas"]
    return {nome: {"nome": a["nome"], "buscas": tuple(a["buscas"]), "jobicy": tuple(a.get("jobicy", ())), "github": tuple(a.get("github", ())),
                   "habilidades": a.get("habilidades") or {},
                   "diretos": {n: expandir(p) for n, p in a["diretos"].items()},
                   "com_contexto": {n: expandir(p) for n, p in a.get("com_contexto", {}).items()},
                   **{c: _inteiras(a.get(c)) for c in ("contexto", "engano", "fora")}} for nome, a in areas.items()}


CARGOS = _ler_areas()
TODOS_OS_TERMOS = [*CARGOS[CARGO_PADRAO]["diretos"], *CARGOS[CARGO_PADRAO]["com_contexto"]]


def cargo_de(config):
    """As regras do cargo da pessoa. Cargo sem entrada acima usa só os nomes que ela escreveu."""
    nome = config.get("cargo") or CARGO_PADRAO
    return CARGOS.get(nome) or {"nome": nome, "diretos": {}, "com_contexto": {}, "contexto": _NADA, "engano": _NADA, "fora": _NADA,
                                "jobicy": (), "github": (), "buscas": tuple(config.get("termos") or ())[:6]}


def buscas(configs):
    """O que procurar nos sites para atender todas as pessoas, sem repetir."""
    unicas = {}
    for config in configs:
        for busca in cargo_de(config)["buscas"]:
            unicas.setdefault(normalizar(busca), busca)
    return list(unicas.values())


def onde_buscar(configs):
    """O que procurar e em quais fontes, para atender todas as pessoas de uma vez."""
    configs = list(configs)
    juntar = lambda fonte: tuple(dict.fromkeys(x for c in configs for x in cargo_de(c)[fonte]))
    return {"buscas": buscas(configs), "jobicy": juntar("jobicy"), "github": juntar("github"), "solides": _filtros_da_solides(configs),
            "titulos": [p for c in configs for p in padroes_do_titulo(c.get("termos"), cargo_de(c))],
            "fora": any(c.get("onde") == "fora" for c in configs)}


def _filtros_da_solides(configs):
    """Remotas do país todo; híbridas e presenciais só nas cidades de quem quer. Cidade sem a sigla do estado não dá para filtrar."""
    filtros, cidades, modelos = [], [], []
    for c in configs:
        meus = c.get("modelos") or ["remoto"]
        if "remoto" in meus and not filtros:
            filtros.append({"jobsType": ["remoto"]})
        cidade = re.fullmatch(r"\s*(.+?)\s*[,/(-]\s*([A-Za-z]{2})\)?\s*", c.get("cidade") or "")
        if cidade:
            cidades += [f"{cidade[1]} - {cidade[2].upper()}"] if set(meus) - {"remoto"} else []
            modelos += [m for m in meus if m != "remoto"]
    if cidades and modelos:
        filtros.append({"jobsType": sorted(set(modelos)), "locations": sorted(set(cidades))})
    return filtros


_REGRAS = ("cargo", "niveis", "termos", "modelos", "cidade", "contratos", "pisos", "ingles", "bloqueio", "nota_minima", "onde")


def padroes_do_titulo(termos=None, cargo=CARGOS[CARGO_PADRAO]):
    """(certo, só com contexto). Nome que não está no dicionário é procurado como foi escrito."""
    diretos, com_contexto = cargo["diretos"], cargo["com_contexto"]
    termos = [*diretos, *com_contexto] if termos is None else termos
    certos = [diretos.get(t) or re.escape(normalizar(t)) for t in termos if t not in com_contexto and normalizar(t)]
    talvez = [com_contexto[t] for t in termos if t in com_contexto]
    return tuple(re.compile(rf"\b({'|'.join(p)})(?![a-z0-9])") if p else _NADA for p in (certos, talvez))


def palavras_do_curriculo(curriculo):
    """As palavras do que a pessoa escreveu sobre o trabalho dela, para saber se o assunto de uma vaga é conhecido. Nome e contato ficam fora."""
    def textos(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, (list, dict)):
            for item in x.values() if isinstance(x, dict) else x:
                yield from textos(item)
    campos = ("titulo", "resumo", "competencias", "ferramentas", "experiencias", "formacao")
    return set(normalizar(" ".join(textos([(curriculo or {}).get(c) for c in campos]))).split())


def aplicar(linha, grupos, config, perfil, curriculo=None):
    """O cadastro do banco vale mais que os arquivos. Sem cadastro, valem os arquivos."""
    if not linha:
        return config, perfil, curriculo
    habilidades = [dict(h, situacao="falta", prova="Você desmarcou no cadastro") if h.get("desligada") else h
                   for h in linha["habilidades"]]
    return (dict(config, grupos=grupos, **{c: linha[c] for c in _REGRAS if c in linha}),
            {"habilidades": habilidades, "palavras": palavras_do_curriculo(linha.get("curriculo") or curriculo)}, linha.get("curriculo") or curriculo)


def dos_arquivos(config, perfil, curriculo=None):
    """A primeira linha do cadastro, com as regras que já valiam nos arquivos."""
    return {"cargo": CARGO_PADRAO, "niveis": list(config["pisos"]), "termos": TODOS_OS_TERMOS, "modelos": ["remoto"], "cidade": None,
            "contratos": ["PJ", "CLT"], "pisos": config["pisos"], "ingles": "nao", "bloqueio": config["bloqueio"],
            "habilidades": perfil["habilidades"], "curriculo": curriculo, "nota_minima": config["nota_minima"], "onde": "brasil"}
