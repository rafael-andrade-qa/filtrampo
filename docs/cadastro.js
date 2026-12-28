// Demonstração do cadastro. Tudo fica na memória desta aba: nada é salvo nem enviado.
import { h } from "./elemento.js";

const app = document.getElementById("app");

// Um cargo por entrada; os termos vêm marcados e a pessoa ajusta.
const CARGOS = {
  "QA / Testes de software": {
    direto: ["QA", "Tester", "Testador", "Analista de testes", "SDET", "Engenheiro de testes", "Automação de testes", "Qualidade de software"],
    contexto: ["Analista de qualidade", "Engenheiro de qualidade"],
    exclui: ["Qualidade de alimentos", "QA de atendimento"],
  },
};
const CURRICULO = {
  nome: "Fulano de Tal", cargo: "Analista de QA Pleno",
  empresas: ["Empresa Atual", "Empresa Anterior"],
  habilidades: ["Testes de API", "Testes E2E", "Testes manuais", "CI/CD", "Cypress", "Postman", "SQL"],
};
const GRUPOS = ["Pessoas negras (pretas e pardas)", "Pessoas indígenas", "Pessoas com deficiência (PCD)", "Mulheres", "Pessoas LGBTQIA+", "Pessoas 50+"];
const cargo = Object.keys(CARGOS)[0];

const r = {
  email: "fulano@example.com", senha: "senha-de-exemplo", termos: false,
  curriculo: null, habilidades: new Set(),
  niveis: new Set(["Pleno"]), termosDeBusca: new Set([...CARGOS[cargo].direto, ...CARGOS[cargo].contexto]), termosProprios: [],
  modelos: new Set(["Remoto"]), cidade: "", contratos: new Set(["PJ", "CLT"]), pisos: { PJ: "", CLT: "" }, ingles: "Não quero vagas que exijam",
  bloqueadas: [], grupos: new Set(), consentimento: false,
};
let passo = 0;
let erro;

const separar = (itens) => new Intl.ListFormat("pt-BR").format(itens);
const reais = (n) => Number(n).toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });

function campo(rotulo, props, aoMudar) {
  return h("label", { class: "rotulo" }, rotulo, h("input", { class: "campo", oninput: (e) => aoMudar(e.target.value), ...props }));
}
function varias(titulo, itens, escolhidas, { ajuda, redesenha } = {}) {
  return h("fieldset", {}, titulo && h("legend", {}, titulo), ajuda && h("p", { class: "suave" }, ajuda),
    h("div", { class: "opcoes" }, itens.map((i) => h("label", { class: "opcao" },
      h("input", { type: "checkbox", checked: escolhidas.has(i), onchange: (e) => {
        escolhidas[e.target.checked ? "add" : "delete"](i);
        if (!r.grupos.size) r.consentimento = false;
        if (redesenha) desenhar(i);
      } }), i))));
}
function uma(titulo, itens, atual, aoMudar) {
  return h("fieldset", {}, h("legend", {}, titulo), h("div", { class: "opcoes" }, itens.map((i) => h("label", { class: "opcao" },
    h("input", { type: "radio", name: titulo, checked: i === atual, onchange: () => aoMudar(i) }), i))));
}
function aceite(texto, marcado, aoMudar) {
  return h("label", { class: "aceite" }, h("span", { class: "marca" },
    h("input", { type: "checkbox", checked: marcado, onchange: (e) => aoMudar(e.target.checked) })), h("span", {}, texto));
}
function acrescentar(rotulo, botao, aoIncluir) {
  const entrada = h("input", { class: "campo", maxlength: "60", onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); incluir(); } } });
  function incluir() {
    const texto = entrada.value.trim();
    if (!texto) { entrada.focus(); return; }
    aoIncluir(texto);
    desenhar(rotulo);
  }
  entrada.dataset.foco = rotulo;
  return h("label", { class: "rotulo" }, rotulo, h("span", { class: "par" }, entrada, h("button", { type: "button", class: "btn", onclick: incluir }, botao)));
}
const igual = (a, b) => a.localeCompare(b, "pt-BR", { sensitivity: "base" }) === 0;

const PASSOS = [
  { titulo: "Crie sua conta", ajuda: "O e-mail também será usado para entrar.",
    corpo: () => [
      campo("E-mail", { type: "email", autocomplete: "off", value: r.email }, (v) => { r.email = v; }),
      campo("Senha", { type: "password", autocomplete: "off", value: r.senha }, (v) => { r.senha = v; }),
      aceite("Li e aceito os termos de uso e a política de privacidade.", r.termos, (v) => { r.termos = v; }),
    ],
    conferir: () => !/^\S+@\S+\.\S+$/.test(r.email.trim()) ? "Digite um e-mail válido." : r.senha.length < 8 ? "A senha precisa de pelo menos 8 caracteres."
      : !r.termos && "Aceite os termos para continuar." },

  { titulo: "Envie seu currículo", ajuda: "Ele define a nota de cada vaga e serve de base para o currículo adaptado. Nada é inventado.",
    corpo: () => r.curriculo ? [
      h("div", { class: "papel" },
        h("div", { class: "linha" }, h("div", { class: "forte" }, r.curriculo.nome), h("div", { class: "suave" }, r.curriculo.cargo)),
        h("div", { class: "linha" }, h("div", { class: "suave" }, "Empresas"), separar(r.curriculo.empresas))),
      varias("O que encontramos", r.curriculo.habilidades, r.habilidades, { ajuda: "Desmarque o que não estiver certo." }),
      h("button", { type: "button", class: "btn neutro", onclick: () => { r.curriculo = null; r.bloqueadas = r.bloqueadas.filter((b) => !b.sugerida); desenhar(); } }, "Trocar currículo"),
    ] : [
      h("div", { class: "papel corpo" }, h("div", { class: "forte" }, "Currículo em PDF"),
        h("div", { class: "suave" }, "Nesta demonstração, o botão carrega um currículo fictício. Nenhum arquivo seu é lido."),
        h("button", { type: "button", class: "btn cheio", onclick: () => {
          r.curriculo = CURRICULO; r.habilidades = new Set(CURRICULO.habilidades);
          r.bloqueadas.unshift(...CURRICULO.empresas.filter((n) => !r.bloqueadas.some((b) => igual(b.nome, n))).map((nome) => ({ nome, sugerida: true })));
          desenhar();
        } }, "Usar currículo de exemplo")),
    ],
    conferir: () => !r.curriculo && "Envie o currículo para continuar." },

  { titulo: "Que vaga você procura?", ajuda: "Por enquanto, só a área de QA está disponível.",
    corpo: () => [
      h("div", { class: "papel corpo" }, h("div", { class: "suave" }, "Cargo"), h("div", { class: "forte" }, cargo)),
      varias("Nível", ["Estágio", "Júnior", "Pleno", "Sênior"], r.niveis),
      varias("Nomes que essa vaga pode ter", [...CARGOS[cargo].direto, ...r.termosProprios], r.termosDeBusca, { ajuda: "Cada empresa usa um nome. Desmarque os que não servem." }),
      acrescentar("Outro nome", "Incluir", (t) => {
        const achado = [...CARGOS[cargo].direto, ...CARGOS[cargo].contexto, ...r.termosProprios].find((x) => igual(x, t));
        if (!achado) r.termosProprios.push(t);
        r.termosDeBusca.add(achado ?? t);
      }),
      varias("Só quando a vaga falar de software", CARGOS[cargo].contexto, r.termosDeBusca),
      h("p", { class: "suave" }, `Sempre ficam de fora: ${separar(CARGOS[cargo].exclui)}.`),
    ],
    conferir: () => !r.niveis.size ? "Escolha pelo menos um nível." : !r.termosDeBusca.size && "Deixe pelo menos um nome marcado." },

  { titulo: "Quais são suas condições?", ajuda: "Vagas fora disso são descartadas, sempre com o motivo.",
    corpo: () => [
      varias("Modelo de trabalho", ["Remoto", "Híbrido", "Presencial"], r.modelos, { redesenha: true }),
      precisaCidade() && campo("Sua cidade", { value: r.cidade, placeholder: "Cidade e estado", maxlength: "80" }, (v) => { r.cidade = v; }),
      varias("Contrato", ["PJ", "CLT"], r.contratos, { redesenha: true }),
      ["PJ", "CLT"].filter((c) => r.contratos.has(c)).map((c) => campo(`Mínimo por mês em ${c} (opcional)`,
        { type: "number", inputmode: "numeric", min: "0", step: "1", value: r.pisos[c], placeholder: "R$" }, (v) => { r.pisos[c] = v; })),
      h("p", { class: "suave" }, "Vaga sem salário informado continua aparecendo, com aviso."),
      uma("Inglês", ["Não quero vagas que exijam", "Leio e escrevo", "Converso"], r.ingles, (v) => { r.ingles = v; }),
    ],
    conferir: () => !r.modelos.size ? "Escolha pelo menos um modelo de trabalho." : precisaCidade() && !r.cidade.trim() ? "Informe sua cidade para vagas híbridas ou presenciais."
      : !r.contratos.size ? "Escolha pelo menos um contrato." : [...r.contratos].some((c) => Number(r.pisos[c]) < 0) && "O salário mínimo não pode ser negativo." },

  { titulo: "Alguma empresa que você não quer?", ajuda: "Vagas delas nunca aparecem. Sugerimos as do seu currículo.",
    corpo: () => [
      h("div", { class: "papel" }, r.bloqueadas.length ? r.bloqueadas.map((b) => h("div", { class: "linha lado" },
        h("div", {}, h("div", { class: "forte" }, b.nome), b.sugerida && h("div", { class: "suave" }, "Do seu currículo")),
        h("button", { type: "button", class: "btn neutro", "aria-label": `Tirar ${b.nome}`, onclick: () => { r.bloqueadas = r.bloqueadas.filter((x) => x !== b); desenhar("Nome da empresa"); } }, "Tirar")))
        : h("div", { class: "vazio" }, "Nenhuma empresa bloqueada.")),
      acrescentar("Nome da empresa", "Bloquear", (nome) => { if (!r.bloqueadas.some((b) => igual(b.nome, nome))) r.bloqueadas.push({ nome }); }),
    ],
    conferir: () => false },

  { titulo: "Quer ver vagas afirmativas?", ajuda: "Opcional. São vagas reservadas a um grupo. Marque as que fazem sentido para você.",
    corpo: () => [
      varias("Mostrar vagas para", GRUPOS, r.grupos, { redesenha: true }),
      h("p", { class: "suave" }, r.grupos.size ? "Vagas exclusivas para os outros grupos ficam escondidas." : "Sem marcar nada, você vê todas, com um aviso nas exclusivas."),
      r.grupos.size ? h("div", { class: "papel corpo" },
        h("div", { class: "forte" }, "Essa resposta pode revelar um dado sensível"),
        h("div", {}, "Ela serve só para filtrar vagas. Não vai para empresas nem para o currículo, e você pode apagá-la quando quiser."),
        aceite("Autorizo o uso dessa resposta para filtrar vagas.", r.consentimento, (v) => { r.consentimento = v; }),
        h("button", { type: "button", class: "btn neutro", onclick: () => { r.grupos.clear(); r.consentimento = false; desenhar(); } }, "Apagar minha resposta")) : null,
    ],
    conferir: () => r.grupos.size && !r.consentimento && "Autorize o uso ou apague a resposta para continuar." },
];
const precisaCidade = () => r.modelos.has("Híbrido") || r.modelos.has("Presencial");

function resumo() {
  const minimos = [...r.contratos].map((c) => Number(r.pisos[c]) > 0 ? `${c} a partir de ${reais(r.pisos[c])}` : c);
  const linhas = [
    ["Conta", r.email.trim(), 0],
    ["Currículo", `${r.curriculo.nome}, ${r.habilidades.size} habilidades`, 1],
    ["Vaga", `${cargo}, ${separar([...r.niveis])}, ${r.termosDeBusca.size} nomes de busca`, 2],
    ["Condições", `${separar([...r.modelos])}${precisaCidade() ? ` (${r.cidade.trim()})` : ""}; ${separar(minimos)}. Inglês: ${r.ingles.toLowerCase()}`, 3],
    ["Empresas bloqueadas", separar(r.bloqueadas.map((b) => b.nome)) || "Nenhuma", 4],
    ["Vagas afirmativas", separar([...r.grupos]) || "Mostrar todas, com aviso", 5],
  ];
  return [
    h("header", {}, h("h1", { tabindex: "-1" }, "Tudo certo?"), h("p", { class: "suave" }, "No produto, a busca começaria ao confirmar.")),
    h("main", {}, h("div", { class: "papel" }, linhas.map(([nome, valor, n]) => h("div", { class: "linha lado" },
      h("div", {}, h("div", { class: "suave" }, nome), h("div", {}, valor)),
      h("button", { type: "button", class: "btn neutro", "aria-label": `Mudar ${nome}`, onclick: () => ir(n) }, "Mudar"))))),
    h("div", { class: "acoes" }, h("button", { type: "button", class: "btn neutro grande", onclick: () => ir(PASSOS.length - 1) }, "Voltar"),
      h("button", { type: "button", class: "btn cheio grande", onclick: () => location.reload() }, "Recomeçar demonstração")),
  ];
}

function etapa() {
  const p = PASSOS[passo];
  erro = h("div", { class: "alerta", role: "alert" });
  const ultima = passo === PASSOS.length - 1;
  return [h("form", { novalidate: true, onsubmit: (e) => {
    e.preventDefault();
    const problema = p.conferir();
    if (problema) { erro.textContent = problema; erro.scrollIntoView({ block: "center" }); } else ir(passo + 1);
  } },
    h("header", {},
      h("div", { class: "suave" }, `Passo ${passo + 1} de ${PASSOS.length}`),
      h("progress", { max: String(PASSOS.length), value: String(passo + 1), "aria-label": "Andamento do cadastro" }),
      h("h1", { tabindex: "-1" }, p.titulo), h("p", { class: "suave" }, p.ajuda)),
    h("main", {}, p.corpo(), erro),
    h("div", { class: "acoes" },
      h("button", { type: "button", class: "btn neutro grande", disabled: passo === 0, onclick: () => ir(passo - 1) }, "Voltar"),
      h("button", { class: "btn cheio grande" }, ultima && !r.grupos.size ? "Pular" : "Continuar")))];
}

function ir(n) { passo = n; desenhar(); scrollTo(0, 0); app.querySelector("h1").focus({ preventScroll: true }); }

// `foco` devolve o cursor à opção ou ao campo que a pessoa acabou de usar.
function desenhar(foco) {
  app.replaceChildren(h("div", { class: "demo" }, "Demonstração: nada é salvo nem enviado. Não use sua senha real."), ...(passo < PASSOS.length ? etapa() : resumo()));
  if (!foco) return;
  const alvo = [...app.querySelectorAll("[data-foco]")].find((e) => e.dataset.foco === foco)
    ?? [...app.querySelectorAll(".opcao")].find((e) => e.textContent === foco)?.querySelector("input");
  alvo?.focus({ preventScroll: true });
}
desenhar();
