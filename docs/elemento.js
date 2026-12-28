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
};
export function icone(nome) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg"), traco = document.createElementNS(ns, "path");
  for (const [k, v] of Object.entries({ class: "icone", viewBox: "0 0 24 24", "aria-hidden": "true" })) svg.setAttribute(k, v);
  traco.setAttribute("d", TRACOS[nome]);
  svg.append(traco);
  return svg;
}
