"""Lê vagas de APIs públicas de carreira e de alertas recebidos por e-mail."""
import email
import email.policy
import html
import imaplib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

from .cadastro import CARGO_PADRAO, CARGOS
from .regras import modalidade_da_vaga
from .texto import idioma, limpar_html, normalizar

# As vagas do LinkedIn vêm dos alertas por e-mail: a busca não abre o site.
DOMINIOS_PROIBIDOS = ("linkedin.com", "lnkd.in")
LIMITE_BYTES = 15_000_000
_SESSAO = "Mcp-Session-Id"


class AcessoProibido(Exception):
    pass


def _conferir(url):
    partes = urllib.parse.urlsplit(url)
    host = (partes.hostname or "").lower()
    if partes.scheme != "https":
        raise AcessoProibido(f"Só HTTPS: {url}")
    if any(host == d or host.endswith("." + d) for d in DOMINIOS_PROIBIDOS):
        raise AcessoProibido(f"O robô não acessa {host}")


class _Redirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _conferir(newurl)  # um redirecionamento também não pode levar ao LinkedIn
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def baixar(url, corpo=None, cabecalhos=None):
    """Com corpo, envia um pedido em JSON. A sessão que o site abrir fica guardada em cabecalhos."""
    _conferir(url)
    pedido = urllib.request.Request(url, corpo, {"User-Agent": "vagas-qa/1.0 (uso pessoal)", **(cabecalhos or {})})
    with urllib.request.build_opener(_Redirecionar).open(pedido, timeout=30) as resposta:
        if cabecalhos is not None and resposta.headers.get(_SESSAO):
            cabecalhos[_SESSAO] = resposta.headers[_SESSAO]
        return resposta.geturl(), resposta.read(LIMITE_BYTES).decode("utf-8", "replace")


# ---------- APIs públicas de carreira ----------

def ler_lever(empresa, dados):
    modalidades = {"remote": "remoto", "hybrid": "hibrido", "on-site": "presencial", "onsite": "presencial"}
    for v in dados:
        faixa = v.get("salaryRange") or {}
        mensal_brl = faixa.get("currency") == "BRL" and "month" in (faixa.get("interval") or "")
        listas = "\n".join(f"{l.get('text', '')}\n{limpar_html(l.get('content'))}" for l in v.get("lists") or [])
        criado = v.get("createdAt")
        yield {
            "titulo": v["text"], "empresa": empresa, "link": v["hostedUrl"], "canal": "Site da empresa",
            "local": (v.get("categories") or {}).get("location"), "pais": v.get("country"),
            "modalidade": modalidades.get(v.get("workplaceType")),
            "salario_max": faixa.get("max") if mensal_brl else None,
            "descricao": "\n".join(filter(None, [v.get("descriptionPlain"), listas, v.get("additionalPlain")])),
            "publicada_em": datetime.fromtimestamp(criado / 1000, timezone.utc).isoformat() if criado else None,
        }


def ler_greenhouse(empresa, dados):
    for v in dados.get("jobs", []):
        yield {
            "titulo": v["title"], "empresa": empresa, "link": v["absolute_url"], "canal": "Site da empresa",
            "local": (v.get("location") or {}).get("name"), "descricao": limpar_html(v.get("content")),
            "publicada_em": v.get("first_published") or v.get("updated_at"),
        }


def ler_ashby(empresa, dados):
    modalidades = {"Remote": "remoto", "Hybrid": "hibrido", "OnSite": "presencial"}
    for v in dados.get("jobs", []):
        yield {
            "titulo": v["title"], "empresa": empresa, "link": v["jobUrl"], "canal": "Site da empresa",
            "local": v.get("location"),
            "modalidade": modalidades.get(v.get("workplaceType")) or ("remoto" if v.get("isRemote") else None),
            "descricao": v.get("descriptionPlain") or limpar_html(v.get("descriptionHtml")),
            "publicada_em": v.get("publishedAt"),
        }


PORTAIS = {
    "lever": ("https://api.lever.co/v0/postings/{}?mode=json", ler_lever),
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true", ler_greenhouse),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{}", ler_ashby),
}


def buscar_portais(portais, avisar=print, obter=baixar, pausa=1.5):
    vagas = []
    for p in portais:
        try:
            molde, ler = PORTAIS[p["tipo"]]
            _, corpo = obter(molde.format(urllib.parse.quote(p["codigo"], safe="")))
            vagas.extend(ler(p["empresa"], json.loads(corpo)))
        except Exception as erro:  # uma fonte fora do ar não derruba a rodada
            avisar(f"  {p.get('empresa')}: não deu para ler ({erro})")
        time.sleep(pausa)
    return vagas


# ---------- InHire: páginas públicas de vagas de empresas brasileiras ----------
# A lista traz só o título: o anúncio é pedido à parte, e a candidatura é na página da empresa, sem conta.

_INHIRE = "https://api.inhire.app/job-posts/public/pages"


def _link_inhire(codigo, v):
    """Sem um nome no fim, a página diz que a vaga não existe."""
    nome = re.sub(r"[^a-z0-9]+", "-", normalizar(v["displayName"])).strip("-")
    return f"https://{codigo}.inhire.app/vagas/{v['jobId']}/{nome or 'vaga'}"


def ler_inhire(codigo, empresa, v):
    modalidade = {"Remote": "remoto", "Hybrid": "hibrido", "On-site": "presencial"}.get(v.get("workplaceType"))
    local = v.get("location") or ""
    cidade = re.sub(r",?\s*BR$", "", local) or "Brasil"
    contratos = "/".join(v.get("contractType") or [])
    return {
        "titulo": v["displayName"].strip(), "empresa": empresa, "link": _link_inhire(codigo, v), "canal": "Site da empresa",
        "local": f"Remoto, {cidade}" if modalidade == "remoto" else cidade, "pais": "BR" if local.endswith("BR") else None, "modalidade": modalidade,
        "descricao": "\n".join(filter(None, [limpar_html(v.get("description")), contratos and f"Contrato: {contratos}."])),
        "publicada_em": v.get("lastPublishedAt") or v.get("publishedAt"),
    }


def buscar_inhire(avisar=print, obter=baixar, pausa=1.5, empresas=(), interessa=lambda titulo: True, conhecidos=()):
    """Só abre o anúncio de vaga nova com título que serve a alguém."""
    vagas, falhas = [], []
    for codigo in empresas:
        try:
            pedir = lambda caminho="": json.loads(obter(_INHIRE + caminho, None, {"X-Tenant": codigo})[1])
            pagina = pedir()
            time.sleep(pausa)
            for v in pagina.get("jobsPage") or []:
                if not interessa(v["displayName"]) or _link_inhire(codigo, v) in conhecidos:
                    continue
                vagas.append(ler_inhire(codigo, pagina["tenantName"].strip(), {**v, **pedir(f"/{v['jobId']}")}))
                time.sleep(pausa)
        except Exception as erro:  # uma empresa fora do ar não derruba as outras
            falhas.append(f"{codigo} ({erro})")
    if falhas:
        avisar(f"  InHire: não deu para ler {len(falhas)} de {len(empresas)}: {', '.join(falhas[:3])}")
    return vagas


# ---------- Himalayas: API pública de vagas remotas ----------
# Condições (himalayas.app/api): usar o link sem alterar, dar crédito, retirar as encerradas e não repassar a outros agregadores.

_HIMALAYAS = "https://himalayas.app/jobs/api/search?q={}&country=BR{}&sort=recent&page={}"
MAXIMO_DE_PAGINAS = 8


def ler_himalayas(dados, agora=None):
    agora = (agora or datetime.now(timezone.utc)).timestamp()
    for v in dados.get("jobs", []):
        if (v.get("expiryDate") or agora) < agora:
            continue
        paises = v.get("locationRestrictions") or []
        so_brasil = paises == ["Brazil"]
        mensal_brl = v.get("currency") == "BRL" and v.get("salaryPeriod") == "monthly"
        vaga = {
            "titulo": v["title"], "empresa": v.get("companyName") or "", "link": v["applicationLink"], "canal": "Himalayas",
            "pais": "BR" if not paises or "Brazil" in paises else paises[0],
            "descricao": limpar_html(v.get("description")),
            "salario_max": v.get("maxSalary") if mensal_brl else None,
            "publicada_em": datetime.fromtimestamp(v["pubDate"], timezone.utc).isoformat() if v.get("pubDate") else None,
        }
        # o site só lista remotas, mas às vezes o próprio anúncio diz que é híbrida ou presencial
        vaga["modalidade"] = modalidade_da_vaga(vaga) or "remoto"
        lugar = "Brasil" if so_brasil or vaga["pais"] != "BR" or idioma(vaga["descricao"]) in (None, "pt") else "Brasil e outros países (global)"
        yield dict(vaga, local=f"Remoto, {lugar}" if vaga["modalidade"] == "remoto" else lugar)


# site -> (nome, caminho da vaga, consulta, códigos que significam "fechada")
_CONSULTAS = {
    "himalayas.app": ("Himalayas", r"/companies/[^/]+/jobs/[^/]+", lambda c: f"https://himalayas.app/jobs/api{c}", (410,)),
    "jobicy.com": ("Jobicy", r"/jobs/\d+[^/]*/?", lambda c: f"https://jobicy.com/api/jobs?jobId={re.search(r'[0-9]+', c)[0]}", (404, 410)),
    "github.com": ("GitHub", r"/[^/]+/[^/]+/issues/\d+", lambda c: f"https://api.github.com/repos{c}", (404, 410)),
}


def _fechou(site, corpo):
    """Resposta normal de uma vaga que já não está aberta."""
    dados = json.loads(corpo) if site != "himalayas.app" else {}
    return dados.get("state") == "closed" if site == "github.com" else site == "jobicy.com" and dados.get("jobs") == []


def encerradas(links, avisar=print, obter=baixar, pausa=1.5):
    """Dos links dados, os que o site diz que fecharam. Na dúvida, a vaga fica."""
    fechadas, parados = set(), set()
    for link in links:
        partes = urllib.parse.urlsplit(link)
        nome, caminho, consulta, codigos = _CONSULTAS.get(partes.hostname, ("", "(?!)", None, ()))
        if partes.hostname in parados or not re.fullmatch(caminho, partes.path):
            continue
        try:
            if _fechou(partes.hostname, obter(consulta(partes.path))[1]):
                fechadas.add(link)
        except urllib.error.HTTPError as erro:
            if erro.code in codigos:
                fechadas.add(link)
            elif erro.code in (403, 429):
                avisar(f"  {nome}: limite de consultas; o resto fica para a próxima busca")
                parados.add(partes.hostname)
        except Exception as erro:
            avisar(f"  {nome}: não deu para conferir se há vagas encerradas ({type(erro).__name__})")
            parados.add(partes.hostname)
        time.sleep(pausa)
    return fechadas


def _consultas_na_empresa(vaga, portais):
    """(site, [(endereço, cabeçalhos)], número da vaga) para perguntar à página da empresa se a vaga continua aberta."""
    partes = urllib.parse.urlsplit(vaga["link"])
    host, caminho = partes.hostname or "", [p for p in partes.path.split("/") if p]
    if host.endswith(".inhire.app") and len(caminho) >= 2 and caminho[0] == "vagas":
        return "InHire", [(f"{_INHIRE}/{caminho[1]}", {"X-Tenant": host.removesuffix(".inhire.app")})], caminho[1]
    if host == "jobs.lever.co" and len(caminho) >= 2:
        return "Lever", [(f"https://api.lever.co/v0/postings/{caminho[0]}/{caminho[1]}?mode=json", None)], caminho[1]
    if host == "jobs.ashbyhq.com" and len(caminho) >= 2:
        return "Ashby", [(PORTAIS["ashby"][0].format(caminho[0]), None)], caminho[1]
    numero = None
    if host.endswith("greenhouse.io") and len(caminho) >= 3 and caminho[1] == "jobs":
        numero, codigos = caminho[2], [caminho[0]]
    elif "gh_jid" in partes.query:  # página própria da empresa: o código dela está nos portais
        numero = (urllib.parse.parse_qs(partes.query).get("gh_jid") or [""])[0]
        codigos = [p["codigo"] for p in portais if p.get("tipo") == "greenhouse" and normalizar(p.get("empresa")) == normalizar(vaga.get("empresa"))]
    if numero and numero.isdigit():
        return "Greenhouse", [(f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(c, safe='')}/jobs/{numero}", None) for c in codigos], numero
    return "", [], ""


FALHAS_POR_SITE = 3


def _vaga_sumiu(erro):
    try:
        return b"Job page not found" in erro.read()
    except Exception:
        return False


def encerradas_nas_empresas(vagas, portais=(), avisar=print, obter=baixar, pausa=1.5):
    """Links das vagas que a página da própria empresa diz que fecharam. Na dúvida, a vaga fica."""
    fechadas, parados, listas, falhas = set(), set(), {}, Counter()
    for vaga in vagas:
        site, consultas, numero = _consultas_na_empresa(vaga, portais)
        if not consultas or site in parados:
            continue
        sumiu = []
        for url, cabecalhos in consultas:
            try:
                if site == "Ashby":  # só responde a lista inteira
                    if url not in listas:
                        listas[url] = json.loads(obter(url)[1])["jobs"]
                        time.sleep(pausa)
                    sumiu.append(numero not in [urllib.parse.urlsplit(j["jobUrl"]).path.split("/")[-1] for j in listas[url]])
                    continue
                obter(url, None, cabecalhos) if cabecalhos else obter(url)
                sumiu.append(False)
            except urllib.error.HTTPError as erro:
                # na InHire, 404 também é empresa que mudou de endereço: aí não dá para dizer nada da vaga
                sumiu.append(erro.code in (404, 410) and site != "Ashby" and (site != "InHire" or _vaga_sumiu(erro)))
                if erro.code in (403, 429):
                    avisar(f"  {site}: limite de consultas; o resto fica para a próxima busca")
                    parados.add(site)
            except Exception as erro:
                sumiu.append(False)
                falhas[site] += 1
                if falhas[site] == FALHAS_POR_SITE:  # uma empresa lenta não impede de conferir as outras
                    avisar(f"  {site}: não deu para conferir se há vagas encerradas ({type(erro).__name__})")
                    parados.add(site)
            time.sleep(pausa)
            if site in parados:
                break
        if all(sumiu):
            fechadas.add(vaga["link"])
    return fechadas


def _com_calma(obter, url, pausa):
    """Se o site pedir para ir mais devagar, espera e tenta mais uma vez."""
    try:
        return obter(url)
    except urllib.error.HTTPError as erro:
        if erro.code != 429:
            raise
        time.sleep(pausa * 40)
        return obter(url)


def buscar_himalayas(avisar=print, obter=baixar, pausa=1.5, buscas=CARGOS[CARGO_PADRAO]["buscas"], fora=False):
    """Com 'fora', lê também anúncios em outras línguas que aceitam quem mora no Brasil."""
    unicas, linguas = {}, "" if fora else "&languages=pt"
    for busca in buscas:
        for pagina in range(1, MAXIMO_DE_PAGINAS + 1):
            try:
                dados = json.loads(_com_calma(obter, _HIMALAYAS.format(urllib.parse.quote(busca), linguas, pagina), pausa)[1])
                for vaga in ler_himalayas(dados):
                    unicas.setdefault(vaga["link"], vaga)
            except Exception as erro:
                avisar(f"  Himalayas ({busca}): não deu para ler ({erro})")
                if getattr(erro, "code", None) == 429:  # já esperou uma vez: o resto fica para a próxima busca
                    return list(unicas.values())
                break
            time.sleep(pausa)
            if pagina * (dados.get("limit") or 20) >= (dados.get("totalCount") or 0):
                break
    return list(unicas.values())


# ---------- Jobicy: API pública de vagas remotas ----------
# Condições (jobicy.com/jobs-rss-feed): dar crédito, usar o link deles, retirar as encerradas e ler no máximo uma vez por hora.

_JOBICY = "https://jobicy.com/api/jobs?count=100&geo={}&industry={}{}"


def ler_jobicy(dados):
    for v in dados.get("jobs", []):
        lugares = ", ".join(p.strip() for p in (v.get("jobGeo") or "").split(","))
        mensal_brl = v.get("salaryCurrency") == "BRL" and (v.get("salaryPeriod") or "").startswith("month")
        yield {
            "titulo": html.unescape(v["jobTitle"]), "empresa": html.unescape(v.get("companyName") or ""), "link": v["url"], "canal": "Jobicy",
            "local": f"Remoto, {lugares}" if lugares else "Remoto", "modalidade": "remoto", "descricao": limpar_html(v.get("jobDescription")),
            "salario_max": v.get("salaryMax") if mensal_brl else None, "publicada_em": v.get("pubDate"),
        }


def buscar_jobicy(avisar=print, obter=baixar, pausa=1.5, setores=(), fora=False):
    vagas, cursor = [], ""
    if not setores:
        return vagas
    for _ in range(MAXIMO_DE_PAGINAS):
        try:
            dados = json.loads(obter(_JOBICY.format("brazil,latam,anywhere" if fora else "brazil", ",".join(setores), cursor))[1])
            vagas.extend(ler_jobicy(dados))
        except Exception as erro:
            avisar(f"  Jobicy: não deu para ler ({erro})")
            break
        time.sleep(pausa)
        if not dados.get("hasMore") or not dados.get("nextCursor"):
            break
        cursor = "&cursor=" + urllib.parse.quote(dados["nextCursor"], safe="")
    return vagas


# ---------- Comunidades brasileiras que publicam vagas no GitHub ----------
# API oficial, sem login: até 60 consultas por hora. Cada anúncio é uma "issue" aberta.

DIAS_NO_GITHUB = 60


def ler_github(dados, agora=None):
    limite = (agora or datetime.now(timezone.utc)) - timedelta(days=DIAS_NO_GITHUB)
    for v in dados:
        if "pull_request" in v or datetime.fromisoformat(v["created_at"]) < limite:
            continue
        marcas = [m["name"] for m in v.get("labels") or []]
        locais = " / ".join(re.findall(r"\[([^\]]+)\]", v["title"]))
        titulo = re.sub(r"\s*\[[^\]]*\]\s*", " ", v["title"]).strip(" -|")
        partes = re.fullmatch(r"(.+)\s(?:na|no|@|at)\s+(.+)", titulo)  # "Cargo na Empresa"
        titulo, empresa = (p.strip() for p in partes.groups()) if partes else (titulo, "")
        lugar = f"{locais} {'' if locais else ' '.join(marcas)}".lower()
        yield {
            "titulo": titulo, "empresa": empresa, "link": v["html_url"], "canal": "GitHub",
            "local": locais or ("Remoto" if "remoto" in lugar else ""), "publicada_em": v["created_at"],
            "modalidade": "remoto" if re.search(r"remot", lugar) else "hibrido" if re.search(r"h[ií]brid", lugar) else "presencial" if re.search(r"presencial|alocado", lugar) else None,
            "descricao": "\n".join(filter(None, [re.sub(r"[#*_`>]+", "", v.get("body") or ""), ", ".join(marcas)])),
        }


def buscar_github(avisar=print, obter=baixar, pausa=1.5, repositorios=()):
    vagas = []
    for repositorio in repositorios:
        try:
            vagas.extend(ler_github(json.loads(obter(f"https://api.github.com/repos/{repositorio}/issues?state=open&per_page=100")[1])))
        except Exception as erro:
            avisar(f"  GitHub ({repositorio}): não deu para ler ({erro})")
        time.sleep(pausa)
    return vagas


# ---------- Sólides Vagas: conector oficial (MCP), aberto e sem login ----------
# solides.com.br/lp/mcp-solides-vagas: só busca vagas públicas; a candidatura é feita no portal deles, pelo link original.

_SOLIDES = "https://mcp.solides.com.br/ats/candidate"
DIAS_NA_SOLIDES = 60  # anúncio mais velho costuma ter sido esquecido aberto
PAGINAS_NA_SOLIDES = 3
DETALHES_POR_RODADA = 200


class _Solides:
    """Conversa com o conector. A sessão é aberta no primeiro pedido."""

    def __init__(self, obter, pausa):
        self._obter, self._pausa, self._aberta = obter, pausa, False
        self._cabecalhos = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}

    def _enviar(self, metodo, dados, numero=1):
        pedido = {"jsonrpc": "2.0", "method": metodo, "params": dados, **({"id": numero} if numero else {})}
        corpo = self._obter(_SOLIDES, json.dumps(pedido).encode(), self._cabecalhos)[1]
        linhas = [l[5:] for l in corpo.splitlines() if l.startswith("data:")]  # a resposta pode vir como eventos
        return json.loads(linhas[-1] if linhas else corpo) if corpo.strip() else None

    def pedir(self, ferramenta, **dados):
        """Devolve (deu certo, texto da resposta)."""
        if not self._aberta:
            self._enviar("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "vagas-qa", "version": "1"}})
            self._enviar("notifications/initialized", {}, None)
            self._aberta = True
        resposta = self._enviar("tools/call", {"name": ferramenta, "arguments": dados})
        time.sleep(self._pausa)
        if "error" in resposta:
            raise ValueError(resposta["error"].get("message"))
        return not resposta["result"].get("isError"), resposta["result"]["content"][0]["text"]


def ler_solides(v):
    local = (v.get("local") or "").replace("/", " - ")
    valores = [float(re.sub(r"\.(?=\d{3}(?!\d))", "", n).replace(",", ".")) for n in re.findall(r"\d+(?:\.\d+)*(?:,\d+)?", v.get("salario") or "")]
    modalidade = v.get("modalidade") if v.get("modalidade") in ("remoto", "hibrido", "presencial") else None
    return {
        "titulo": v["titulo"], "empresa": v.get("empresa") or "", "link": v["link_candidatura"], "canal": "Sólides", "pais": "BR",
        "local": ", ".join(filter(None, ["Remoto" if modalidade == "remoto" else "", local or "Brasil"])), "modalidade": modalidade,
        "salario_max": max(valores) if valores and max(valores) >= 1000 else None,  # valor por hora ou por dia fica de fora
        "publicada_em": f"{v['publicado_em']}T00:00:00+00:00" if v.get("publicado_em") else None,
        "descricao": "\n".join(filter(None, [v.get("descricao"), v.get("contrato") and f"Contrato: {v['contrato']}.",
                                             "Esta vaga é exclusiva para pessoas com deficiência." if "exclusiva" in (v.get("pcd") or "").lower() else None])),
    }


def buscar_solides(avisar=print, obter=baixar, pausa=1.5, buscas=(), filtros=(), interessa=lambda titulo: True, conhecidos=(), agora=None):
    """A busca traz o texto cortado: o anúncio inteiro só é pedido para vaga nova com título que serve a alguém."""
    limite = ((agora or datetime.now(timezone.utc)) - timedelta(days=DIAS_NA_SOLIDES)).date().isoformat()
    site, achadas, vagas, detalhes = _Solides(obter, pausa), {}, [], 0
    try:
        for busca in buscas:
            for filtro in filtros:
                for pagina in range(1, PAGINAS_NA_SOLIDES + 1):
                    ok, texto = site.pedir("buscar_vagas", title=busca, page=pagina, take=50, **filtro)
                    if not ok:
                        raise ValueError(texto[:200])
                    dados = json.loads(texto)
                    achadas.update((v["id"], v) for v in dados["vagas"] if (v.get("publicado_em") or limite) >= limite)
                    # vêm da mais nova para a mais antiga
                    if pagina >= dados.get("total_paginas", 1) or any((v.get("publicado_em") or limite) < limite for v in dados["vagas"]):
                        break
    except Exception as erro:  # o que já veio é aproveitado
        avisar(f"  Sólides: não deu para ler tudo ({erro})")
    for v in achadas.values():
        vaga = ler_solides(v)
        if interessa(vaga["titulo"]) and vaga["link"].split("?")[0] not in conhecidos:
            if detalhes >= DETALHES_POR_RODADA:
                continue  # fica para a próxima busca: com o texto cortado, a nota sairia errada
            detalhes += 1
            try:
                ok, texto = site.pedir("detalhar_vaga", id=v["id"])
                if not ok:
                    continue
                vaga["descricao"] = ler_solides({**v, **json.loads(texto)})["descricao"]
            except Exception as erro:
                avisar(f"  Sólides: não deu para abrir os anúncios ({erro})")
                detalhes = DETALHES_POR_RODADA
                continue
        vagas.append(vaga)
    return vagas


def encerradas_na_solides(links, avisar=print, obter=baixar, pausa=1.5):
    site, fechadas = _Solides(obter, pausa), set()
    for link in links:
        partes = urllib.parse.urlsplit(link)
        numero = re.fullmatch(r"/vaga/(\d+)", partes.path)
        if not numero or not (partes.hostname or "").endswith(".solides.com.br"):
            continue
        try:
            ok, texto = site.pedir("detalhar_vaga", id=numero[1])
        except Exception as erro:
            avisar(f"  Sólides: não deu para conferir se há vagas encerradas ({type(erro).__name__})")
            break
        if not ok and "não encontrada" in texto:
            fechadas.add(link)
    return fechadas


# ---------- Alertas por e-mail ----------

class _Tokens(HTMLParser):
    """Transforma o e-mail em uma sequência de (texto, link)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tokens, self._link, self._ignorar = [], None, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._ignorar += 1
        if tag == "a":
            self._link = dict(attrs).get("href")

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._ignorar = max(0, self._ignorar - 1)
        if tag == "a":
            self._link = None

    def handle_data(self, dado):
        texto = re.sub(r"\s+", " ", dado).strip()
        if texto and not self._ignorar:
            self.tokens.append((texto, self._link))


_BOTAO = re.compile(r"^(ver|veja|candidat|inscrev|apply|view|salvar|saiba|quero)", re.I)
_VAGA_LINKEDIN = re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?]*-)?(\d+)")


def _tokens(html):
    leitor = _Tokens()
    leitor.feed(html)
    return leitor.tokens


def ler_alerta_linkedin(html, recebido_em=None):
    tokens, vistos, vagas = _tokens(html), set(), []
    for i, (texto, link) in enumerate(tokens):
        achado = _VAGA_LINKEDIN.search(link or "")
        if not achado or achado.group(1) in vistos or _BOTAO.match(texto) or len(texto) < 4:
            continue
        vistos.add(achado.group(1))
        # "Empresa · Local" costuma vir logo depois do título
        empresa = local = ""
        for proximo, _ in tokens[i + 1:i + 5]:
            if "·" in proximo:
                empresa, _, local = (p.strip() for p in proximo.partition("·"))
                break
        vagas.append({"titulo": texto, "empresa": empresa, "local": local, "canal": "LinkedIn",
                      "link": f"https://www.linkedin.com/jobs/view/{achado.group(1)}/",
                      "descricao": "", "publicada_em": recebido_em})
    return vagas


def ler_alerta_gupy(html, recebido_em=None):
    vistos, vagas = set(), []
    for texto, link in _tokens(html):
        if not link or link in vistos or _BOTAO.match(texto) or len(texto) < 4:
            continue
        host = (urllib.parse.urlsplit(link).hostname or "").lower()
        if not (host.endswith(".gupy.io") and "/job" in link):
            continue
        vistos.add(link)
        vagas.append({"titulo": texto, "empresa": "", "local": "", "canal": "Gupy", "link": link,
                      "descricao": "", "publicada_em": recebido_em})
    return vagas


_JSON_LD = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.S | re.I)


def completar_pela_pagina(vaga, obter=baixar):
    """Abre a página da vaga e completa empresa, descrição e modalidade (dados schema.org)."""
    link, corpo = obter(vaga["link"])
    nova = dict(vaga, link=link)
    for bloco in _JSON_LD.findall(corpo):
        try:
            dados = json.loads(bloco)
        except ValueError:
            continue
        for item in dados if isinstance(dados, list) else [dados]:
            if not isinstance(item, dict) or item.get("@type") != "JobPosting":
                continue
            empresa = item.get("hiringOrganization") or {}
            nova["titulo"] = item.get("title") or nova["titulo"]
            nova["empresa"] = (empresa.get("name") if isinstance(empresa, dict) else empresa) or nova["empresa"]
            nova["descricao"] = limpar_html(item.get("description"))
            nova["publicada_em"] = item.get("datePosted") or nova["publicada_em"]
            if item.get("jobLocationType") == "TELECOMMUTE":
                nova["modalidade"] = "remoto"
            return nova
    nova["descricao"] = limpar_html(corpo)[:20000]
    return nova


PASTAS_DE_EMAIL = ("INBOX", "Vagas")
LEITORES = {"LinkedIn": ler_alerta_linkedin, "Gupy": ler_alerta_gupy}


def buscar_emails(conf, avisar=print, conectar=imaplib.IMAP4_SSL, agora=None):
    """Lê só mensagens dos remetentes configurados, sem marcar como lidas."""
    if not conf or not conf.get("ativo"):
        return []
    agora = agora or datetime.now()
    meses = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()  # o IMAP exige inglês
    inicio = agora - timedelta(days=conf.get("dias", 2))
    desde = f"{inicio.day:02d}-{meses[inicio.month - 1]}-{inicio.year}"
    vagas = []
    caixa = conectar(conf["servidor"])
    try:
        caixa.login(conf["usuario"], conf["senha_de_app"])
        for pasta in PASTAS_DE_EMAIL:
            if caixa.select(pasta, readonly=True)[0] != "OK":
                continue  # a pasta "Vagas" só existe para quem criou o filtro no Gmail
            for canal, remetentes in conf["remetentes"].items():
                for remetente in remetentes:
                    _, ids = caixa.search(None, "SINCE", desde, "FROM", f'"{remetente}"')
                    for numero in ids[0].split():
                        _, partes = caixa.fetch(numero, "(BODY.PEEK[])")
                        msg = email.message_from_bytes(partes[0][1], policy=email.policy.default)
                        corpo = msg.get_body(("html",))
                        if corpo is None:
                            continue
                        try:
                            recebido = msg["date"].datetime.isoformat()
                        except (AttributeError, TypeError):
                            recebido = None
                        achadas = LEITORES[canal](corpo.get_content(), recebido)
                        if not achadas:
                            avisar(f"  {canal}: e-mail sem vagas reconhecidas ({msg['subject']})")
                        vagas.extend(achadas)
    finally:
        try:
            caixa.logout()
        except Exception:
            pass
    return vagas
