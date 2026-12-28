// Todo texto entra como nó de texto, nunca como HTML: títulos e descrições vêm da internet.
export function h(tag, props = {}, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...filhos.flat(Infinity).filter((f) => f != null && f !== false));
  return el;
}

// Traço único de 24 x 24, na cor do texto em volta.
const TRACOS = {
  hoje: "M8 3v4M16 3v4M4 9h16M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM9 14.5l2 2 4-4",
  pipeline: "M5 4h3v16H5zM10.5 4h3v10h-3zM16 4h3v13h-3z",
  pessoa: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20.5a7.5 7.5 0 0 1 15 0",
  curriculo: "M14 3H6.5A1.5 1.5 0 0 0 5 4.500v15A1.5 1.5 0 0 0 6.500 21h11a1.500 1.500 0 0 0 1.500-1.500V8zM14 3v5h5M9 13h6M9 17h6",
  busca: "M10.500 17.500a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM15.500 15.500 21 21",
  condicoes: "M4 7h9M17 7h3M4 17h3M11 17h9M15 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM9 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
  bloqueio: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM5.700 5.700l12.600 12.600",
  grupos: "M9 11.500a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM2.500 20a6.500 6.500 0 0 1 13 0M16 4.800a3.500 3.500 0 0 1 0 6.400M18 14.500a6.500 6.500 0 0 1 3.500 5.500",
  voltar: "M15 5l-7 7 7 7",
  editar: "M4 20l1-4L16.500 4.500a2.100 2.100 0 0 1 3 3L8 19z",
  tirar: "M6 6l12 12M18 6L6 18",
  mais: "M12 5v14M5 12h14",
  feito: "M5 12.500l4.500 4.500L19 7.500",
  parcial: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM8 12h8",
  alerta: "M12 4 2.500 20h19zM12 10v4.500M12 17.300v.1",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5.500M12 7.700v.1",
  abrir: "M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5",
  enviar: "M21 3 10.500 13.500M21 3l-6.500 18-4-7.500L3 9.500z",
  pausar: "M9 5v14M15 5v14",
  retomar: "M8 5l11 7-11 7z",
  sair: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9",
  cadeado: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3",
  lixeira: "M4 7h16M9 7V4h6v3M6.500 7l1 13h9l1-13M10.500 11v5M13.500 11v5",
  filtro: "M4 7h16M7 12h10M10 17h4",
  pergunta: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.500 9.700a2.500 2.500 0 1 1 3.700 2.200c-.800.450-1.200.950-1.200 1.900M12 16.800v.1",
  brilho: "M11 4l1.900 5.100L18 11l-5.100 1.900L11 18l-1.900-5.100L4 11l5.100-1.900zM18.500 15.500l.900 2.100 2.100.900-2.100.900-.900 2.100-.900-2.100-2.100-.900 2.100-.900z",
  microfone: "M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21",
  conversa: "M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-7l-5 4v-4H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM8 9h8M8 12h5",
  grafico: "M4 20h16M7 16v-5M12 16V5M17 16V9",
  relogio:"M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3.500 2",
};
function svg(tag, props, ...filhos) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
  el.append(...filhos.flat());
  return el;
}
export const icone = (nome) => svg("svg", { class: "icone", viewBox: "0 0 24 24", "aria-hidden": "true" }, svg("path", { d: TRACOS[nome] }));

// A marca: um F de filtro, e a gota é a vaga que passou. Mesmo desenho de icone.svg.
export const simbolo = () => svg("svg", { class: "simbolo", viewBox: "130 112 252 300", "aria-hidden": "true" },
  svg("path", { d: "M338 156H174v100h122", fill: "none", stroke: "#fff", "stroke-width": 62, "stroke-linecap": "round", "stroke-linejoin": "round" }),
  svg("circle", { cx: 174, cy: 358, r: 40, fill: "#d4f53c" }));

// Anúncios caem por duas peneiras e só um passa, marcado.
function figura() {
  const anuncio = (x, y, giro) => svg("g", { transform: `rotate(${giro} ${x + 37} ${y + 20})` },
    svg("rect", { x, y, width: 74, height: 40, rx: 9, fill: "#5670e0" }),
    svg("path", { d: `M${x + 12} ${y + 15}h38M${x + 12} ${y + 26}h24`, stroke: "#c3ceff", "stroke-width": 5, "stroke-linecap": "round" }));
  const peneira = (x, y, largura) => svg("path", { d: `M${x} ${y}h${largura}`, stroke: "#fff", "stroke-width": 16, "stroke-linecap": "round" });
  return svg("svg", { class: "figura", viewBox: "0 0 360 236", "aria-hidden": "true" },
    anuncio(8, 14, -8), anuncio(98, 8, 5), anuncio(188, 15, -4), anuncio(278, 9, 9), peneira(20, 78, 320),
    anuncio(98, 98, -5), anuncio(188, 97, 6), peneira(92, 160, 176),
    svg("rect", { x: 118, y: 182, width: 124, height: 50, rx: 12, fill: "#d4f53c" }),
    svg("circle", { cx: 143, cy: 207, r: 13, fill: "#1f3fc4" }),
    svg("path", { d: "M137 207.500l4.500 4.500 8-9", fill: "none", stroke: "#fff", "stroke-width": 3.5, "stroke-linecap": "round", "stroke-linejoin": "round" }),
    svg("path", { d: "M168 200h56M168 214h34", stroke: "#14226b", "stroke-width": 6, "stroke-linecap": "round" }));
}
// Moldura das telas de fora do app: entrar, aceite, avisos de conta e erro ao carregar.
export const porta = (...filhos) => h("div", { class: "porta" },
  h("div", { class: "palco" }, h("div", { class: "nome" }, simbolo(), "Filtrampo"), h("p", { class: "lema" }, "Só passa o que serve para você."), figura()),
  h("div", { class: "entrar" }, filhos));

// Botão só com ícone; o rótulo serve ao leitor de tela e à dica do mouse. Com href, vira link.
export function redondo(nome, rotulo, props = {}) {
  return h(props.href ? "a" : "button", { type: props.href ? null : "button", class: "redondo", "aria-label": rotulo, title: rotulo, ...props }, icone(nome));
}

// As três telas principais. Elas não têm seta de voltar; só o que se abre dentro delas tem.
// aoTocar(aba, endereço) devolve true quando a própria página cuida da troca. Com algo a preencher, o Perfil ganha a bolinha.
export function menu(atual, aoTocar, falta) {
  return h("nav", { "aria-label": "Principal" }, [["hoje", "Vagas", "./"], ["pipeline", "Candidaturas", "./#pipeline"], ["pessoa", "Perfil", "cadastro.html"]].map(([aba, nome, href]) =>
    h("a", { href, "aria-current": aba === atual ? "page" : null, "aria-label": aba === "pessoa" && falta ? "Perfil, há algo a preencher" : null, onclick: (e) => { if (aoTocar(aba, href)) e.preventDefault(); } },
      comBolinha(icone(aba), aba === "pessoa" && falta), nome)));
}
// Pop-up que sobe do rodapé, para opções que não precisam ocupar a tela. `corpo` é chamado de novo a cada mudança.
let folha = null;
export function abrirFolha(titulo, corpo) {
  const origem = document.activeElement?.dataset.foco; // a tela pode ter sido redesenhada: acha o botão pelo nome
  const dentro = h("div", { class: "folha-corpo" });
  const montar = () => dentro.replaceChildren(...[corpo()].flat(Infinity).filter(Boolean));
  const fechar = () => {
    if (folha?.caixa !== caixa) return;
    folha = null;
    caixa.close();
    caixa.remove();
    if (origem) document.querySelector(`[data-foco="${origem}"]`)?.focus({ preventScroll: true });
  };
  const caixa = h("dialog", { class: "folha", "aria-label": titulo, onclick: (e) => { if (e.target === caixa) fechar(); }, onclose: fechar },
    // o foco começa no título: no primeiro botão, o X abriria com um anel em volta
    h("div", { class: "folha-topo" }, h("h2", { tabindex: "-1", autofocus: true }, titulo), redondo("tirar", "Fechar", { onclick: fechar })), dentro);
  folha = { montar, caixa, fechar };
  montar();
  document.body.append(caixa);
  caixa.showModal();
}
export const redesenharFolha = () => folha?.montar();
export const fecharFolha = () => folha?.fechar();

export const comBolinha = (figura, mostrar) => h("span", { class: mostrar ? "sinal ligado" : "sinal" }, figura);

// O teclado do celular cobre a página sem encolhê-la. Aqui o campo em uso fica sempre acima dele:
// a página ganha embaixo o espaço do teclado e rola só o que faltar.
const DIGITA = "input:not([type=checkbox],[type=radio],[type=file]),textarea";
const tela = globalThis.visualViewport;
function acimaDoTeclado() {
  const campo = document.activeElement?.matches(DIGITA) ? document.activeElement : null;
  const teclado = campo && tela.scale === 1 ? Math.max(0, Math.round(innerHeight - tela.height)) : 0;
  const caixa = campo?.closest("dialog");
  document.documentElement.style.setProperty("--teclado", caixa && teclado > 100 ? `${Math.max(0, Math.round(teclado - tela.offsetTop))}px` : "0px");
  if (caixa) { campo.scrollIntoView({ block: "nearest" }); return; } // o pop-up inteiro sobe
  document.body.style.paddingBottom = teclado > 100 ? `${teclado}px` : "";
  if (teclado <= 100) return;
  const { top, bottom } = campo.getBoundingClientRect(), fim = tela.offsetTop + tela.height - 16;
  // 72: altura do cabeçalho fixo, que também cobriria o campo
  if (bottom > fim) scrollBy(0, Math.min(bottom - fim, top - tela.offsetTop - 72));
}
if (tela) {
  let espera;
  tela.addEventListener("resize", acimaDoTeclado);
  tela.addEventListener("scroll", () => { if (document.activeElement?.closest("dialog")) acimaDoTeclado(); });
  document.addEventListener("focusin", (e) => {
    if (!e.target.matches(DIGITA)) return;
    clearTimeout(espera);
    document.body.classList.add("digitando");
    requestAnimationFrame(acimaDoTeclado);
  });
  // A demora evita que a tela se mexa entre o toque em um botão e o clique dele.
  document.addEventListener("focusout", () => {
    clearTimeout(espera);
    espera = setTimeout(() => {
      if (document.activeElement?.matches(DIGITA)) return;
      document.body.classList.remove("digitando");
      acimaDoTeclado();
    }, 300);
  });
}

// Linha que abre um pop-up de resposta ou de melhoria; a que já foi feita fica apagada, com o sinal de feito.
export const linha = (titulo, apoio, feito, abrir, props = {}) => h("button", { type: "button", class: `linha lado abre${feito ? " feita" : ""}`, onclick: abrir, ...props },
  h("span", { class: "item" }, h("span", {}, h("span", { class: "duas" }, titulo), h("span", { class: "suave apoio" }, apoio))), icone(feito ? "feito" : "editar"));

// Salva sozinho um pouco depois da última mudança. `guardar` devolve se deu certo; `gravar` salva já, se houver o quê.
export function salvarSozinho(guardar) {
  const salvo = h("span", { class: "suave", role: "status" });
  let relogio, pendente = false;
  const gravar = async () => { clearTimeout(relogio); if (!pendente) return; pendente = false; salvo.textContent = await guardar() ? "Salvo" : "Não salvo"; };
  return { salvo, gravar, mudou: () => { pendente = true; salvo.textContent = "Salvando..."; clearTimeout(relogio); relogio = setTimeout(gravar, 700); } };
}

let relogio;
export function avisar(texto, acao, nome = "Desfazer") {
  const caixa = document.getElementById("aviso");
  clearTimeout(relogio);
  const fechar = () => caixa.replaceChildren();
  caixa.replaceChildren(h("div", {}, h("span", {}, texto),
    acao && h("button", { type: "button", onclick: () => { fechar(); acao(); } }, nome)));
  relogio = setTimeout(fechar, acao ? 8000 : 4500);
}

// Com todas as linhas na tela, calcula quantas por página fazem qualquer página caber sem rolar.
// `folga` é a altura dos botões de página, que ainda não estão desenhados.
export function quantosCabem(linhas, minimo, folga = 0) {
  const { scrollHeight, clientHeight } = document.documentElement;
  if (scrollHeight <= clientHeight) return Infinity;
  const alturas = [...linhas].map((l) => l.getBoundingClientRect().height);
  const espaco = clientHeight - folga - (scrollHeight - alturas.reduce((a, b) => a + b, 0));
  for (let n = alturas.length - 1; n > minimo; n--) {
    let maior = 0;
    for (let i = 0; i < alturas.length; i += n) maior = Math.max(maior, alturas.slice(i, i + n).reduce((a, b) => a + b, 0));
    if (maior <= espaco) return n;
  }
  return minimo;
}

// Devolve a página pedida (ou a última que existe) e os botões, que só aparecem com mais de uma página.
// aoVirar recebe o número novo e a chave data-foco do botão que deve receber o foco.
export function paginar(lista, itens, pagina, porPagina, aoVirar) {
  const total = Math.max(1, Math.ceil(itens.length / porPagina));
  const atual = Math.min(Math.max(pagina, 0), total - 1);
  const botao = (rotulo, passo, fim) => redondo("voltar", rotulo, { disabled: fim, "data-foco": `${lista}${passo}`, onclick: () => {
    const nova = atual + passo;
    aoVirar(nova, `${lista}${nova === 0 ? 1 : nova === total - 1 ? -1 : passo}`);
  } });
  return {
    fatia: itens.slice(atual * porPagina, (atual + 1) * porPagina),
    botoes: total > 1 ? h("div", { class: "paginas" }, botao("Página anterior", -1, atual === 0),
      h("span", { class: "suave", role: "status", "aria-label": `Página ${atual + 1} de ${total}` }, `${atual + 1}/${total}`), botao("Próxima página", 1, atual === total - 1)) : null,
  };
}
