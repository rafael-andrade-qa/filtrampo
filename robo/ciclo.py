"""Uma rodada: buscar, avaliar, evitar repetidas e gravar."""
import time
from collections import Counter
from datetime import datetime, timezone

from . import cadastro, empresas, fontes, regras

# Se a mesma vaga vier de mais de um lugar, vale o canal mais direto (número menor).
_ORDEM = {"GitHub": 1, "Himalayas": 2, "Jobicy": 2, "LinkedIn": 3}


ENCERRADA = "Vaga encerrada"  # o app esconde as que têm este motivo
CONFERIR_POR_RODADA = 100


def _endereco(link):
    """O link sem rastreio. Com gh_jid, o número depois do "?" é o que diferencia uma vaga da outra."""
    return link if "gh_jid=" in link else link.split("?")[0]


def procurar_encerradas(conhecidas, brutas, avisar=print, obter=fontes.baixar, pausa=1.5, portais=()):
    """Links que o próprio site diz que fecharam. Só pergunta pelas que sumiram da busca e que ninguém decidiu ainda."""
    abertas = {_endereco(v["link"]) for v in brutas}
    duvida = [v for v in conhecidas if v["canal"] in ("Himalayas", "Jobicy", "GitHub", "Sólides", "Site da empresa") and v["status"] in ("nova", "descartada")
              and v.get("motivo") != ENCERRADA and _endereco(v["link"]) not in abertas]
    por_link = {v["link"]: v for v in sorted(duvida, key=lambda v: v["status"] == "nova")}  # a mesma vaga pode estar com várias pessoas
    links = sorted(por_link, key=lambda l: por_link[l]["status"] != "nova")[:CONFERIR_POR_RODADA]
    return (fontes.encerradas(links, avisar, obter, pausa) | fontes.encerradas_na_solides(links, avisar, obter, pausa)
            | fontes.encerradas_nas_empresas([por_link[l] for l in links], portais, avisar, obter, pausa))


def encerrar(vaga):
    """Tira o conteúdo do anúncio e deixa só o necessário para reconhecer a vaga se ela voltar."""
    return dict(vaga, status="descartada", motivo=ENCERRADA, nota=None, descricao=None, requisitos=[], avisos=[])


def _ordem(vaga):
    return _ORDEM.get(vaga["canal"], 0)


def coletar(config, conhecidas=(), avisar=print, obter=fontes.baixar, pausa=1.5, onde=None):
    """Busca em todas as fontes. Só abre a página de vagas da Gupy que ainda não conhece."""
    brutas = fontes.buscar_portais(config["portais"], avisar, obter, pausa)
    onde = onde or cadastro.onde_buscar([config])
    brutas.extend(fontes.buscar_himalayas(avisar, obter, pausa, onde["buscas"], onde["fora"]))
    brutas.extend(fontes.buscar_jobicy(avisar, obter, pausa, onde["jobicy"], onde["fora"]))
    brutas.extend(fontes.buscar_github(avisar, obter, pausa, onde["github"]))
    links = {v["link"].split("?")[0] for v in conhecidas}
    fechadas = {v["link"].split("?")[0] for v in conhecidas if v.get("motivo") == ENCERRADA}  # se reabriu, precisa do anúncio inteiro
    interessa = lambda titulo: any(p.search(regras.titulo_limpo(titulo)) for p in onde["titulos"])
    brutas.extend(fontes.buscar_inhire(avisar, obter, pausa, empresas.INHIRE, interessa, links - fechadas))
    brutas.extend(fontes.buscar_solides(avisar, obter, pausa, onde["buscas"], onde["solides"], interessa, links - fechadas))
    try:
        alertas = fontes.buscar_emails(config.get("email"), avisar)
    except Exception as erro:
        avisar(f"  E-mail: não deu para ler ({erro})")
        alertas = []
    for vaga in alertas:
        if vaga["link"].split("?")[0] in links:
            continue
        if vaga["canal"] == "Gupy":
            try:
                vaga = fontes.completar_pela_pagina(vaga, obter)
            except Exception as erro:
                avisar(f"  Gupy: não deu para abrir {vaga['titulo']} ({erro})")
            time.sleep(pausa)
        brutas.append(vaga)
    return brutas


def separar(brutas, conhecidas, config, perfil, respostas, agora=None):
    """Devolve (novas, trocas). Trocas: vaga já gravada que apareceu em canal mais direto ou que reabriu."""
    por_chave = {v["chave"]: v for v in conhecidas}
    ativas = [v for v in conhecidas if v["status"] != "descartada"]
    novas, trocas = {}, []
    for bruta in sorted(brutas, key=_ordem):
        k = regras.chave(bruta)
        if k in novas:
            continue
        antiga = por_chave.get(k)
        if antiga:
            voltou = antiga["status"] == "descartada" and antiga.get("motivo") == ENCERRADA
            if voltou or (antiga["status"] == "nova" and _ordem(bruta) < _ordem(antiga)):
                outras = [v for v in ativas if v["chave"] != k]
                trocas.append((antiga["id"], regras.avaliar(bruta, config, perfil, respostas, outras, agora)))
            continue
        avaliada = regras.avaliar(bruta, config, perfil, respostas, ativas, agora)
        novas[k] = avaliada
        if avaliada["status"] != "descartada":
            ativas.append(avaliada)
    return list(novas.values()), trocas


def reavaliar(conhecidas, trocadas, config, perfil, respostas, agora=None):
    """Refaz a nota do que ainda espera decisão, para aproveitar respostas e regras novas.

    As descartadas também entram: quem muda o cadastro recupera o que passou a servir.
    """
    mudancas = []
    for v in conhecidas:
        if v["status"] not in ("nova", "descartada") or v["id"] in trocadas:
            continue
        if (v.get("motivo") or "").startswith(("Parece a mesma vaga", ENCERRADA)):  # repetida ou encerrada continua assim
            continue
        # o bônus de vaga recente vale pelo dia em que ela entrou; senão a nota cairia sozinha
        entrada = datetime.fromisoformat(v["criada_em"]) if v.get("criada_em") else agora
        nova = regras.avaliar(v, config, perfil, respostas, (), entrada)
        if any(nova[c] != v.get(c) for c in ("nota", "status", "motivo", "requisitos", "avisos", "modalidade", "internacional")):
            mudancas.append((v["id"], nova))
    return mudancas


def rodar(banco, config, perfil, avisar=print, obter=fontes.baixar, pausa=1.5):
    if banco.pausado():
        avisar("Robô pausado pelo app. Nada foi feito.")
        return None
    conhecidas, respostas = banco.vagas(), banco.respostas()
    brutas = coletar(config, conhecidas, avisar, obter, pausa)
    encerradas = procurar_encerradas(conhecidas, brutas, avisar, obter, pausa, config["portais"])
    return avaliar_e_gravar(banco, brutas, conhecidas, respostas, config, perfil, avisar, encerradas)


def rodar_todos(servidor, portais, avisar=print, obter=fontes.baixar, pausa=1.5):
    """Busca uma vez e avalia para cada pessoa. Devolve (atendidas, falhas).

    O registro do servidor não cita pessoas: nem nome, nem código, nem o texto do erro, que pode trazer dados.
    """
    pessoas = servidor.pessoas()
    if not pessoas:
        avisar("Ninguém para atender.")
        return 0, 0
    preparadas, falhas = [], 0
    for p in pessoas:
        try:
            config, perfil, _ = cadastro.aplicar(p["cadastro"], p["grupos"], {}, {})
            preparadas.append((p, config, perfil))
        except Exception as erro:
            falhas += 1
            avisar(f"  Um cadastro não pôde ser lido ({type(erro).__name__})")
    if not preparadas:
        return 0, falhas
    brutas = coletar({"portais": portais}, (), avisar, obter, pausa, cadastro.onde_buscar(c for _, c, _ in preparadas))
    atendidas, prontas = 0, []

    def tentar(acao):  # o problema de uma pessoa não para as outras
        try:
            acao()
            return True
        except Exception as erro:
            avisar(f"  Uma pessoa ficou sem atendimento nesta rodada ({type(erro).__name__})")
            return False

    def ler(p, config, perfil):
        banco = servidor.para(p)
        prontas.append((banco, banco.vagas(), p["respostas"], config, perfil))

    for preparada in preparadas:
        falhas += not tentar(lambda: ler(*preparada))
    # a mesma vaga pode estar com várias pessoas: pergunta uma vez só
    encerradas = procurar_encerradas([v for _, vagas, *_ in prontas for v in vagas], brutas, avisar, obter, pausa, portais)
    for banco, vagas, respostas, config, perfil in prontas:
        ok = tentar(lambda: avaliar_e_gravar(banco, brutas, vagas, respostas, config, perfil, lambda *_: None, encerradas))
        atendidas += ok
        falhas += not ok
    avisar(f"{len(brutas)} lidas, {atendidas} pessoas atendidas, {falhas} falhas")
    return atendidas, falhas


def avaliar_e_gravar(banco, brutas, conhecidas, respostas, config, perfil, avisar=print, encerradas=()):
    novas, trocas = separar(brutas, conhecidas, config, perfil, respostas)
    trocadas = {i for i, _ in trocas}
    fechadas = [(v["id"], encerrar(v)) for v in conhecidas
                if v["link"] in encerradas and v["status"] in ("nova", "descartada") and v["id"] not in trocadas]
    trocas += fechadas
    trocadas |= {i for i, _ in fechadas}
    mudancas = reavaliar(conhecidas, trocadas, config, perfil, respostas)
    gravar = [v for v in novas if not v["motivo"].startswith(regras.NAO_GRAVAR)]
    banco.inserir(gravar)
    for id_, vaga in trocas + mudancas:
        banco.atualizar(id_, vaga)
    alteradas = {i: v for i, v in trocas + mudancas}
    atuais = [alteradas.get(v["id"], v) for v in conhecidas] + gravar
    banco.perguntar(regras.perguntas_pendentes(atuais, perfil, respostas))
    resumo = {"lidas": len(brutas), "novas": sum(v["status"] == "nova" for v in gravar),
              "descartadas": sum(v["status"] == "descartada" for v in gravar)}
    banco.registrar_rodada(resumo, datetime.now(timezone.utc).isoformat())
    avisar(f"{resumo['lidas']} lidas, {resumo['novas']} novas para você, {resumo['descartadas']} descartadas" + (f", {len(fechadas)} encerradas" if fechadas else ""))
    return resumo


def mostrar(vagas, avisar=print):
    boas = sorted((v for v in vagas if v["status"] == "nova"), key=lambda v: -v["nota"])
    for v in boas:
        avisar(f"\n{v['nota']}  {v['titulo']} · {v['empresa'] or 'empresa não informada'} · {v['canal']}")
        avisar(f"     {v['motivo']}\n     {v['link']}")
        for a in v["avisos"]:
            avisar(f"     {'ATENÇÃO: ' if a['grave'] else 'aviso: '}{a['texto']}")
    avisar(f"\n{len(boas)} vagas aprovadas pelas regras. Descartes:")
    for motivo, n in Counter(v["motivo"].split(" (")[0] for v in vagas if v["status"] == "descartada").most_common():
        avisar(f"  {n:4d}  {motivo}")
