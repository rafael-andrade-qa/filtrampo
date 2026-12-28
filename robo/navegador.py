"""Abre o formulário da vaga e preenche o que candidatura.py decidiu. Nunca envia: quem envia é a pessoa.

É o único módulo que usa o Playwright (pip install playwright), com o Edge ou o Chrome já instalado.
"""
import html
import json
import re
import time
import webbrowser
from urllib.parse import urlsplit

from . import candidatura
from .texto import normalizar

# Marca cada pergunta com um número e devolve a lista. Um campo por pergunta: as opções de um grupo vão juntas.
_LER = r"""() => {
  const limpo = (e) => (e?.innerText || e?.textContent || '').replace(/\s+/g, ' ').trim();
  const CAIXA = '.application-question, .ashby-application-form-field-entry, .ashby-application-form-input-radio-group, .file-upload, .select__container, .field-wrapper, fieldset, [role=group], [role=radiogroup]';
  const TITULO = '.application-label, .ashby-application-form-question-title, .upload-label, legend';
  document.querySelectorAll('[data-filtrampo]').forEach((e) => e.removeAttribute('data-filtrampo'));
  const saida = [], vistos = new Map();
  const visivel = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
  for (const e of document.querySelectorAll('input, textarea, select')) {
    const tipoHtml = e.tagName === 'INPUT' ? e.type : e.tagName.toLowerCase();
    if (['hidden', 'submit', 'button', 'search', 'image', 'reset', 'password'].includes(tipoHtml) || e.disabled || e.readOnly) continue;
    if (/captcha/i.test(e.name + e.id) || e.closest('[aria-hidden=true]') || e.getAttribute('aria-hidden') === 'true') continue;
    const simNao = e.closest('.ashby-application-form-input-yesno');
    const grupo = tipoHtml === 'radio' || tipoHtml === 'checkbox';
    if (!simNao && !grupo && tipoHtml !== 'file' && !visivel(e)) continue;
    // Na InHire, a lista é desenhada pelo site: o campo de verdade fica escondido e só guarda a escolha.
    if (e.closest('.react-dropdown-select')) {
      const titulo = limpo(document.querySelector(`label[for="${CSS.escape(e.name)}"]`));
      if (!titulo) continue;  // o código do telefone, que já vem com +55
      e.setAttribute('data-filtrampo', String(saida.length));
      saida.push({ n: saida.length, opcoes: [], valor: e.value, obrigatorio: /[*✱]/.test(titulo), tipo: 'busca', desenhada: true,
        // junto da cidade, "País de origem" é onde a pessoa mora
        rotulo: e.name === 'country' && document.querySelector('[name^=district]') ? 'País' : titulo.replace(/[*✱]/g, '').trim() });
      continue;
    }
    let caixa = e.closest(CAIXA);
    if (simNao) caixa = simNao.closest('.ashby-application-form-field-entry') || simNao;
    else if (grupo) for (let c = caixa; c; c = c.parentElement?.closest(CAIXA)) if (c.querySelector(TITULO)) { caixa = c; break; }
    const porId = e.getAttribute('aria-labelledby') && document.getElementById(e.getAttribute('aria-labelledby').split(' ')[0]);
    // No Workable, o rótulo ligado ao arquivo é só o desenho do botão; o nome do campo está no aria-labelledby.
    const rotuloDoCampo = (tipoHtml === 'file' && limpo(porId) && porId) || e.labels?.[0] || porId;
    // Na Sólides, a pergunta é um rótulo solto no fieldset: aponta para um id que não existe.
    const solto = caixa?.tagName === 'FIELDSET' ? [...caixa.children].find((x) => x.tagName === 'LABEL' && !x.control) : null;
    const titulo = caixa?.querySelector(TITULO) || solto;
    const botoes = simNao ? [...simNao.querySelectorAll('button')] : null;
    const chave = grupo && !simNao ? (tipoHtml === 'radio' && e.name ? 'r' + e.name : caixa || e) : e;
    if (vistos.has(chave)) {
      const c = vistos.get(chave);
      e.setAttribute('data-filtrampo', c.n + '-' + c.opcoes.length);
      c.opcoes.push(limpo(e.labels?.[0]) || e.value);
      if (e.checked) c.valor = c.opcoes.at(-1);
      continue;
    }
    const n = saida.length;
    const rotulo = (grupo || tipoHtml === 'file' ? limpo(titulo) || limpo(rotuloDoCampo) : limpo(titulo && titulo.closest('label') === rotuloDoCampo ? titulo : rotuloDoCampo) || limpo(titulo))
      || e.getAttribute('aria-label') || e.placeholder || (tipoHtml === 'file' && /resume|curr[ií]cul|\bcv\b/i.test(e.name + ' ' + e.id) ? 'Currículo' : '');
    const marca = [titulo, rotuloDoCampo, caixa].some((x) => x && /(^|[\s_])_?required/i.test(x.className || ''));
    const campo = {
      n, rotulo: rotulo.replace(/[*✱]/g, '').trim(), opcoes: [], valor: '',
      obrigatorio: e.required || e.getAttribute('aria-required') === 'true' || caixa?.getAttribute('aria-required') === 'true' || /[*✱]/.test(rotulo) || marca,
      tipo: { file: 'arquivo', textarea: 'longo', number: 'numero', select: 'lista', radio: 'escolha', checkbox: 'varias' }[tipoHtml] || 'texto',
    };
    if (simNao) {
      campo.tipo = 'escolha';
      botoes.forEach((b, i) => { b.setAttribute('data-filtrampo', n + '-' + i); campo.opcoes.push(limpo(b)); if (b.getAttribute('aria-pressed') === 'true') campo.valor = limpo(b); });
    } else if (grupo) {
      e.setAttribute('data-filtrampo', n + '-0');
      campo.opcoes.push(limpo(e.labels?.[0]) || e.value);
      if (e.checked) campo.valor = campo.opcoes[0];
    } else {
      e.setAttribute('data-filtrampo', String(n));
      if (tipoHtml === 'select') { campo.opcoes = [...e.options].filter((o) => o.value).map((o) => limpo(o)); campo.valor = e.value ? limpo(e.selectedOptions[0]) : ''; }
      else if (e.getAttribute('role') === 'combobox' || /^location$/.test(e.name)) { campo.tipo = 'busca'; campo.valor = e.value || limpo(e.closest('.select__control')?.querySelector('.select__single-value')); }
      else if (tipoHtml === 'file') campo.valor = e.files.length ? e.files[0].name : '';
      else campo.valor = /^\+\d{1,3}$/.test(e.value.trim()) ? '' : e.value;  // só o código do país: ainda falta o telefone
    }
    vistos.set(chave, campo);
    saida.push(campo);
  }
  // Uma caixinha sozinha é um aceite ("li e concordo"): nunca é marcada pelo bot.
  for (const c of saida) if (c.tipo === 'varias' && c.opcoes.length === 1) c.tipo = 'aceite';
  return saida;
}"""

_TRAVA = """(ligada) => {
  window.__filtrampoTrava = ligada;
  if (window.__filtrampoPronta) return;
  window.__filtrampoPronta = true;
  const barrar = (e) => {
    if (!window.__filtrampoTrava) return;
    const botao = e.type === 'click' && e.target.closest?.('button, input');
    if (e.type === 'click' && !(botao && (botao.type === 'submit' || /submit/i.test(botao.className)))) return;
    e.preventDefault(); e.stopImmediatePropagation();
  };
  window.addEventListener('submit', barrar, true);
  window.addEventListener('click', barrar, true);
}"""

_OPCOES = "[role=option]:visible, .dropdown-results > div:visible"
_ENVIADA = re.compile(r"/(confirmation|thanks)\b")
_PEDE_FORMULARIO = "() => !!document.querySelector('input[type=file]') && document.querySelectorAll('input, textarea, select').length > 3"

# Em site que não conhecemos: pede e-mail e mais dados, ou o currículo. Com senha à vista é entrada ou cadastro: não se mexe.
_CANDIDATURA_GERAL = """() => {
  const vistos = [...document.querySelectorAll('input, textarea, select')].filter((e) => !['hidden', 'submit', 'button', 'search'].includes(e.type) && (e.type === 'file' || e.getClientRects().length));
  if (vistos.some((e) => e.type === 'password')) return false;
  const nome = (e) => [e.type, e.name, e.id, e.placeholder, e.getAttribute('aria-label'), e.labels?.[0]?.innerText].join(' ');
  return vistos.some((e) => e.type !== 'file' && /e-?mail/i.test(nome(e))) && (vistos.some((e) => e.type === 'file') || vistos.length > 3);
}"""
_TEM_SENHA = "() => [...document.querySelectorAll('input[type=password]')].some((e) => e.getClientRects().length)"

# A janela do bot enquanto a pessoa está no anúncio, no navegador dela. {vaga} e {anuncios} são trocados em pedir_endereco.
_PEDIR = """<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Filtrampo</title>
<style>body{margin:0;background:#1f3fc4;color:#fff;font:18px/26px system-ui,sans-serif;display:grid;place-items:center;min-height:100vh}
main{max-width:560px;padding:24px}h1{margin:0 0 4px;font-size:28px;line-height:34px}p{margin:0 0 16px;color:#d3dbff}ol{margin:0 0 20px;padding-left:24px}
form{display:flex;gap:8px}input{flex:1;min-width:0;font:inherit;padding:10px 12px;border:0;border-radius:10px}
button{font:inherit;font-weight:700;padding:10px 20px;border:0;border-radius:10px;background:#d4f53c;color:#141833;cursor:pointer}#erro{min-height:26px;margin-top:10px;font-weight:600}</style>
<main><h1>Cole o endereço do formulário</h1><p>{vaga}</p>
<ol><li>No anúncio, que abriu no seu navegador de sempre, clique em <b>Apply now</b> ou <b>Candidatar-se</b>. Se o site pedir, entre na sua conta ou crie uma.</li><li>Quando chegar à página da empresa, com campos como nome e e-mail, copie o endereço dela.</li><li>Cole aqui. Eu preencho nesta janela.</li></ol>
<form><input aria-label="Endereço do formulário" placeholder="https://" autofocus autocomplete="off"><button>Continuar</button></form><div id="erro" role="status"></div></main>
<script>document.querySelector('form').onsubmit = (e) => {
  e.preventDefault();
  const erro = document.getElementById('erro');
  let u;
  try { u = new URL(document.querySelector('input').value.trim()); } catch {}
  if (u?.protocol !== 'https:') { erro.textContent = 'Cole o endereço completo, começando com https://'; return; }
  if ({anuncios}.some((d) => u.hostname === d || u.hostname.endsWith('.' + d))) { erro.textContent = 'Esse ainda é o anúncio. Clique nele em Apply now ou Candidatar-se e copie o endereço da página seguinte. Se a candidatura é lá mesmo, envie por lá e marque Já enviei no app.'; return; }
  location.href = u.href;
};</script></html>"""


class SemNavegador(Exception):
    pass


def ler_campos(quadro):
    return quadro.evaluate(_LER)


def _escolher_na_busca(quadro, alvo, campo, valor, dado, espera):
    """Digita e escolhe na lista que o site abre. Sem uma opção certa, deixa como estava."""
    if campo.get("desenhada"):  # abre a lista e digita na busca que vem dentro dela
        alvo.locator("xpath=ancestor::*[contains(@class, 'react-dropdown-select')][1]").click(timeout=3000)
        alvo = quadro.locator(".react-dropdown-select-dropdown input:visible").first
    if dado == "pais":
        tentativas = [normalizar(v) for v in candidatura._PAISES.get(normalizar(valor), (valor,))]
    elif dado == "ingles":
        tentativas = [""]  # a lista é curta e pode estar em outra língua: abre inteira
    else:
        tentativas = [re.split(r"[,/]|\s-\s", valor)[0].strip() if dado == "cidade" else valor]
    for texto in tentativas:
        alvo.click()
        alvo.fill("")
        alvo.press_sequentially(texto, delay=15)
        fim = time.monotonic() + espera
        while time.monotonic() < fim:
            nomes = [n.strip() for n in quadro.locator(_OPCOES).all_inner_texts()]
            certa = candidatura.opcao_do_campo(dado, valor, nomes)
            if certa:
                quadro.locator(_OPCOES).nth(nomes.index(certa)).click()
                return True
            quadro.wait_for_timeout(200)
        alvo.fill("")
        alvo.press("Escape")
    return False


def _escrever(quadro, campo, valor, dado, espera):
    """True só se o valor ficou mesmo no campo."""
    n = campo["n"]
    if campo["tipo"] in ("escolha", "varias"):
        opcao = quadro.locator(f'[data-filtrampo="{n}-{campo["opcoes"].index(valor)}"]')
        if opcao.evaluate("e => e.tagName") == "BUTTON":
            opcao.click()
            return opcao.get_attribute("aria-pressed") == "true"
        opcao.check(force=True)
        return opcao.is_checked()
    alvo = quadro.locator(f'[data-filtrampo="{n}"]')
    if campo["tipo"] == "lista":
        alvo.select_option(label=valor)
        return True
    if campo["tipo"] == "busca":
        return _escolher_na_busca(quadro, alvo, campo, valor, dado, espera)
    if dado == "telefone":
        return _escrever_telefone(alvo, valor)
    if (dado or "").startswith("pretensao"):
        return _escrever_dinheiro(alvo, valor)
    alvo.fill(valor)
    alvo.blur()
    return alvo.input_value() == valor


def _escrever_dinheiro(alvo, valor):
    """Há máscara que lê os dois últimos números como centavos: "R$ 9.000" viraria R$ 90,00."""
    reais = lambda texto: re.sub(r"\D", "", re.sub(r"[.,]\d{2}$", "", texto.strip()))
    for tentativa in (valor, f"{valor},00"):
        alvo.fill(tentativa)
        alvo.blur()
        if reais(alvo.input_value()) == reais(valor):
            return True
    alvo.fill("")  # valor errado é pior que campo vazio
    return False


def _escrever_telefone(alvo, valor):
    """O site põe parênteses, espaços e às vezes o +55. Alguns só aceitam DDD e número, e leriam o 55 como DDD."""
    so_numeros = lambda texto: re.sub(r"\D", "", texto)
    inteiro = so_numeros(valor)
    nacional = inteiro[2:] if inteiro.startswith("55") and len(inteiro) >= 12 else inteiro
    for tentativa in dict.fromkeys((valor, nacional)):
        alvo.fill(tentativa)
        alvo.blur()
        if so_numeros(alvo.input_value()) in (inteiro, nacional, "55" + nacional):
            return True
    alvo.fill("")  # número errado é pior que campo vazio
    return False


def preencher(quadro, dados, prontas, pdf, espera=6, leitura=4, so_vazios=False):
    """(preenchidos, faltam). O currículo vai primeiro, porque alguns sites leem o PDF e mexem nos outros campos.

    so_vazios: não troca o que já está escrito, porque é da conta da pessoa. Sem pdf, nenhum arquivo é anexado."""
    quadro.evaluate(_TRAVA, True)
    try:
        feitos = []
        for campo, valor, dado in candidatura.decidir(ler_campos(quadro), dados, prontas):
            if dado == "curriculo" and pdf:
                quadro.locator(f'[data-filtrampo="{campo["n"]}"]').set_input_files(str(pdf))
                feitos.append((campo, pdf.name))
                quadro.wait_for_timeout(leitura * 1000)
        faltam, anexados = [], {c["rotulo"] for c, _ in feitos}
        for campo, valor, dado in candidatura.decidir(ler_campos(quadro), dados, prontas):
            if campo["tipo"] == "arquivo" and (dado == "curriculo" or campo["rotulo"] in anexados):
                continue
            if so_vazios and campo["valor"]:
                continue
            certo = False
            if valor:
                try:
                    certo = _escrever(quadro, campo, valor, dado, espera)
                except Exception:  # campo coberto ou refeito pelo site: fica para a pessoa
                    certo = False
            if certo:
                feitos.append((campo, valor))
            elif campo["rotulo"] or campo["obrigatorio"]:
                faltam.append(campo)
        return feitos, faltam
    finally:
        quadro.evaluate(_TRAVA, False)


def ler_opcoes(quadro, campos):
    """Abre cada lista de busca e anota as opções, para a pessoa escolher a mesma palavra no app."""
    for campo in campos:
        if campo["tipo"] != "busca":
            continue
        try:
            alvo = quadro.locator(f'[data-filtrampo="{campo["n"]}"]')
            alvo.click(timeout=2000)
            quadro.wait_for_timeout(400)
            campo["opcoes"] = [n.strip() for n in quadro.locator(_OPCOES).all_inner_texts() if n.strip()]
            alvo.press("Escape")
        except Exception:  # sem as opções, a pessoa responde escrevendo
            continue


def _quadro_geral(pagina):
    """O quadro com um formulário de candidatura em um site que não conhecemos, ou None."""
    for quadro in pagina.frames:
        try:
            if candidatura.outro_site(quadro.url) and quadro.evaluate(_CANDIDATURA_GERAL):
                return quadro
        except Exception:  # a página está trocando
            continue
    return None


def achar_formulario(contexto, geral=False):
    """O quadro com um formulário de Greenhouse, Lever ou Ashby, ou uma página da Sólides ou da Gupy, em qualquer aba aberta, ou None.

    geral: na falta deles, vale o formulário de qualquer outro site."""
    for pagina in reversed(contexto.pages):
        if candidatura.site_com_conta(pagina.url):
            return pagina.main_frame
        for quadro in pagina.frames:
            try:
                if candidatura.site_do_formulario(quadro.url) and quadro.evaluate(_PEDE_FORMULARIO):
                    return quadro
            except Exception:  # a página está trocando
                continue
    return next(filter(None, map(_quadro_geral, reversed(contexto.pages))), None) if geral else None


def esperar_formulario(contexto, segundos, geral=False):
    fim = time.monotonic() + segundos
    while contexto.pages and time.monotonic() < fim:
        quadro = achar_formulario(contexto, geral)
        if quadro:
            return quadro
        try:
            contexto.pages[-1].wait_for_timeout(700)
        except Exception:  # a pessoa fechou a aba
            continue
    return None


def esperar_envio(quadro):
    """Fica à espera da pessoa. (True se o site confirmou o envio ou False se ela fechou a janela, os campos como ela deixou)."""
    pagina, campos = quadro.page, []
    while True:
        try:
            if _ENVIADA.search(quadro.url) or quadro.locator(".ashby-application-form-success-container").count():
                return True, campos
            campos = ler_campos(quadro) or campos
        except Exception:  # a página está trocando, ou a janela fechou
            pass
        try:
            pagina.wait_for_timeout(700)
        except Exception:
            return False, campos


def acompanhar(contexto, link, dados, prontas, pdf, conferir, contar, espera=6):
    """Segue a pessoa pelas páginas da Sólides, da Gupy ou de um site que não conhecemos e completa o que está vazio.
    Nunca clica em nada além das opções. Em site desconhecido, começa no formulário de candidatura e segue no mesmo endereço.

    conferir(endereco) recebe cada empresa nova e pode parar tudo. contar(tipo, preenchidos, faltam) recebe cada página.
    (True se o site confirmou o envio ou False se ela fechou a janela, os campos como ela deixou)."""
    confirmadas, vistos, antes, conferidos, escritos, anexado = [], set(), {}, set(), {}, False

    def resposta(r):
        try:
            if candidatura.confirma_envio(r.request.method, r.url, r.status, r.request.post_data, link):
                confirmadas.append(r.url)
        except Exception:  # corpo que não é texto
            pass

    contexto.on("response", resposta)
    seguidos = set()  # os sites desconhecidos em que o formulário já apareceu
    while contexto.pages:
        for pagina in contexto.pages:
            try:
                quadro, endereco, geral = pagina.main_frame, pagina.url, None
                if not candidatura.site_com_conta(endereco):
                    achado = _quadro_geral(pagina)
                    if achado:
                        quadro, endereco, geral = achado, achado.url, "geral"
                        seguidos.add(urlsplit(endereco).hostname)
                    elif candidatura.outro_site(endereco) and urlsplit(endereco).hostname in seguidos and not quadro.evaluate(_TEM_SENHA):
                        geral = "seguinte"
                    else:
                        continue
                campos = ler_campos(quadro)
                if candidatura.mesma_vaga_na_solides(endereco, link) and pagina.get_by_text("Candidatura já realizada!").count():
                    confirmadas.append(endereco)
            except Exception:  # a página está trocando
                continue
            empresa = urlsplit(endereco).hostname if geral else candidatura.empresa_do_link(endereco)
            if empresa not in conferidos:
                conferir(endereco)
                conferidos.add(empresa)
            tipo = geral or candidatura.pagina_da_conta(endereco, campos)
            if not tipo:
                continue
            escritos.update({c["rotulo"]: c for c in campos if c["valor"]})
            caminho = endereco.split("?")[0].split("#")[0]
            # O rótulo do arquivo muda para o nome do PDF depois de anexado: não é campo novo.
            novos = {(caminho, "" if c["tipo"] == "arquivo" else c["rotulo"], c["tipo"]) for c in campos} - vistos
            if not novos:
                continue
            if novos != antes.get(caminho):  # espera a página terminar de montar
                antes[caminho] = novos
                continue
            anexar = pdf if (geral or tipo == "pre") and not anexado else None
            try:
                feitos, faltam = preencher(quadro, candidatura.dados_na_conta(tipo, dados), prontas, anexar, espera, 1, so_vazios=True)
            except Exception:
                continue
            anexado = anexado or any(c["tipo"] == "arquivo" for c, _ in feitos)
            vistos |= novos
            contar(tipo, feitos, [c for c in faltam if c["tipo"] != "arquivo"])
        if confirmadas:
            return True, list(escritos.values())
        try:
            contexto.pages[-1].wait_for_timeout(700)
        except Exception:  # a pessoa fechou a aba ou a janela
            continue
    return False, list(escritos.values())


class Janela:
    """Um navegador visível, com perfil próprio na pasta privada, separado do seu."""

    def __init__(self, perfil, visivel=True):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise SemNavegador("Falta o Playwright. Rode: python -m pip install playwright") from None
        self._motor = sync_playwright().start()
        for canal in ("msedge", "chrome"):
            try:
                self.contexto = self._motor.chromium.launch_persistent_context(
                    str(perfil), channel=canal, headless=not visivel, chromium_sandbox=True, **({"no_viewport": True} if visivel else {}))
                return
            except Exception as erro:
                ultimo = erro
        self._motor.stop()
        # O motivo mais comum é outra candidatura aberta, que usa o mesmo perfil.
        raise SemNavegador("Não consegui abrir o navegador. Se há outra candidatura aberta no computador, feche-a.") from ultimo

    def abrir(self, endereco):
        pagina = self.contexto.pages[0] if self.contexto.pages else self.contexto.new_page()
        pagina.goto(endereco, wait_until="domcontentloaded", timeout=30000)
        return pagina

    def pedir_endereco(self, vaga):
        """Mostra onde colar o endereço do formulário e abre o anúncio no navegador de sempre da pessoa."""
        pagina = self.contexto.pages[0] if self.contexto.pages else self.contexto.new_page()
        nome = html.escape(" · ".join(x for x in (vaga.get("titulo"), vaga.get("empresa")) if x))
        pagina.set_content(_PEDIR.replace("{anuncios}", json.dumps(list(candidatura.ANUNCIO_FORA))).replace("{vaga}", nome))
        webbrowser.open(vaga["link"])

    def esperar_fechar(self):
        while self.contexto.pages:
            try:
                self.contexto.pages[-1].wait_for_timeout(700)
            except Exception:  # a pessoa fechou
                continue

    def fechar(self):
        try:
            self.contexto.close()
        except Exception:  # a pessoa já fechou
            pass
        self._motor.stop()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()
