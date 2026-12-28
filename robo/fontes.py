"""Lê vagas de APIs públicas de carreira e de alertas recebidos por e-mail."""
import email
import email.policy
import imaplib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

from .cadastro import CARGO_PADRAO, CARGOS
from .regras import modalidade_da_vaga
from .texto import limpar_html

# O robô nunca abre páginas do LinkedIn: o contrato de usuário proíbe acesso automatizado.
DOMINIOS_PROIBIDOS = ("linkedin.com", "lnkd.in")
LIMITE_BYTES = 15_000_000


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


def baixar(url):
    _conferir(url)
    pedido = urllib.request.Request(url, headers={"User-Agent": "vagas-qa/1.0 (uso pessoal)"})
    with urllib.request.build_opener(_Redirecionar).open(pedido, timeout=30) as resposta:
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


# ---------- Himalayas: API pública de vagas remotas ----------
# Condições (himalayas.app/api): usar o link sem alterar, dar crédito, retirar as encerradas e não repassar a outros agregadores.

_HIMALAYAS = "https://himalayas.app/jobs/api/search?q={}&country=BR&languages=pt&sort=recent&page={}"
MAXIMO_DE_PAGINAS = 8


def ler_himalayas(dados, agora=None):
    agora = (agora or datetime.now(timezone.utc)).timestamp()
    for v in dados.get("jobs", []):
        if (v.get("expiryDate") or agora) < agora:
            continue
        paises = v.get("locationRestrictions") or []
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
        yield dict(vaga, local="Remoto, Brasil" if vaga["modalidade"] == "remoto" else "Brasil")


def encerradas_na_himalayas(links, avisar=print, obter=baixar, pausa=1.5):
    """Dos links dados, os que a Himalayas diz que fecharam (410). Na dúvida, a vaga fica."""
    fechadas = set()
    for link in links:
        partes = urllib.parse.urlsplit(link)
        if partes.hostname != "himalayas.app" or not re.fullmatch(r"/companies/[^/]+/jobs/[^/]+", partes.path):
            continue
        try:
            obter(f"https://himalayas.app/jobs/api{partes.path}")
        except urllib.error.HTTPError as erro:
            if erro.code == 410:
                fechadas.add(link)
            elif erro.code == 429:
                avisar("  Himalayas: limite de consultas; o resto fica para a próxima busca")
                break
        except Exception as erro:
            avisar(f"  Himalayas: não deu para conferir se há vagas encerradas ({type(erro).__name__})")
            break
        time.sleep(pausa)
    return fechadas


def buscar_himalayas(avisar=print, obter=baixar, pausa=1.5, buscas=CARGOS[CARGO_PADRAO]["buscas"]):
    unicas = {}
    for busca in buscas:
        for pagina in range(1, MAXIMO_DE_PAGINAS + 1):
            try:
                dados = json.loads(obter(_HIMALAYAS.format(urllib.parse.quote(busca), pagina))[1])
                for vaga in ler_himalayas(dados):
                    unicas.setdefault(vaga["link"], vaga)
            except Exception as erro:
                avisar(f"  Himalayas ({busca}): não deu para ler ({erro})")
                break
            time.sleep(pausa)
            if pagina * (dados.get("limit") or 20) >= (dados.get("totalCount") or 0):
                break
    return list(unicas.values())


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
