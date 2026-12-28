"""Preenche os logins do config.json (e-mail e banco) sem mostrar nem registrar as senhas."""
import getpass
import imaplib
import json
import os
import re

from . import ia
from .banco import Banco, ErroBanco

_SENHA_DE_APP = re.compile(r"(?<![a-z])[a-z]{4}(?:[ \xa0]?[a-z]{4}){3}(?![a-z])")


def senha_do_arquivo(arquivo):
    """Acha a senha de app (16 letras, com ou sem espaços) em um .txt. Devolve '' se não houver exatamente uma."""
    bruto = arquivo.read_bytes()
    texto = bruto.decode("utf-16" if bruto[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    achadas = {"".join(s.split()) for linha in texto.splitlines() for s in
               ([linha.strip()] if _SENHA_DE_APP.fullmatch(linha.strip()) else [])}
    if not achadas:
        achadas = {"".join(s.split()) for s in _SENHA_DE_APP.findall(texto)}
    return achadas.pop() if len(achadas) == 1 else ""


def configurar_email(arquivo, usuario=None, avisar=print, perguntar=input,
                     perguntar_senha=getpass.getpass, conectar=imaplib.IMAP4_SSL):
    """Pede a senha de app, testa a entrada e só então salva. Devolve True se deu certo."""
    config = json.loads(arquivo.read_text(encoding="utf-8"))
    conf = config.setdefault("email", {})
    usuario = (usuario or perguntar("Gmail que recebe os alertas: ")).strip()
    if perguntar_senha is getpass.getpass:
        avisar("Cole a senha de app e aperte Enter. Ela não aparece na tela.")
    senha = "".join(perguntar_senha("Senha de app: ").split())  # o Google mostra com espaços
    if not usuario or not senha:
        avisar("Faltou o e-mail ou a senha. Nada foi salvo.")
        return False
    try:
        caixa = conectar(conf.get("servidor") or "imap.gmail.com")
        try:
            caixa.login(usuario, senha)
        finally:
            try:
                caixa.logout()
            except Exception:
                pass
    except (imaplib.IMAP4.error, OSError):
        avisar("O Gmail não aceitou a entrada. Confira o e-mail, a senha de app e a internet. Nada foi salvo.")
        return False
    conf.update(usuario=usuario, senha_de_app=senha, ativo=True)
    _salvar(arquivo, config)
    avisar("Pronto: o Gmail aceitou a entrada e a leitura dos alertas está ligada.")
    return True


def chave_do_arquivo(arquivo):
    """Acha a chave da API em um .txt. Devolve '' se não houver exatamente uma."""
    bruto = arquivo.read_bytes()
    texto = bruto.decode("utf-16" if bruto[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    achadas = set(re.findall(r"sk-ant-[\w-]{20,}", texto))
    return achadas.pop() if len(achadas) == 1 else ""


def configurar_ia(pasta, avisar=print, perguntar_chave=getpass.getpass, contar=ia.contar):
    """Pede a chave da API da Anthropic, testa sem custo e só então salva. Devolve True se deu certo."""
    if perguntar_chave is getpass.getpass:
        avisar("Cole a chave da API da Anthropic e aperte Enter. Ela não aparece na tela.")
    chave = perguntar_chave("Chave da API: ").strip()
    if not chave:
        avisar("Faltou a chave. Nada foi salvo.")
        return False
    try:
        contar("Teste", "Teste", {"type": "object", "properties": {}, "required": [], "additionalProperties": False}, ia.PADRAO, chave)
    except ia.ErroIA as erro:
        avisar(f"{erro} Nada foi salvo.")
        return False
    (pasta / ia.ARQUIVO_DA_CHAVE).write_text(chave + "\n", encoding="utf-8")
    avisar("Pronto: a chave funciona e foi salva na pasta privada.")
    return True


def _salvar(arquivo, config):
    provisorio = arquivo.with_name(arquivo.name + ".tmp")
    provisorio.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(provisorio, arquivo)


def endereco_do_app(config_js):
    """URL e chave pública que o app já usa, para não digitar duas vezes."""
    texto = config_js.read_text(encoding="utf-8")
    return tuple(re.search(rf'{nome}\s*=\s*"([^"]*)"', texto).group(1) for nome in ("SUPABASE_URL", "SUPABASE_CHAVE_PUBLICA"))


def configurar_banco(arquivo, config_js, usuario=None, avisar=print, perguntar=input,
                     perguntar_senha=getpass.getpass, conectar=Banco):
    """Pede o login do app, testa no Supabase e só então salva. Devolve True se deu certo."""
    url, chave = endereco_do_app(config_js)
    if not url or not chave:
        avisar("Preencha docs/config.js com a URL e a chave pública antes. Nada foi salvo.")
        return False
    usuario = (usuario or perguntar("E-mail do login do app: ")).strip()
    if perguntar_senha is getpass.getpass:
        avisar("Digite a senha do app e aperte Enter. Ela não aparece na tela.")
    senha = perguntar_senha("Senha do app: ")
    if not usuario or not senha:
        avisar("Faltou o e-mail ou a senha. Nada foi salvo.")
        return False
    try:
        conectar(url, chave, usuario, senha).vagas()  # confere o login e se as tabelas existem
    except (ErroBanco, OSError) as erro:
        avisar(f"O banco não aceitou a entrada. Nada foi salvo. Detalhe: {erro}")
        return False
    config = json.loads(arquivo.read_text(encoding="utf-8"))
    config["supabase"] = {**config.get("supabase", {}), "url": url, "chave_publica": chave, "email": usuario, "senha": senha}
    _salvar(arquivo, config)
    avisar("Pronto: o robô entrou no banco e o login foi salvo.")
    return True
