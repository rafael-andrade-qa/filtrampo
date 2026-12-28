"""Adapta o currículo a uma vaga e gera o PDF.

Regra central: só reordena e omite trechos do original. Nenhum texto novo é escrito,
e `conferir` barra o arquivo se algo não estiver no original.
"""
import html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .regras import padrao_da_habilidade
from .texto import normalizar

MAXIMO_DE_COMPETENCIAS, MAXIMO_DE_ITENS = 10, 6


class TextoForaDoOriginal(Exception):
    pass


def _relevancia(vaga, perfil):
    """Função que conta quantas habilidades pedidas pela vaga um trecho do currículo cita."""
    pedido = normalizar(f"{vaga['titulo']}\n{vaga.get('descricao') or ''}")
    padroes = [p for p in map(padrao_da_habilidade, perfil["habilidades"]) if p.search(pedido)]
    return lambda trecho: sum(bool(p.search(normalizar(trecho))) for p in padroes)


def adaptar(original, vaga, perfil):
    """O que a vaga pede vem primeiro. Empates mantêm a ordem do original; cargos seguem a cronologia."""
    pontos = _relevancia(vaga, perfil)

    def ordenar(trechos):
        return sorted(trechos, key=lambda t: -pontos(t))

    # Ferramenta que a pessoa desmarcou no cadastro sai do PDF.
    fora = [padrao_da_habilidade(h) for h in perfil["habilidades"] if h.get("desligada")]
    grupos = [dict(g, itens=ordenar(i for i in g["itens"] if not any(p.search(normalizar(i)) for p in fora)))
              for g in original["ferramentas"]]
    grupos = [g for g in grupos if g["itens"]]
    novo = dict(
        original,
        competencias=ordenar(original["competencias"])[:MAXIMO_DE_COMPETENCIAS],
        ferramentas=sorted(grupos, key=lambda g: -sum(map(pontos, g["itens"]))),
        experiencias=[dict(e, itens=ordenar(e["itens"])[:MAXIMO_DE_ITENS]) for e in original["experiencias"]])
    conferir(novo, original)
    return novo


def _fatos(curriculo):
    """Cada trecho com o lugar dele, para que um item não migre de uma empresa para outra."""
    for campo in ("nome", "titulo"):
        yield campo, curriculo[campo]
    for campo in ("contato", "resumo", "competencias", "formacao"):
        yield from ((campo, t) for t in curriculo[campo])
    for g in curriculo["ferramentas"]:
        yield from ((("ferramentas", g["grupo"]), t) for t in g["itens"])
    for e in curriculo["experiencias"]:
        lugar = (e["empresa"], e["cargo"], e["periodo"])
        yield "experiencias", lugar
        yield from ((lugar, t) for t in e["texto"] + e["itens"])


def conferir(adaptado, original):
    sobra = set(_fatos(adaptado)) - set(_fatos(original))
    if sobra:
        raise TextoForaDoOriginal(f"Trecho fora do original: {sorted(map(str, sobra))[0]}")
    cargos = [[(e["empresa"], e["cargo"], e["periodo"]) for e in c["experiencias"]] for c in (adaptado, original)]
    if cargos[0] != cargos[1]:
        raise TextoForaDoOriginal("A lista de cargos mudou")


_ESTILO = """
@page { size: A4; margin: 16mm 17mm }
body { font: 10pt/1.42 Calibri, Arial, sans-serif; color: #1c1c1c; margin: 0 }
h1 { font-size: 21pt; margin: 0; line-height: 1.15 }
h2 { font-size: 11.5pt; margin: 13pt 0 4pt; padding-bottom: 2pt; border-bottom: 1px solid #999; break-after: avoid }
h3 { font-size: 10.5pt; margin: 8pt 0 0; break-after: avoid }
p { margin: 3pt 0 } ul { margin: 3pt 0; padding-left: 14pt; columns: 2 } li { margin: 1pt 0; break-inside: avoid }
.suave { color: #555; break-after: avoid }
"""


def em_html(c):
    e = html.escape

    def lista(itens):
        return "<ul>" + "".join(f"<li>{e(i)}</li>" for i in itens) + "</ul>" if itens else ""

    def paragrafos(itens):
        return "".join(f"<p>{e(i)}</p>" for i in itens)

    ferramentas = "".join(f"<p><b>{e(g['grupo'])}:</b> {e(', '.join(g['itens']))}</p>" for g in c["ferramentas"])
    cargos = "".join(
        f"<h3>{e(x['cargo'])} · {e(x['empresa'])}</h3><div class=suave>{e(x['periodo'])}</div>"
        f"{paragrafos(x['texto'])}{lista(x['itens'])}" for x in c["experiencias"])
    return (f"<!doctype html><html lang=pt-BR><meta charset=utf-8><title>{e(c['nome'])}</title><style>{_ESTILO}</style>"
            f"<h1>{e(c['nome'])}</h1><div>{e(c['titulo'])}</div><div class=suave>{e(' · '.join(c['contato']))}</div>"
            f"<h2>Resumo</h2>{paragrafos(c['resumo'])}<h2>Competências</h2>{lista(c['competencias'])}"
            f"<h2>Experiência</h2>{cargos}<h2>Ferramentas e tecnologias</h2>{ferramentas}"
            f"<h2>Formação</h2>{paragrafos(c['formacao'])}</html>")


def _navegador():
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        for resto in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
            caminho = Path(os.environ.get(base, "")) / resto
            if os.environ.get(base) and caminho.exists():
                return str(caminho)
    for nome in ("google-chrome", "chromium", "chrome", "msedge"):
        if shutil.which(nome):
            return shutil.which(nome)
    raise RuntimeError("não achei o Edge nem o Chrome para gerar o PDF")


def imprimir_pdf(texto_html, destino):
    """Usa o navegador sem abrir janela e com perfil temporário, separado do seu."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        pagina, pdf = Path(pasta) / "curriculo.html", Path(pasta) / "curriculo.pdf"
        pagina.write_text(texto_html, encoding="utf-8")
        subprocess.run([_navegador(), "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
                        f"--user-data-dir={Path(pasta) / 'perfil'}", f"--print-to-pdf={pdf}", pagina.as_uri()],
                       check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not pdf.exists():
            raise RuntimeError("o navegador não gerou o PDF")
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pdf, destino)


def _nome_de_arquivo(texto):
    return normalizar(texto).replace("+", "").replace("#", "").replace(" ", "-")


def caminho_do_pdf(pasta, original, vaga):
    """Uma pasta por vaga; o arquivo leva só o seu nome, que é o que a empresa vê."""
    rotulo = _nome_de_arquivo(f"{vaga.get('empresa') or 'empresa'} {vaga['titulo']}")[:70].strip("-")
    return Path(pasta) / f"{rotulo}-{vaga['chave'][:6]}" / f"curriculo-{_nome_de_arquivo(original['nome'])}.pdf"


def gerar_aprovadas(vagas, original, perfil, pasta, avisar=print, imprimir=imprimir_pdf):
    """Gera o PDF de cada vaga aprovada que ainda não tem um."""
    feitos = []
    for vaga in vagas:
        if vaga["status"] != "aprovada":
            continue
        destino = caminho_do_pdf(pasta, original, vaga)
        if destino.exists():
            continue
        try:
            imprimir(em_html(adaptar(original, vaga, perfil)), destino)
        except (TextoForaDoOriginal, RuntimeError, OSError, subprocess.SubprocessError) as erro:
            avisar(f"  Currículo de {vaga['titulo']}: não deu para gerar ({erro})")
            continue
        feitos.append(destino)
    if feitos:
        avisar(f"  {len(feitos)} currículo(s) em {pasta}")
    return feitos
