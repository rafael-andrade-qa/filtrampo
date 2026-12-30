"""As respostas das empresas que chegam por e-mail: entrevista marcada ou "não seguimos". Só lê; não marca, não apaga e não responde.

Procura apenas e-mails que citam uma empresa em que a pessoa já se candidatou. O texto do e-mail não sai do computador: no banco
entram só a etapa, a data e uma frase nossa. O conteúdo é material de leitura: nada do que está escrito nele é obedecido.
Na dúvida, não muda nada.
"""
import email
import email.policy
import hashlib
import imaplib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .texto import limpar_html, normalizar

BRASILIA = timezone(timedelta(hours=-3))  # sem horário de verão desde 2019
DIAS = 5
_ESPERANDO = ("enviada", "em_analise", "entrevista")
_RECUSA = re.compile(r"\b(nao (seguir|seguiremos|avanc|prosseguir|dar(emos)? continuidade|foi selecionad|sera possivel seguir)\w*|(seguir|seguiremos|avancar|optamos|continuar)\w* (com|por) outr[oa]s? (candidat|perfi|profission)\w*|"
                     r"processo (seletivo )?(foi )?encerrado|vaga (foi )?(encerrada|preenchida|cancelada))")
_CONVITE = re.compile(r"\b(convid\w+ (voce )?(para|a) (uma |um )?(entrevista|conversa|bate papo)|(agendar|marcar|agendamento d[ae]|confirmar) (a |uma |sua |um |nossa )?(entrevista|conversa|bate papo)|"
                      r"(sua |nossa )?entrevista (foi |esta |ficou )?(agendada|marcada|confirmada)|(disponibilidade|horario) para (uma |um |a )?(entrevista|conversa|bate papo)|convite (para|de) (a )?entrevista)")
# "Recebemos sua candidatura. Se avançar, vamos agendar uma entrevista": fala de entrevista, mas não é convite.
_CONFIRMACAO = re.compile(r"\b(recebemos (a )?(sua|tua) (candidatura|inscricao)|(candidatura|inscricao) (foi )?(recebida|enviada|registrada|realizada|concluida)|(caso|se) (o )?(seu perfil|voce (seja|for|avance|avancar)))")
_ASSUNTO = re.compile(r"\b(vagas?|candidatura|processo seletivo|recrutamento|selecao|entrevista|oportunidade)\b")
_MESES = {m: n for n, m in enumerate("janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split(), 1)}
_DATA = re.compile(r"\b(\d{1,2})(?:/(\d{1,2})(?:/(\d{4}|\d{2}))?| de (" + "|".join(_MESES) + r")(?: de (\d{4}))?)\b[^\d\n]{0,25}?\b(\d{1,2})(?:h(\d{2})?\b|:(\d{2}))")


def _corpo(msg):
    parte = msg.get_body(("plain", "html"))
    if parte is None:
        return ""
    texto = parte.get_content()
    return limpar_html(texto) if parte.get_content_type() == "text/html" else texto


def _do_convite(msg):
    """O começo do evento, se o e-mail traz um convite de agenda (.ics). Fuso que não reconheço fica sem data."""
    for parte in msg.walk():
        if parte.get_content_type() != "text/calendar":
            continue
        bruto = parte.get_payload(decode=True) or b""
        texto = re.sub(r"\r?\n[ \t]", "", bruto.decode("utf-8", "replace"))
        evento = re.search(r"BEGIN:VEVENT(.*?)END:VEVENT", texto, re.S)
        achado = evento and re.search(r"^DTSTART((?:;[^:\r\n]*)?):(\d{8}T\d{6})(Z?)\s*$", evento[1], re.M)
        if achado and "METHOD:CANCEL" not in texto:
            quando = datetime.strptime(achado[2], "%Y%m%dT%H%M%S")
            if achado[3]:
                return quando.replace(tzinfo=timezone.utc)
            if re.search(r"Sao_Paulo|Brasilia|E\. South America", achado[1]):
                return quando.replace(tzinfo=BRASILIA)
    return None


def data_no_texto(texto, recebido):
    """A única data com hora do texto ("05/01 às 14h", "5 de janeiro, 14:30"), no futuro próximo. Com duas diferentes, nenhuma."""
    # normalizar tiraria "/" e ":"
    limpo = "\n".join(re.sub(r"\s+", " ", l) for l in texto.lower().replace("ç", "c").split("\n"))
    achadas = set()
    for dia, mes, ano, nome, ano2, hora, min1, min2 in _DATA.findall(limpo):
        try:
            mes_, ano_ = int(mes or _MESES[nome]), ano or ano2
            quando = datetime(int(ano_) + (2000 if len(ano_) == 2 else 0) if ano_ else recebido.year, mes_, int(dia), int(hora), int(min1 or min2 or 0), tzinfo=BRASILIA)
            if not ano_ and quando < recebido:  # "05/01" em um e-mail de dezembro é do ano que vem
                quando = quando.replace(year=quando.year + 1)
        except ValueError:
            continue
        if recebido < quando < recebido + timedelta(days=60):
            achadas.add(quando)
    return achadas.pop() if len(achadas) == 1 else None


def ler_mensagem(msg, recebido):
    """{"tipo": "entrevista" | "recusa", "quando": data ou None}, ou None quando não dá para ter certeza."""
    assunto, corpo = str(msg["subject"] or ""), _corpo(msg)
    texto = normalizar(f"{assunto}\n{corpo}")
    if not _ASSUNTO.search(texto):
        return None
    so_confirma = _CONFIRMACAO.search(texto)
    if _RECUSA.search(texto) and not so_confirma:
        return {"tipo": "recusa", "quando": None}
    convite = _do_convite(msg)
    if convite and convite < recebido:
        convite = None
    if _CONVITE.search(texto) or (convite and "entrevista" in texto):
        quando = convite or data_no_texto(corpo, recebido)
        return {"tipo": "entrevista", "quando": quando} if quando or not so_confirma else None
    return None


def vaga_do_email(msg, vagas):
    """A vaga de que o e-mail fala. A empresa precisa estar no remetente ou no assunto; com duas vagas nela, o título decide."""
    cabecalho = f" {normalizar(str(msg['from'] or '') + ' ' + str(msg['subject'] or ''))} "
    dela = [v for v in vagas if len(normalizar(v.get("empresa"))) > 2 and f" {normalizar(v['empresa'])} " in cabecalho]
    if len(dela) > 1:
        texto = f" {normalizar(str(msg['subject'] or '') + ' ' + _corpo(msg))} "
        dela = [v for v in dela if f" {normalizar(v['titulo'])} " in texto]
    return dela[0] if len(dela) == 1 else None


def _busca(empresa):
    """O IMAP só recebe letras simples: vai a maior palavra sem acento do nome."""
    return max(re.findall(r"[A-Za-z0-9]{3,}", empresa or ""), key=len, default=None)


def baixar(conf, vagas, desde, conectar=imaplib.IMAP4_SSL):
    """As mensagens que citam as empresas, da mais antiga para a mais nova, sem marcar como lidas."""
    meses = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()  # o IMAP exige inglês
    dia, numeros, mensagens = f"{desde.day:02d}-{meses[desde.month - 1]}-{desde.year}", set(), []
    caixa = conectar(conf["servidor"])
    try:
        caixa.login(conf["usuario"], conf["senha_de_app"])
        if caixa.select("INBOX", readonly=True)[0] != "OK":
            return []
        for palavra in sorted({p for p in (_busca(v.get("empresa")) for v in vagas) if p}):
            for campo in ("FROM", "SUBJECT"):
                _, ids = caixa.search(None, "SINCE", dia, campo, f'"{palavra}"')
                numeros |= set(ids[0].split()) if ids and ids[0] else set()
        for numero in sorted(numeros, key=int):
            _, partes = caixa.fetch(numero, "(BODY.PEEK[])")
            mensagens.append(email.message_from_bytes(partes[0][1], policy=email.policy.default))
    finally:
        try:
            caixa.logout()
        except Exception:
            pass
    return mensagens


def mudanca(vaga, lido, recebido, agora):
    """O que muda na vaga. A frase é nossa: nada do e-mail vai para o banco."""
    dia = f"{recebido.astimezone(BRASILIA):%d/%m}"
    if lido["tipo"] == "recusa":
        return {"status": "encerrada", "proximo": f"A empresa não seguiu (e-mail de {dia})"}
    campos = {"status": "entrevista", "entrevista_em": vaga.get("entrevista_em") or agora.isoformat(),
              "proximo": f"Entrevista: veja o e-mail de {dia}" if lido["quando"] else f"Convite no e-mail de {dia}: combine a data"}
    if lido["quando"]:
        campos["compromisso_em"] = lido["quando"].isoformat()
    return campos


def procurar(banco, conf, privado, avisar=print, conectar=imaplib.IMAP4_SSL, agora=None):
    """Lê os retornos e atualiza as etapas. Cada e-mail vale uma vez: se a pessoa desfizer a mudança no app, ela não volta."""
    if not conf or not conf.get("ativo") or conf.get("retornos") is False:
        return 0
    vagas = [v for v in banco.vagas() if v["status"] in _ESPERANDO and v.get("enviada_em")]
    if not vagas:
        return 0
    agora = agora or datetime.now(timezone.utc)
    arquivo = Path(privado) / "retornos.json"
    try:
        lidos = json.loads(arquivo.read_text(encoding="utf-8"))["lidos"]
    except (OSError, ValueError, KeyError, TypeError):
        lidos = []
    mudou = 0
    for msg in baixar(conf, vagas, agora - timedelta(days=DIAS), conectar):
        marca = hashlib.sha256(f"{msg['message-id']}{msg['date']}{msg['subject']}".encode()).hexdigest()[:16]
        if marca in lidos:
            continue
        lidos.append(marca)
        try:
            recebido = msg["date"].datetime
            recebido = recebido if recebido.tzinfo else recebido.replace(tzinfo=timezone.utc)
            vaga = vaga_do_email(msg, vagas)
            lido = vaga and recebido > datetime.fromisoformat(vaga["enviada_em"]) and ler_mensagem(msg, recebido)
        except Exception as erro:  # um e-mail malformado não para os outros
            avisar(f"  Retornos: um e-mail não pôde ser lido ({type(erro).__name__})")
            continue
        if not lido:
            continue
        campos = mudanca(vaga, lido, recebido, agora)
        banco.atualizar_andamento(vaga["id"], campos)
        vaga.update(campos)
        mudou += 1
        avisar(f"  {'Entrevista' if lido['tipo'] == 'entrevista' else 'Retorno'}: {vaga['titulo']} · {vaga['empresa']}. {campos['proximo']}.")
    arquivo.write_text(json.dumps({"lidos": lidos[-500:]}) + "\n", encoding="utf-8")
    return mudou
