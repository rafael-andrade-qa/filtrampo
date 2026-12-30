"""Uso: python -m robo testar | rodar | vigiar [--minutos 120] | curriculos | cadastro | servidor | email | banco [--usuario voce@exemplo.com]

Currículo: avaliar [--vaga 1] [--ia] | aplicar --itens 1,3 | chave-ia | comparar-ia [--teto 0.5]

Candidatura: candidatar [--vaga 1 | --link https://...]
Prospecção: importar (vagas prospectadas pelo Muse, em prospectadas.json na pasta privada)"""
import argparse
import json
import os
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import avaliador, cadastro, candidatura, ciclo, configurar, curriculo, empresas, fila, ia, muse, navegador, prospeccao, regras, retornos, sob_medida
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


def avaliar_curriculo(original, vagas, config, a):
    """Sem --vaga, mostra a nota ATS nas melhores vagas. Com --ia, faz também a leitura humana e guarda as sugestões."""
    melhores = avaliador.melhores(vagas)
    if not melhores:
        sys.exit("Nenhuma vaga com descrição para comparar.")
    if not a.vaga and not a.ia:
        print("Nota ATS estimada do seu currículo nas melhores vagas:")
        for n, v in enumerate(melhores, 1):
            nota = avaliador.ats(original, v, config)
            print(f"  {n:2d}. {nota['nota']:3d}  {v['titulo']} · {v['empresa']}" + (f"  (faltam: {', '.join(nota['faltam'][:4])})" if nota["faltam"] else ""))
        print("Detalhes: python -m robo avaliar --vaga 1   Com sugestões: acrescente --ia")
        return
    if not 1 <= (a.vaga or 1) <= len(melhores):
        sys.exit(f"Escolha uma vaga de 1 a {len(melhores)}.")
    vaga, leitura, uso = melhores[(a.vaga or 1) - 1], None, None
    if a.ia:
        try:
            leitura, uso = avaliador.humana(original, vaga, a.modelo, a.esforco, ia.ler_chave(a.privado))
        except ia.ErroIA as erro:
            sys.exit(str(erro))
        gravar(a.privado / "avaliacao.json", {"vaga": vaga["titulo"], "modelo": a.modelo, "curriculo": original, **leitura})
    print(f"{vaga['titulo']} · {vaga['empresa']}\n")
    avaliador.mostrar(avaliador.ats(original, vaga, config), leitura, uso)
    if leitura and leitura["melhorias"]:
        print("\nPara aceitar melhorias prontas: python -m robo aplicar --itens 1,2")


def atender_app(banco, config, ler_chave, avaliar=avaliador.para_o_app):
    """Faz a avaliação pedida no app, se houver. Devolve True se havia pedido."""
    pedido = banco.pegar_avaliacao()
    if not pedido:
        return False
    agora = lambda: datetime.now(timezone.utc).isoformat()
    try:
        linha, grupos = banco.cadastro()
        if not (linha and linha.get("curriculo")):
            raise ia.ErroIA("Falta o currículo no Perfil.")
        meu_config, _, original = cadastro.aplicar(linha, grupos, config, {})
        resultado = avaliar(original, banco.vagas(), meu_config, pedido["respostas"], ler_chave())
    except Exception as erro:
        print(f"  Avaliação do currículo falhou: {erro}")
        # O detalhe técnico fica aqui; no app, só o que ajuda a pessoa.
        banco.concluir_avaliacao(situacao="erro", erro=str(erro)[:300] if isinstance(erro, ia.ErroIA) else "A análise falhou. Tente de novo.", pronta_em=agora())
        return True
    banco.concluir_avaliacao(situacao="pronta", erro=None, curriculo=original, resultado=resultado, pronta_em=agora())
    print("  Currículo avaliado a pedido do app.")
    return True


def esperar_atendendo(segundos, entrar, atender, relogio=time.monotonic, dormir=time.sleep):
    """Olha a cada 10 segundos se há um pedido do app."""
    fim, banco, entrou, falhou = relogio() + segundos, None, 0, False
    while relogio() < fim:
        try:
            if not banco or relogio() - entrou > 3000:  # a entrada vence em uma hora
                banco, entrou = entrar(), relogio()
            atender(banco)
            falhou = False
        except Exception as erro:
            if not falhou:
                print(f"Sem falar com o app: {erro}")
            banco, falhou = None, True
        dormir(60 if falhou else 10)


def usar_curriculo(pasta, antigo, novo, banco):
    """Passa a usar o currículo novo. O anterior fica guardado antes, com data e hora no nome."""
    copia = pasta / f"curriculo-antes-{datetime.now():%Y%m%d-%H%M%S}.json"
    gravar(copia, antigo)
    if not banco.trocar_curriculo(antigo, novo):
        copia.unlink()
        return None
    return copia


def aplicar_melhorias(a):
    """Grava um currículo novo ao lado do original, que só muda com --usar."""
    guardada = carregar("avaliacao.json", a.privado)
    try:
        escolhidas = [guardada["melhorias"][int(n) - 1] for n in (a.itens or "").split(",") if int(n) >= 1]
    except (ValueError, IndexError):
        escolhidas = []
    if not escolhidas:
        sys.exit(f"Informe os números das melhorias, de 1 a {len(guardada['melhorias'])}: --itens 1,2")
    novo = avaliador.aplicar(guardada["curriculo"], escolhidas)
    gravar(a.privado / "curriculo-melhorado.json", novo)
    curriculo.imprimir_pdf(curriculo.em_html(novo), a.privado / "curriculos" / "curriculo-melhorado.pdf")
    print(f"{len(escolhidas)} melhoria(s) em {a.privado / 'curriculos' / 'curriculo-melhorado.pdf'}.")
    if not a.usar:
        print("O currículo em uso não mudou. Para passar a usar este, repita com --usar.")
        return
    s = carregar("config.json", a.privado)["supabase"]
    copia = usar_curriculo(a.privado, guardada["curriculo"], novo, Banco(s["url"], s["chave_publica"], s["email"], s["senha"]))
    if not copia:
        sys.exit("O currículo mudou depois da avaliação, então nada foi trocado. Avalie de novo.")
    print(f"Este é agora o currículo em uso. O anterior está em {copia.name}.")


def escolher_vaga(banco, a):
    """A vaga pedida no comando, ou None depois de mostrar a lista."""
    aprovadas = [v for v in banco.vagas() if v["status"] == "aprovada"]
    if not a.link and not a.vaga:
        if not aprovadas:
            sys.exit("Nenhuma vaga aprovada. Aprove no app ou use --link com o endereço da vaga.")
        for n, v in enumerate(aprovadas, 1):
            print(f"  {n:2d}. {v['titulo']} · {v['empresa']}  ({candidatura.site_do_formulario(v['link']) or candidatura.site_com_conta(v['link']) or 'você abre o formulário'})")
        print("Para começar: python -m robo candidatar --vaga 1")
        return None
    if a.link:
        if not a.link.startswith("https://"):
            sys.exit("O endereço da vaga precisa começar com https://")
        vaga = next((v for v in aprovadas if v["link"] == a.link), None) or {"titulo": "", "empresa": candidatura.empresa_do_link(a.link), "link": a.link}
        vaga.setdefault("chave", regras.chave({"link": a.link}))
        return vaga
    if not 1 <= a.vaga <= len(aprovadas):
        sys.exit(f"Escolha uma vaga de 1 a {len(aprovadas)}.")
    return aprovadas[a.vaga - 1]


def candidatar(banco, original, perfil, config, vaga, privado, contar=lambda situacao, faltam=0, recado=None: None, espera=600):
    """Abre a vaga em uma janela, preenche o que sabe e espera. Quem confere e envia é a pessoa.

    contar recebe cada situação, para o app mostrar. Só termina sem erro se o site confirmar o envio."""
    guardadas, respostas = privado / "candidaturas", banco.respostas_prontas()
    dados, prontas = candidatura.dados_da_pessoa(original, respostas, vaga, banco.respostas(), config),candidatura.respostas_prontas(respostas)

    def conferir(vaga):
        motivo = candidatura.impedimento(vaga, config["bloqueio"],candidatura.registros(guardadas))
        if motivo:
            raise candidatura.Parou(f"Parei: {motivo}.")

    def registrar(*o_que, **mais):
        candidatura.registrar(*o_que, **mais)
        mandar_resumo(banco, guardadas, vaga, o_que[-1])

    def concluir(feitos, faltam, pdf, perguntadas, escritos):
        registrar(guardadas, vaga, feitos, faltam, pdf, enviada=True)
        if vaga.get("id"):
            banco.marcar_enviada(vaga["id"], datetime.now(timezone.utc).isoformat())
        contar("enviada")
        print("Candidatura enviada. Já marquei no app." if vaga.get("id") else "Candidatura enviada.")
        aprender(perguntadas, escritos)

    def aprender(perguntadas, escritos):
        novas = candidatura.aprendidas(perguntadas, escritos, vaga, dados)
        banco.guardar_aprendidas(novas)
        if novas:
            print(f"Respostas guardadas para as próximas vagas: {len(novas)}. Confira no app, em Perfil > Respostas prontas.")

    def na_conta(janela, site, pdf):
        """Sólides, Gupy e sites que não conhecemos (site None): a pessoa avança e o bot completa cada página que aparece."""
        if site:
            contar("abrir", recado=candidatura.AVISO_DA_CONTA[site])
            print(candidatura.AVISO_DA_CONTA[site])
        else:
            contar("preenchendo")
            print("Site novo para mim. Vou preencher o que reconhecer.")
        feitos, faltam, perguntadas = [], [], []

        def pagina_pronta(tipo, escritos, vazios):
            obrigatorios = [c for c in vazios if c["obrigatorio"] and not c["valor"]]
            novas = candidatura.para_perguntar(candidatura.perguntas_da_pagina(tipo, vazios), vaga, dados)
            feitos.extend(escritos)
            faltam.extend(vazios)
            perguntadas.extend(novas)
            registrar(guardadas, vaga, feitos, faltam, pdf)
            if novas:
                banco.perguntar_no_app(novas)
            if escritos or obrigatorios:
                contar("conferir", len(obrigatorios))
                print(f"\nPreenchi {len(escritos)} nesta página. Faltam {len(obrigatorios)} obrigatórios, para você responder na janela.")

        enviou, escritos = navegador.acompanhar(janela.contexto, vaga["link"], dados, prontas, pdf, lambda endereco: conferir(dict(vaga, link=endereco)), pagina_pronta)
        if not enviou:
            aprender(perguntadas, escritos)
            raise candidatura.Parou("A janela foi fechada sem confirmação de envio. Se você enviou, marque no app.")
        concluir(feitos, faltam, pdf, perguntadas, escritos)
        janela.esperar_fechar()  # o site pode pedir mais um passo, como o teste de perfil

    conferir(vaga)
    aprendizado = muse.ler_aprendizado(privado)
    quem, motivo = muse.quem_dirige(vaga["link"], muse.roteiro_conhecido(aprendizado, vaga["link"]))
    if quem == muse.MUSE and muse.ativo(privado):
        pdf = sob_medida.preparar(privado, original, vaga, perfil, config)
        exemplos = muse.exemplos_de_enviadas(candidatura.registros(guardadas), banco.vagas()) + fila.anteriores(guardadas)
        pacote = muse.montar_pacote(vaga, original, dados, prontas, aprendizado["orientacoes"], exemplos, muse.envia(privado))
        pacote["curriculo_pdf"] = str(pdf)
        pacote["equivalencias"] = aprendizado["equivalencias"]
        pacote["registro"] = muse.como_registrar(guardadas, vaga, muse.envia(privado))
        muse.limpar_conferencia(guardadas, vaga)
        arquivo = muse.guardar_pacote(guardadas, vaga, pacote)
        if vaga.get("id"):
            banco.guardar_resumo(vaga["id"], None)  # pedido refeito não mostra o resumo do anterior
        contar("muse", recado=" ".join(filter(None, ("Esperando o Muse. A vaga já está na fila dele.", "Ele envia quando tudo estiver respondido." if muse.envia(privado) else "", sob_medida.aviso_de_gasto(privado), sob_medida.resumo_da_vaga(pdf)))))
        if sob_medida.aviso_de_gasto(privado):
            print(f"  {sob_medida.aviso_de_gasto(privado)}")
        print(f"Esta fica com o Muse ({motivo}). Pacote guardado em {arquivo}.")
        print(("Ele preenche e envia quando tudo estiver respondido." if muse.envia(privado) else "Ele preenche e para antes de enviar; quem envia é você.") + " Sem tarefa agendada, peça ao Muse para atender a fila (MUSE.md).")
        return
    try:
        with navegador.Janela(privado / "navegador") as janela:
            def completar(pagina):
                """Sem o texto do anúncio, vale o da página aberta: nele também pode haver empresa bloqueada."""
                if not vaga.get("descricao"):
                    vaga.update(titulo=vaga["titulo"] or pagina.title(), descricao=pagina.locator("body").inner_text())
                    conferir(vaga)

            def pdf_da_vaga():
                return sob_medida.preparar(privado, original, vaga, perfil, config)

            conhecido, conta = candidatura.site_do_formulario(vaga["link"]), candidatura.site_com_conta(vaga["link"])
            if candidatura.anuncio_fora(vaga["link"]):
                janela.pedir_endereco(vaga)
                contar("abrir", recado=candidatura.AVISO_DO_ANUNCIO)
                print(candidatura.AVISO_DO_ANUNCIO)
            else:
                pagina = janela.abrir(vaga["link"])
                completar(pagina)
                if conta:
                    return na_conta(janela, conta, pdf_da_vaga())
                if conhecido:
                    pagina.goto(candidatura.endereco_do_formulario(vaga["link"]), wait_until="domcontentloaded")
                else:
                    contar("abrir")
                    print("Na janela que abriu, vá até o formulário de candidatura. Eu preencho o que reconhecer.")
            quadro = navegador.esperar_formulario(janela.contexto, 20 if conhecido else espera, geral=not conhecido)
            if not quadro:
                raise candidatura.Parou("Não achei o formulário. A vaga pode ter encerrado." if conhecido else "Não cheguei a um formulário que eu saiba preencher. Se você enviou por conta própria, toque em Já enviei.")
            if not conhecido:  # só agora dá para ver de quem é o formulário
                conferir(dict(vaga, link=quadro.url))
                completar(quadro.page)
            pdf = pdf_da_vaga()
            if not conhecido:
                if not candidatura.site_do_formulario(quadro.url):
                    return na_conta(janela, candidatura.site_com_conta(quadro.url), pdf)
            contar("preenchendo")
            print("Preenchendo...")
            feitos, faltam = navegador.preencher(quadro, dados, prontas, pdf)
            registrar(guardadas, vaga, feitos, faltam, pdf)
            print(f"\nPreenchi {len(feitos)}: {', '.join(c['rotulo'] for c, _ in feitos)}")
            obrigatorios = [c for c in faltam if c["obrigatorio"]]
            contar("conferir", sum(not c["valor"] for c in obrigatorios))
            if obrigatorios:
                print(f"\nFaltam {len(obrigatorios)} obrigatórios, para você responder na janela:")
                print("\n".join(f"  - {c['rotulo'][:110]}" + (" (o site já preencheu: confira)" if c["valor"] else "") for c in obrigatorios))
            print("\nConfira tudo e envie na própria janela. Eu não envio. Para desistir, feche a janela.")
            navegador.ler_opcoes(quadro, [c for c in obrigatorios if candidatura.chave_da_resposta(c, vaga, dados)])
            perguntadas = candidatura.para_perguntar(faltam, vaga, dados)
            banco.perguntar_no_app(perguntadas)
            enviou, escritos = navegador.esperar_envio(quadro)
            if not enviou:
                raise candidatura.Parou("A janela foi fechada sem confirmação de envio. Se você enviou, marque no app.")
            concluir(feitos, faltam, pdf, perguntadas, escritos)
    except navegador.SemNavegador as erro:
        raise candidatura.Parou(str(erro)) from None


def atender_candidatura(banco, config, perfil, do_arquivo, privado, fazer=candidatar):
    """Preenche a vaga pedida no app, se houver. Uma por vez: a próxima espera a janela fechar."""
    id_ = banco.pegar_candidatura()
    if not id_:
        return False
    contar = lambda situacao, faltam=0, recado=None: banco.situar_candidatura(id_, situacao=situacao, faltam=faltam, recado=recado)
    try:
        meu_config, meu_perfil, original = cadastro.aplicar(*banco.cadastro(), config, perfil, do_arquivo)
        vaga = next((v for v in banco.vagas() if v["id"] == id_ and v["status"] == "aprovada"), None)
        if not original:
            raise candidatura.Parou("Falta o currículo no Perfil.")
        if not vaga:
            raise candidatura.Parou("A vaga não está mais em Para enviar.")
        print(f"\nCandidatura pedida no app: {vaga['titulo']} · {vaga['empresa']}")
        # Quem pediu pode estar longe do computador: a janela espera até ser fechada.
        fazer(banco, original, meu_perfil, meu_config, vaga, privado, contar, float("inf"))
    except candidatura.Parou as motivo:
        print(f"  {motivo}")
        contar("parou", recado=str(motivo)[:300])
    except Exception as erro:
        # O detalhe técnico fica aqui; no app, só o que ajuda a pessoa.
        print(f"  Candidatura falhou: {erro}")
        contar("erro", recado="A janela fechou ou a página falhou.")
    return True


def mandar_resumo(banco, guardadas, vaga, pdf):
    """O resumo da candidatura para o app. Vaga fora do app não tem onde mostrar."""
    registro = next((r for r in candidatura.registros(guardadas) if r.get("chave") == vaga["chave"]), None)
    if vaga.get("id") and registro:
        banco.guardar_resumo(vaga["id"], muse.resumo_para_o_app(registro, pdf))


def registrar_muse(banco, config, perfil, do_arquivo, privado, avisar=print):
    """Guarda o que o Muse preencheu, aprende e aponta o que conferir. Sem arquivo dele, nem consulta o banco."""
    guardadas = privado / "candidaturas"
    pedidos = muse.pedidos_de_conferencia(guardadas) if muse.ativo(privado) else []
    if not pedidos:
        return
    meu_config, _, original = cadastro.aplicar(*banco.cadastro(), config, perfil, do_arquivo)
    if not original:
        return
    vagas, respostas, anos = banco.vagas(), banco.respostas_prontas(), banco.respostas()
    dados_da_vaga = lambda vaga: (candidatura.dados_da_pessoa(original, respostas, vaga, anos, meu_config), candidatura.respostas_prontas(respostas))
    pdf_da_vaga = lambda vaga: curriculo.caminho_do_pdf(privado / "curriculos", original, vaga)
    autorizada = lambda vaga: muse.envia(privado) and vaga["id"] in banco.candidaturas_do_muse()
    duvidas_da_vaga = lambda vaga: [d for d in banco.duvidas() if d["chave"].startswith(f"{fila.DUVIDA}{vaga['id']}:")]
    marcar_enviada = lambda vaga: banco.marcar_enviada(vaga["id"], datetime.now(timezone.utc).isoformat())

    def contar(vaga, situacao, faltam, recado):
        mandar_resumo(banco, guardadas, vaga, pdf_da_vaga(vaga))
        banco.situar_candidatura(vaga["id"], situacao=situacao, faltam=faltam, recado=recado[:300])

    def aprender(perguntas, novas):
        banco.perguntar_no_app(perguntas)
        banco.guardar_aprendidas(novas)

    for arquivo in pedidos:
        resumo = muse.registrar_pedido(arquivo, vagas, original, dados_da_vaga, meu_config["bloqueio"],
                                      pdf_da_vaga, contar, aprender, autorizada, duvidas_da_vaga, marcar_enviada)
        if resumo:
            avisar(f"Muse: {resumo}.")


def atender_fila(banco, privado):
    """Deixa em candidaturas/fila/fila.json o que o Muse pode atender agora, já com o que a pessoa respondeu no app."""
    if muse.ativo(privado):
        fila.atualizar(banco, privado / "candidaturas")


def gravar(arquivo, dados):
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def comparar_ia(a):
    chave = ia.ler_chave(a.privado)
    if not chave:
        sys.exit("Falta a chave da API. Rode: python -m robo chave-ia")
    casos = json.loads((Path(__file__).resolve().parents[1] / "tests" / "casos_ia.json").read_text(encoding="utf-8"))["casos"]
    opcoes = [(ia.PADRAO, "medium"), ("claude-sonnet-5-6", "medium"), ("claude-sonnet-5-6", "low"), ("claude-haiku-5-5", "medium")]
    print(f"{len(casos)} currículos fictícios em {len(opcoes)} opções. Teto de gasto: US$ {a.teto:.2f}\n")
    avaliador.comparar(casos, opcoes, chave, a.teto)


def main():
    if sys.version_info < (3, 11):
        sys.exit("O robô precisa do Python 3.11 ou mais novo.")
    p = argparse.ArgumentParser(prog="robo")
    p.add_argument("acao", choices=["testar", "rodar", "vigiar", "curriculos", "cadastro", "servidor", "email", "banco", "avaliar", "aplicar", "chave-ia", "comparar-ia", "candidatar", "importar"])
    p.add_argument("--vaga", type=int, help="número da vaga na lista da ação avaliar ou candidatar")
    p.add_argument("--link", help="na ação candidatar, o endereço de uma vaga que não está no app")
    p.add_argument("--ia", action="store_true", help="na ação avaliar, pede também a leitura da IA (pago)")
    p.add_argument("--modelo", choices=list(ia.PRECOS), default=ia.PADRAO)
    p.add_argument("--esforco", choices=["low", "medium", "high"], default="medium")
    p.add_argument("--itens", help="melhorias a aceitar na ação aplicar, como 1,3")
    p.add_argument("--usar", action="store_true", help="na ação aplicar, passa a usar o currículo novo e guarda o anterior")
    p.add_argument("--teto", type=float, default=0.5, help="gasto máximo em dólar da ação comparar-ia")
    p.add_argument("--usuario", help="e-mail do login (para as ações email e banco)")
    p.add_argument("--senha-em", type=Path, help="arquivo .txt com a senha de app (ação email) ou a chave da API (ação chave-ia)")
    p.add_argument("--minutos", type=int, default=120, help="intervalo do modo vigiar (mínimo 30)")
    p.add_argument("--privado", type=Path, default=Path(os.environ.get("VAGAS_PRIVADO", PADRAO)))
    a = p.parse_args()
    if a.acao == "servidor":
        sys.exit(rodar_no_servidor())
    if a.acao == "chave-ia":
        opcoes = {}
        if a.senha_em:
            chave = configurar.chave_do_arquivo(a.senha_em) if a.senha_em.is_file() else ""
            if not chave:
                sys.exit("Não achei uma chave da API nesse arquivo. Nada foi salvo.")
            opcoes["perguntar_chave"] = lambda _: chave
        sys.exit(0 if configurar.configurar_ia(a.privado, **opcoes) else 1)
    if a.acao in ("comparar-ia", "aplicar"):
        return comparar_ia(a) if a.acao == "comparar-ia" else aplicar_melhorias(a)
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

    if a.acao == "importar":
        banco = entrar()
        meu_config, meu_perfil, _ = cadastro.aplicar(*banco.cadastro(), config, perfil, do_arquivo)
        resumo = prospeccao.importar(banco, meu_config, meu_perfil, a.privado)
        if resumo is None:
            sys.exit(f"Não achei {a.privado / 'prospectadas.json'}. É o arquivo que o Muse grava depois de prospectar.")
        if resumo.get("erro"):
            sys.exit(resumo["erro"])
        print(f"{resumo['lidas']} prospectadas: {resumo['novas']} novas para você, "
              f"{resumo['descartadas']} descartadas pelas regras, {resumo['recusadas']} recusadas.")
        return

    if a.acao in ("curriculos", "avaliar", "candidatar"):
        banco = entrar()
        meu_config, meu_perfil, original = cadastro.aplicar(*banco.cadastro(), config, perfil, do_arquivo)
        if not original:
            sys.exit("Falta o currículo: copie o modelo curriculo.json para a pasta privada.")
        if a.acao == "avaliar":
            avaliar_curriculo(original, banco.vagas(), meu_config, a)
            return
        if a.acao == "candidatar":
            vaga = escolher_vaga(banco, a)
            try:
                if vaga:
                    candidatar(banco, original, meu_perfil, meu_config, vaga, a.privado)
            except candidatura.Parou as motivo:
                sys.exit(str(motivo))
            return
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
    # Em paralelo: uma busca leva minutos, e quem pediu a nota no app está esperando.
    def importar_prospectadas(banco):
        meu_config, meu_perfil, _ = cadastro.aplicar(*banco.cadastro(), config, perfil, do_arquivo)
        resumo = prospeccao.importar(banco, meu_config, meu_perfil, a.privado)
        if resumo and not resumo.get("erro"):
            print(f"Prospecção do Muse: {resumo['novas']} vagas novas, {resumo['descartadas']} descartadas.")

    atender = lambda banco: (atender_app(banco, config, lambda: ia.ler_chave(a.privado)), registrar_muse(banco, config, perfil, do_arquivo, a.privado), atender_fila(banco, a.privado), importar_prospectadas(banco))
    soltou = []

    def candidatar_pelo_app(banco):
        if not soltou:
            banco.soltar_candidaturas()
            soltou.append(True)
        atender_candidatura(banco, config, perfil, do_arquivo, a.privado)

    proxima_leitura = [0]

    def ler_retornos(banco):
        """A cada 15 minutos. Falha no e-mail não derruba a espera: tenta na próxima."""
        if time.monotonic() < proxima_leitura[0]:
            return
        proxima_leitura[0] = time.monotonic() + 900
        try:
            retornos.procurar(banco, config.get("email"), a.privado)
        except Exception as erro:
            print(f"  Retornos por e-mail: não deu para ler ({erro})")

    # A candidatura tem a sua própria espera, porque a janela fica aberta até a pessoa enviar.
    for atendente in (atender, candidatar_pelo_app, ler_retornos):
        threading.Thread(target=esperar_atendendo, args=(float("inf"), entrar, atendente), daemon=True).start()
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
