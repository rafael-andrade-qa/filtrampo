"""Prospecção híbrida: vagas que o Muse achou navegando com a pessoa entram no Filtrampo.

O robô continua sem abrir o LinkedIn (`fontes.DOMINIOS_PROIBIDOS`): quem navega é
o Muse, no navegador da pessoa, em ritmo de pessoa e a pedido dela. O que ele
acha vira um arquivo na pasta privada, `prospectadas.json`, e este módulo confere
e traduz para o formato comum da vaga. Daí em diante vale o caminho de sempre:
mesma chave de deduplicação, mesmas regras, mesma nota, aprovação no app.

Nada aqui inventa: campo que a página não diz fica None, e vaga sem título ou
sem endereço https não entra.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from . import ciclo, regras

_CAMPOS = ("titulo", "empresa", "link", "canal", "local", "pais", "modalidade",
           "contrato", "salario_max", "descricao", "publicada_em")
_LINKEDIN = re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?]*-)?(\d+)")
_LIMITE = 50  # uma sessão assistida, não uma raspagem


def link_limpo(link):
    """O endereço da vaga sem rastreio. No LinkedIn, só o número da vaga."""
    achado = _LINKEDIN.search(link or "")
    if achado:
        return f"https://www.linkedin.com/jobs/view/{achado.group(1)}/"
    partes = urlsplit(link or "")
    return f"{partes.scheme}://{partes.netloc}{partes.path}" if partes.scheme == "https" and partes.netloc else None


def preparar(brutas):
    """(vagas, recusadas): traduz o que o Muse prospectou para o formato comum.

    Recusa o que não dá para conferir: sem título, sem endereço https, repetida
    no mesmo lote. O canal padrão é LinkedIn, de onde a sessão assistida parte.
    """
    vagas, recusadas, chaves = [], [], set()
    for bruta in (brutas or [])[:_LIMITE]:
        if not isinstance(bruta, dict):
            recusadas.append({"titulo": "", "motivo": "não é uma vaga"})
            continue
        vaga = {campo: bruta.get(campo) for campo in _CAMPOS}
        vaga["titulo"] = (vaga["titulo"] or "").strip()
        vaga["empresa"] = (vaga["empresa"] or "").strip() or None
        vaga["link"] = link_limpo(vaga["link"])
        vaga["canal"] = (vaga["canal"] or "LinkedIn").strip()
        if not vaga["titulo"] or not vaga["link"]:
            recusadas.append({"titulo": vaga["titulo"], "motivo": "sem título ou sem endereço https"})
            continue
        chave = regras.chave(vaga)
        if chave in chaves:
            recusadas.append({"titulo": vaga["titulo"], "motivo": "repetida no lote"})
            continue
        chaves.add(chave)
        vagas.append(vaga)
    return vagas, recusadas


def importar(banco, config, perfil, privado):
    """Lê `prospectadas.json` da pasta privada, avalia e grava. Devolve o resumo ou None.

    O arquivo importado vira `prospectadas-importadas.json`: importar duas vezes
    não duplica, e a pessoa pode conferir o que entrou.
    """
    arquivo = Path(privado) / "prospectadas.json"
    if not arquivo.exists():
        return None
    try:
        brutas = json.loads(arquivo.read_text(encoding="utf-8"))
    except ValueError:
        return {"lidas": 0, "novas": 0, "descartadas": 0, "recusadas": 0, "erro": "prospectadas.json não é JSON válido"}
    vagas, recusadas = preparar(brutas if isinstance(brutas, list) else brutas.get("vagas"))
    conhecidas, respostas = banco.vagas(), banco.respostas()
    novas, _ = ciclo.separar(vagas, conhecidas, config, perfil, respostas)
    gravar = [v for v in novas if not v["motivo"].startswith(regras.NAO_GRAVAR)]
    banco.inserir(gravar)
    arquivo.replace(Path(privado) / "prospectadas-importadas.json")
    return {"lidas": len(vagas), "novas": sum(v["status"] == "nova" for v in gravar),
            "descartadas": sum(v["status"] == "descartada" for v in gravar), "recusadas": len(recusadas)}
