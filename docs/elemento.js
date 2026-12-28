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
  pausar: "M9 5v14M15 5v14",
  retomar: "M8 5l11 7-11 7z",
  sair: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9",
  cadeado: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3",
  lixeira: "M4 7h16M9 7V4h6v3M6.500 7l1 13h9l1-13M10.500 11v5M13.500 11v5",
  filtro: "M4 7h16M7 12h10M10 17h4",
  pergunta: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.500 9.700a2.500 2.500 0 1 1 3.700 2.200c-.800.450-1.200.950-1.200 1.900M12 16.800v.1",
  relogio:"M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3.500 2",
};
export function icone(nome) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg"), traco = document.createElementNS(ns, "path");
  for (const [k, v] of Object.entries({ class: "icone", viewBox: "0 0 24 24", "aria-hidden": "true" })) svg.setAttribute(k, v);
  traco.setAttribute("d", TRACOS[nome]);
  svg.append(traco);
  return svg;
}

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
export const comBolinha = (figura, mostrar) => h("span", { class: mostrar ? "sinal ligado" : "sinal" }, figura);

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
