"""Abre o formulário da vaga e preenche o que candidatura.py decidiu. Nunca envia: quem envia é a pessoa.

É o único módulo que usa o Playwright (pip install playwright), com o Edge ou o Chrome já instalado.
"""
import re
import time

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
    let caixa = e.closest(CAIXA);
    if (simNao) caixa = simNao.closest('.ashby-application-form-field-entry') || simNao;
    else if (grupo) for (let c = caixa; c; c = c.parentElement?.closest(CAIXA)) if (c.querySelector(TITULO)) { caixa = c; break; }
    const rotuloDoCampo = e.labels?.[0] || (e.getAttribute('aria-labelledby') && document.getElementById(e.getAttribute('aria-labelledby').split(' ')[0]));
    const titulo = caixa?.querySelector(TITULO);
    const botoes = simNao ? [...simNao.querySelectorAll('button')] : null;
    const chave = grupo && !simNao ? (tipoHtml === 'radio' ? 'r' + e.name : caixa) : e;
    if (vistos.has(chave)) {
      const c = vistos.get(chave);
      e.setAttribute('data-filtrampo', c.n + '-' + c.opcoes.length);
      c.opcoes.push(limpo(e.labels?.[0]) || e.value);
      if (e.checked) c.valor = c.opcoes.at(-1);
      continue;
    }
    const n = saida.length;
    const rotulo = (grupo || tipoHtml === 'file' ? limpo(titulo) || limpo(rotuloDoCampo) : limpo(titulo && titulo.closest('label') === rotuloDoCampo ? titulo : rotuloDoCampo) || limpo(titulo))
      || e.getAttribute('aria-label') || '';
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
      else campo.valor = e.value;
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


class SemNavegador(Exception):
    pass


def ler_campos(quadro):
    return quadro.evaluate(_LER)


def _escolher_na_busca(quadro, alvo, campo, valor, dado, espera):
    """Digita e escolhe na lista que o site abre. Sem uma opção certa, deixa como estava."""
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
    alvo.fill(valor)
    alvo.blur()
    ficou = alvo.input_value()
    if dado == "telefone":  # o site põe parênteses, espaços e às vezes o +55
        ficou, valor = re.sub(r"\D", "", ficou), re.sub(r"\D", "", valor)
        return bool(ficou) and (ficou.endswith(valor) or valor.endswith(ficou))
    return ficou == valor


def preencher(quadro, dados, prontas, pdf, espera=6, leitura=4):
    """(preenchidos, faltam). O currículo vai primeiro, porque alguns sites leem o PDF e mexem nos outros campos."""
    quadro.evaluate(_TRAVA, True)
    try:
        feitos = []
        for campo, valor, dado in candidatura.decidir(ler_campos(quadro), dados, prontas):
            if dado == "curriculo":
                quadro.locator(f'[data-filtrampo="{campo["n"]}"]').set_input_files(str(pdf))
                feitos.append((campo, pdf.name))
                quadro.wait_for_timeout(leitura * 1000)
        faltam, anexados = [], {c["rotulo"] for c, _ in feitos}
        for campo, valor, dado in candidatura.decidir(ler_campos(quadro), dados, prontas):
            if campo["tipo"] == "arquivo" and (dado == "curriculo" or campo["rotulo"] in anexados):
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


def achar_formulario(contexto):
    """O quadro com um formulário de Greenhouse, Lever ou Ashby, em qualquer aba aberta, ou None."""
    for pagina in reversed(contexto.pages):
        for quadro in pagina.frames:
            try:
                if candidatura.site_do_formulario(quadro.url) and quadro.evaluate(_PEDE_FORMULARIO):
                    return quadro
            except Exception:  # a página está trocando
                continue
    return None


def esperar_formulario(contexto, segundos):
    fim = time.monotonic() + segundos
    while contexto.pages and time.monotonic() < fim:
        quadro = achar_formulario(contexto)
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
                    str(perfil), channel=canal, headless=not visivel, **({"no_viewport": True} if visivel else {}))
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
