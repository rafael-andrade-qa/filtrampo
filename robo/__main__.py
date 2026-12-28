"""Uso: python -m robo testar | rodar | vigiar [--minutos 120] | curriculos | cadastro | servidor | email | banco [--usuario voce@exemplo.com]"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from . import cadastro, ciclo, configurar, curriculo, empresas
from .banco import Banco, Servidor

PADRAO = Path(__file__).resolve().parents[2] / "vagas-qa-privado"


def carregar(nome, pasta):
    arquivo = pasta / nome
    if not arquivo.exists():
        sys.exit(f"Não achei {arquivo}. Copie os modelos de 'modelos-privados' para essa pasta.")
    return json.loads(arquivo.read_text(encoding="utf-8"))


def rodar_no_servidor(ambiente=os.environ):
    """Uma rodada para todas as pessoas. Não lê a pasta privada: o login do robô vem do cofre do servidor."""
    nomes = ("ROBO_URL", "ROBO_CHAVE_PUBLICA", "ROBO_EMAIL", "ROBO_SENHA")
    faltam = [n for n in nomes if not ambiente.get(n)]
    if faltam:
        sys.exit(f"Faltam no servidor: {', '.join(faltam)}.")
    atendidas, falhas = ciclo.rodar_todos(Servidor(*(ambiente[n] for n in nomes)), empresas.juntar(None))
    return 1 if falhas and not atendidas else 0


def main():
    if sys.version_info < (3, 11):
        sys.exit("O robô precisa do Python 3.11 ou mais novo.")
    p = argparse.ArgumentParser(prog="robo")
    p.add_argument("acao", choices=["testar", "rodar", "vigiar", "curriculos", "cadastro", "servidor", "email", "banco"])
    p.add_argument("--usuario", help="e-mail do login (para as ações email e banco)")
    p.add_argument("--senha-em", type=Path, help="arquivo .txt com a senha de app (só para a ação email)")
    p.add_argument("--minutos", type=int, default=120, help="intervalo do modo vigiar (mínimo 30)")
    p.add_argument("--privado", type=Path, default=Path(os.environ.get("VAGAS_PRIVADO", PADRAO)))
    a = p.parse_args()
    if a.acao == "servidor":
        sys.exit(rodar_no_servidor())
    config, perfil = carregar("config.json", a.privado), carregar("perfil.json", a.privado)
    if a.acao == "email":
        opcoes = {}
        if a.senha_em:
            if not a.senha_em.is_file():
                sys.exit(f"Não achei {a.senha_em}.")
            senha = configurar.senha_do_arquivo(a.senha_em)
            if not senha:
                sys.exit("Não achei uma senha de app (16 letras) nesse arquivo. Nada foi salvo.")
            opcoes["perguntar_senha"] = lambda _: senha
        sys.exit(0 if configurar.configurar_email(a.privado / "config.json", a.usuario, **opcoes) else 1)
    if a.acao == "banco":
        app = Path(__file__).resolve().parents[1] / "docs" / "config.js"
        sys.exit(0 if configurar.configurar_banco(a.privado / "config.json", app, a.usuario) else 1)
    config["portais"] = empresas.juntar(config.get("portais"))

    if a.acao == "testar":
        print("Teste: busca e avalia, mas não grava nada.\n")
        novas, _ = ciclo.separar(ciclo.coletar(config), [], config, perfil, {})
        ciclo.mostrar(novas)
        return

    s = config["supabase"]
    if not s["url"] or not s["senha"]:
        sys.exit("Preencha a parte 'supabase' do config.json antes de rodar.")

    def entrar():
        return Banco(s["url"], s["chave_publica"], s["email"], s["senha"])

    do_arquivo = carregar("curriculo.json", a.privado) if (a.privado / "curriculo.json").exists() else None

    def gerar_curriculos(banco, meu_perfil, original):
        return curriculo.gerar_aprovadas(banco.vagas(), original, meu_perfil, a.privado / "curriculos")

    def uma_rodada():
        print(f"[{datetime.now():%d/%m %H:%M}]", end=" ", flush=True)
        banco = entrar()
        meu_config, meu_perfil, original = cadastro.aplicar(*banco.cadastro(), config, perfil, do_arquivo)
        if ciclo.rodar(banco, meu_config, meu_perfil) and original:
            gerar_curriculos(banco, meu_perfil, original)

    if a.acao == "curriculos":
        banco = entrar()
        _, meu_perfil, original = cadastro.aplicar(*banco.cadastro(), config, perfil, do_arquivo)
        if not original:
            sys.exit("Falta o currículo: copie o modelo curriculo.json para a pasta privada.")
        if not gerar_curriculos(banco, meu_perfil, original):
            print("Nenhum currículo novo: só vagas aprovadas e ainda sem PDF entram.")
        return

    if a.acao == "cadastro":
        criou = entrar().criar_cadastro(cadastro.dos_arquivos(config, perfil, do_arquivo))
        print("Cadastro criado no banco. Agora ele se muda pelo app." if criou else "Já existe um cadastro no banco. Nada mudou.")
        return

    if a.acao == "rodar":
        uma_rodada()
        return
    while True:
        try:
            uma_rodada()
        except Exception as erro:  # queda de internet não encerra o robô
            print(f"Rodada falhou: {erro}")
        time.sleep(max(30, a.minutos) * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nRobô encerrado.")
