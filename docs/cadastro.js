// Cadastro. Quem já entrou no app edita o próprio, guardado no banco.
// Quem não entrou cria a conta, se o cadastro estiver aberto. Fechado, vê uma demonstração: nada é enviado.
import { dados, PrecisaEntrar } from "./dados.js";
import { abrirFolha, avisar, comBolinha, fecharFolha, h, icone, menu, paginar, porta, quantosCabem, redesenharFolha, redondo, simbolo } from "./elemento.js";
import { atualizarHabilidades, lerPdf, vazio } from "./curriculo.js";
import { carregarNota, escrever, perguntasDaNota, resumoDaNota, telaDaNota } from "./nota.js";
import { carregarRespostas, resumoDasRespostas, semRespostaPronta, telaDasRespostas } from "./respostas.js";
import base from "./areas.js";

const app = document.getElementById("app");
const real = dados.entrou;
let guiado = true; // passo a passo do primeiro cadastro; depois, cada mudança é salva sozinha

// Os nomes da área vêm marcados e a pessoa ajusta. Em "Outra área", ela escreve os próprios.
const OUTRA = "Outra área";
const direto = () => Object.keys(base.areas[r.cargo]?.diretos ?? {});
const contexto = () => Object.keys(base.areas[r.cargo]?.com_contexto ?? {});
function dicionario() {
  const area = base.areas[r.cargo] ?? { pacotes: ["escritorio"] };
  return Object.assign({}, ...(area.pacotes ?? []).map((p) => base.pacotes[p]), area.habilidades);
}

// Código no banco -> texto na tela.
const NIVEIS = { estagio: "Estágio", junior: "Júnior", pleno: "Pleno", senior: "Sênior" };
const MODELOS = { remoto: "Remoto", hibrido: "Híbrido", presencial: "Presencial" };
const CONTRATOS = { PJ: "PJ", CLT: "CLT" };
const INGLES = { nao: "Sem inglês", le: "Leio e escrevo", conversa: "Converso" };
const ONDE = { brasil: "Só no Brasil", fora: "Também fora" };
const GRUPOS = { negras: "Pessoas negras (pretas e pardas)", indigenas: "Pessoas indígenas", pcd: "Pessoas com deficiência (PCD)", mulheres: "Mulheres", lgbt: "Pessoas LGBTQIA+", "50mais": "Pessoas 50+" };

const EXEMPLO = {
  ...vazio(), nome: "Fulano de Tal", titulo: "Analista de QA Pleno", contato: ["Brasil", "fulano@example.com"], resumo: ["Analista de QA com foco em produtos digitais."],
  competencias: ["Testes E2E", "Scrum"], ferramentas: [{ grupo: "Automação", itens: ["Cypress", "Postman"] }], formacao: ["Faculdade Modelo · Sistemas de Informação"],
  experiencias: [{ empresa: "Empresa Atual", cargo: "Analista de QA Pleno", periodo: "2023 - atual", texto: [], itens: ["Testes de API", "Pipelines de CI/CD"] },
    { empresa: "Empresa Anterior", cargo: "Analista de QA Júnior", periodo: "2020 - 2022", texto: [], itens: ["Testes manuais", "Consultas em SQL"] }],
};

const r = {
  email: "fulano@example.com", senha: "senha-de-exemplo", termos: false,
  curriculo: null, habilidades: [], rascunho: false, // rascunho: PDF lido e ainda não confirmado
  niveis: new Set(["pleno"]), cargo: "", nomes: new Set(), proprios: [], onde: "brasil",
  modelos: new Set(["remoto"]), cidade: "", contratos: new Set(["PJ", "CLT"]), pisos: {}, ingles: "nao",
  bloqueio: [], grupos: new Set(), consentimento: false,
};
let passo = 0;
let pagina = 0;
let cabem = Infinity;
let erro;

const separar = (itens) => new Intl.ListFormat("pt-BR").format(itens);
const igual = (a, b) => a.localeCompare(b, "pt-BR", { sensitivity: "base" }) === 0;
const emOrdem = (mapa, escolhidos) => Object.keys(mapa).filter((k) => escolhidos.has(k));
const nomesDe = (mapa, escolhidos) => emOrdem(mapa, escolhidos).map((k) => mapa[k]);
const empresasDoCurriculo = () => [...new Set(r.curriculo?.experiencias.map((e) => e.empresa))];
const precisaCidade = () => r.modelos.has("hibrido") || r.modelos.has("presencial");
const ativas = () => r.habilidades.filter((x) => x.situacao !== "falta" && !x.desligada);

function campo(rotulo, props, aoMudar) {
  return h("label", { class: "rotulo" }, rotulo, h("input", { class: "campo", oninput: (e) => aoMudar(e.target.value), ...props }));
}
// opcoes: [[valor, texto]]
function escolha(titulo, tipo, opcoes, marcado, aoMudar) {
  return h("fieldset", {}, h("legend", {}, titulo), h("div", { class: "opcoes" }, opcoes.map(([valor, texto]) =>
    h("label", { class: "opcao" }, h("input", { type: tipo, name: titulo, checked: marcado(valor), onchange: (e) => aoMudar(valor, e.target.checked, texto) }), texto))));
}
function varias(titulo, opcoes, conjunto, redesenha) {
  return escolha(titulo, "checkbox", opcoes, (v) => conjunto.has(v), (v, liga, texto) => {
    conjunto[liga ? "add" : "delete"](v);
    if (!r.grupos.size) r.consentimento = false;
    if (redesenha) desenhar(texto);
  });
}
const iguais = (nomes) => nomes.map((n) => [n, n]);
function aceite(texto, marcado, aoMudar) {
  return h("label", { class: "aceite" }, h("span", { class: "marca" },
    h("input", { type: "checkbox", checked: marcado, onchange: (e) => aoMudar(e.target.checked) })), h("span", {}, texto));
}
function acrescentar(rotulo, aoIncluir) {
  const entrada = h("input", { class: "campo", maxlength: "60", placeholder: rotulo, "aria-label": rotulo, "data-foco": rotulo,
    onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); incluir(); } } });
  function incluir() {
    const texto = entrada.value.trim();
    // o robô compara só letras e números; um nome sem nenhum não acharia nada
    if (!/[a-z0-9]/i.test(texto.normalize("NFD"))) { entrada.focus(); return; }
    aoIncluir(texto);
    desenhar(rotulo);
  }
  return h("div", { class: "par" }, entrada, redondo("mais", `Incluir: ${rotulo}`, { class: "redondo cheio", onclick: incluir }));
}

function tabelaDePisos() {
  const niveis = emOrdem(NIVEIS, r.niveis), contratos = emOrdem(CONTRATOS, r.contratos);
  if (!niveis.length || !contratos.length) return null;
  return h("fieldset", {}, h("legend", {}, "Salário mínimo por mês (opcional)"),
    h("div", { class: `pisos${contratos.length > 1 ? " dois" : ""}` }, h("span"), contratos.map((c) => h("span", {}, c)),
      niveis.map((n) => [h("span", {}, NIVEIS[n]), contratos.map((c) => h("input", { class: "campo", type: "number", inputmode: "numeric", min: "0", step: "1",
        placeholder: "R$", "aria-label": `Mínimo ${NIVEIS[n]} em ${c}`, value: String(r.pisos[n]?.[c] || ""),
        oninput: (e) => { r.pisos[n] = { ...r.pisos[n], [c]: Number(e.target.value) || 0 }; } }))])));
}

function empresas() {
  const { fatia, botoes } = paginar("bloqueio", r.bloqueio, pagina, cabem, (n, foco) => { pagina = n; desenhar(foco); });
  return [
    h("div", { class: "papel" }, fatia.length ? fatia.map((b) => h("div", { "data-lista": "", class: "linha lado" },
      h("div", {}, b.nome), redondo("tirar", `Tirar ${b.nome}`, { onclick: () => {
        const antes = r.bloqueio;
        r.bloqueio = antes.filter((x) => x !== b); desenhar("Nome da empresa");
        avisar(`${b.nome} desbloqueada`, () => { r.bloqueio = antes; desenhar(); });
      } })))
      : h("div", { class: "vazio" }, "Nenhuma empresa bloqueada.")),
    botoes,
    acrescentar("Nome da empresa", (nome) => {
      if (!r.bloqueio.some((b) => igual(b.nome, nome))) r.bloqueio.push({ nome, contem: [nome] });
      pagina = Infinity;
    }),
  ];
}

// ---- Currículo: o PDF é lido aqui no aparelho e a pessoa confere cada parte.
let avaliado = null;   // o currículo que gerou as habilidades atuais
let anterior = null;   // para desfazer a troca do PDF
let recado = "";
let mexeu = false;
const abertas = new Set();
const jaOferecidas = new Set();

const porLinha = (t) => t.split("\n").map((l) => l.trim()).filter(Boolean);

function reavaliar() {
  mexeu = true;
  r.habilidades = atualizarHabilidades(r.habilidades, avaliado, r.curriculo, dicionario());
  avaliado = structuredClone(r.curriculo);
}
function usarCurriculo(novo, texto) {
  if (!r.rascunho) anterior = { curriculo: r.curriculo, habilidades: r.habilidades, avaliado };
  r.rascunho = !guiado;
  r.curriculo = novo;
  recado = texto;
  abertas.clear();
  reavaliar();
  desenhar();
}
function desfazerTroca() {
  Object.assign(r, { curriculo: anterior.curriculo, habilidades: anterior.habilidades, rascunho: false });
  avaliado = anterior.avaliado; anterior = null; mexeu = false; recado = ""; abertas.clear(); desenhar();
}
function confirmarCurriculo() {
  r.rascunho = false;
  const problema = conferirCurriculo();
  if (problema) { r.rascunho = true; avisar(problema); return; }
  anterior = null; recado = "";
  fecharPasso();
  desenhar(); scrollTo(0, 0);
}
async function escolherPdf(entrada) {
  const arquivo = entrada.files[0];
  if (!arquivo) return;
  erro.textContent = "";
  entrada.disabled = true;
  entrada.nextSibling.textContent = "Lendo...";
  try {
    const { curriculo, fora } = await lerPdf(arquivo);
    usarCurriculo(curriculo, ["Confira cada parte: a leitura pode errar.", !curriculo.experiencias.length && "Não achei suas experiências; inclua abaixo.", fora.length && `Ficou de fora: ${separar(fora)}.`].filter(Boolean).join(" "));
  } catch (e) {
    desenhar();
    erro.textContent = e.message;
  }
}
// O bloqueio das empresas do currículo entra uma vez; se a pessoa tirar, não volta.
function bloquearEmpresas() {
  for (const nome of empresasDoCurriculo()) {
    if (!nome || jaOferecidas.has(nome) || /aut[oô]nom|freelanc|confidencial/i.test(nome)) continue;
    jaOferecidas.add(nome);
    if (!r.bloqueio.some((b) => igual(b.nome, nome) || b.contem?.some((x) => igual(x, nome)))) r.bloqueio.push({ nome, contem: [nome] });
  }
}

function parte(chave, titulo, conta, ...corpo) {
  const numero = h("span", { class: "suave" }, conta());
  return h("details", { open: abertas.has(chave), ontoggle: (e) => { if (e.target === e.currentTarget) abertas[e.target.open ? "add" : "delete"](chave); }, onchange: () => { numero.textContent = conta(); } },
    h("summary", {}, h("span", { class: "uma" }, titulo), numero), h("div", { class: "corpo" }, corpo));
}
function texto(rotulo, linhas, guardar) {
  return h("label", { class: "rotulo" }, rotulo, h("textarea", { class: "campo", rows: String(Math.min(6, linhas.length + 1)), oninput: (e) => guardar(porLinha(e.target.value)), onchange: mudouTexto }, linhas.join("\n")));
}
let quadroDeHabilidades;
function mudouTexto() { reavaliar(); quadroDeHabilidades.replaceChildren(habilidades()); }
function habilidades() {
  return escolha("Desmarque as que não domina", "checkbox", iguais(r.habilidades.filter((x) => x.situacao !== "falta").map((x) => x.nome)),
    (n) => !r.habilidades.find((x) => x.nome === n).desligada, (n, liga) => {
      const hab = r.habilidades.find((x) => x.nome === n);
      if (liga) delete hab.desligada; else hab.desligada = true;
    });
}

function conferencia() {
  const c = r.curriculo;
  const linha = (rotulo, e, chave) => campo(rotulo, { value: e[chave], maxlength: "160", onchange: mudouTexto }, (v) => { e[chave] = v.trim(); });
  quadroDeHabilidades = h("div", {}, habilidades());
  return h("div", { class: "papel partes" },
    parte("dados", "Dados e resumo", () => c.nome || "Falta o nome", linha("Nome", c, "nome"), linha("Título", c, "titulo"),
      texto("Contato, um por linha", c.contato, (v) => { c.contato = v; }), texto("Resumo", c.resumo, (v) => { c.resumo = v; })),
    parte("experiencias", "Experiência", () => String(c.experiencias.length),
      h("div", { class: "partes dentro" }, c.experiencias.map((e, i) => parte(`exp${i}`, e.empresa || e.cargo || "Sem empresa", () => e.periodo,
        linha("Empresa", e, "empresa"), linha("Cargo", e, "cargo"), linha("Período", e, "periodo"),
        texto("Descrição", e.texto, (v) => { e.texto = v; }), texto("Tópicos, um por linha", e.itens, (v) => { e.itens = v; }),
        h("button", { type: "button", class: "btn neutro", onclick: () => {
          c.experiencias.splice(i, 1); abertas.clear(); abertas.add("experiencias"); reavaliar(); desenhar();
          avisar("Experiência tirada", () => { if (r.curriculo !== c) return; c.experiencias.splice(i, 0, e); reavaliar(); desenhar(); });
        } }, icone("tirar"), "Tirar experiência")))),
      h("button", { type: "button", class: "btn", onclick: () => {
        abertas.add(`exp${c.experiencias.push({ empresa: "", cargo: "", periodo: "", texto: [], itens: [] }) - 1}`); mexeu = true; desenhar();
      } }, icone("mais"), "Incluir experiência")),
    parte("listas", "Competências e ferramentas", () => String(c.competencias.length + c.ferramentas.reduce((s, g) => s + g.itens.length, 0)),
      texto("Competências, uma por linha", c.competencias, (v) => { c.competencias = v; }),
      texto("Ferramentas, como \"Grupo: item, item\"", c.ferramentas.map((g) => `${g.grupo}: ${g.itens.join(", ")}`), (v) => {
        c.ferramentas = v.map((l) => { const [, grupo, itens] = l.match(/^([^:]+):(.*)$/) ?? [null, "Ferramentas", l]; return { grupo: grupo.trim(), itens: itens.split(",").map((i) => i.trim()).filter(Boolean) }; }).filter((g) => g.itens.length);
      })),
    parte("formacao", "Formação", () => String(c.formacao.length), texto("Um curso por linha", c.formacao, (v) => { c.formacao = v; })),
    parte("habilidades", "Habilidades", () => String(ativas().length), quadroDeHabilidades));
}

function telaDoCurriculo() {
  return [
    h("div", { class: "papel corpo" },
      h("label", { class: `btn${r.curriculo ? "" : " cheio"} arquivo` }, icone("curriculo"),
        h("input", { type: "file", accept: "application/pdf,.pdf", "aria-label": "Escolher o PDF do currículo", onchange: (e) => escolherPdf(e.target) }), h("span", {}, r.curriculo ? "Trocar PDF" : "Escolher PDF")),
      !r.curriculo && !real ? h("button", { type: "button", class: "btn neutro", onclick: () => usarCurriculo(structuredClone(EXEMPLO), "Este é um currículo fictício.") }, "Usar currículo de exemplo") : null,
      h("div", { class: "suave" }, recado || (real ? "O PDF é lido neste aparelho. Só o texto conferido é salvo." : "O PDF é lido neste aparelho e nada é enviado.")),
      guiado && anterior?.curriculo ? h("button", { type: "button", class: "btn neutro", onclick: desfazerTroca }, "Desfazer a troca") : null),
    r.curriculo ? conferencia() : null,
  ];
}
function conferirCurriculo() {
  if (!r.curriculo) return !real && "Escolha um PDF ou use o currículo de exemplo.";
  if (!r.curriculo.nome) return "Falta o nome, em Dados e resumo.";
  if (r.curriculo.experiencias.some((e) => !e.empresa && !e.cargo)) return "Há uma experiência sem empresa e sem cargo.";
  return r.rascunho && "Confira e toque em Usar este currículo.";
}

const areas = () => escolha("Toque na que combina com você", "radio", iguais([...Object.keys(base.areas), OUTRA]), (v) => v === r.cargo, trocarArea);
const nomesDaVaga = () => [
  direto().length > 0 && varias("Desmarque os que não servem", iguais([...direto(), ...r.proprios]), r.nomes, true),
  !direto().length && r.proprios.length > 0 && varias("Seus nomes", iguais(r.proprios), r.nomes, true),
  contexto().length > 0 && varias("Só se o anúncio falar da área", iguais(contexto()), r.nomes, true),
  acrescentar("Outro nome", (t) => {
    const achado = [...direto(), ...contexto(), ...r.proprios].find((x) => igual(x, t));
    if (!achado) r.proprios.push(t);
    r.nomes.add(achado ?? t);
  }),
];
// Troca os nomes pelos da área nova. O que o currículo comprova fica; o que faltava na área antiga sai da conta.
function trocarArea(area) {
  const { cargo, nomes, proprios, habilidades } = r;
  Object.assign(r, { cargo: area, proprios: [] });
  r.nomes = new Set([...direto(), ...contexto()]);
  if (r.curriculo) r.habilidades = atualizarHabilidades(habilidades.filter((x) => x.situacao !== "falta" || x.desligada), avaliado, r.curriculo, dicionario());
  fecharFolha();
  desenhar();
  if (cargo) avisar("Área trocada", () => { Object.assign(r, { cargo, nomes, proprios, habilidades }); desenhar(); });
}

const linkPrivacidade = () => h("a", { class: "simples", href: "privacidade.html" }, icone("cadeado"), "Privacidade");

const PASSOS = [
  { nome: "Conta", icone: "pessoa", titulo: "Crie sua conta",
    corpo: () => [
      campo("E-mail", { type: "email", autocomplete: "off", value: r.email }, (v) => { r.email = v; }),
      campo("Senha", { type: "password", autocomplete: "off", value: r.senha }, (v) => { r.senha = v; }),
      aceite("Tenho 18 anos ou mais e li a política de privacidade.", r.termos, (v) => { r.termos = v; }),
      linkPrivacidade(),
    ],
    conferir: () => !/^\S+@\S+\.\S+$/.test(r.email.trim()) ? "Digite um e-mail válido." : r.senha.length < 8 ? "A senha precisa de pelo menos 8 caracteres."
      : !r.termos && "Marque que leu a política para continuar.",
    resumo: () => r.email.trim() },

  { nome: "Área", icone: "busca", titulo: "O que você procura", ajuda: "Define quais vagas a busca traz.",
    corpo: () => [
      h("div", { class: "papel" }, item("Área", "busca", r.cargo || "Toque para escolher", () => abrirFolha("Sua área", areas)),
        r.cargo && item("Nomes nos anúncios", "hoje", r.nomes.size ? `${r.nomes.size} ${r.nomes.size === 1 ? "marcado" : "marcados"}` : "Escreva pelo menos um", () => abrirFolha("Nomes nos anúncios", nomesDaVaga))),
      varias("Nível", Object.entries(NIVEIS), r.niveis),
    ],
    conferir: () => !r.cargo ? "Escolha sua área." : !r.nomes.size ? "Inclua ou marque pelo menos um nome de vaga." : r.nomes.size > 60 ? "Use até 60 nomes." : !r.niveis.size && "Escolha pelo menos um nível.",
    campos: () => ({ cargo: r.cargo, niveis: emOrdem(NIVEIS, r.niveis), termos: [...r.nomes] }),
    resumo: () => r.cargo ? `${r.cargo} · ${separar(nomesDe(NIVEIS, r.niveis))}` : "Não escolhida" },

  { nome: "Currículo", icone: "curriculo", titulo: "Seu currículo", ajuda: "Define a nota das vagas e o PDF de cada candidatura.",
    corpo: telaDoCurriculo, conferir: conferirCurriculo, campos: () => ({ curriculo: r.curriculo, habilidades: r.habilidades }),
    resumo: () => r.curriculo ? `${ativas().length} ${ativas().length === 1 ? "habilidade" : "habilidades"}` : "Não enviado" },

  { nome: "Condições", icone: "condicoes", titulo: "Suas condições", ajuda: "Vaga fora disso é descartada, com o motivo.",
    corpo: () => [
      escolha("Vagas", "radio", Object.entries(ONDE), (v) => v === r.onde, (v, _, texto) => { r.onde = v; desenhar(texto); }),
      r.onde === "fora" && h("p", { class: "suave" }, `Só entram as que aceitam quem mora no Brasil.${r.ingles === "nao" ? " Quase todas pedem inglês." : ""}`),
      varias("Modelo de trabalho", Object.entries(MODELOS), r.modelos, true),
      precisaCidade() && campo("Sua cidade", { value: r.cidade, placeholder: "Curitiba, PR", maxlength: "80" }, (v) => { r.cidade = v; }),
      varias("Contrato", Object.entries(CONTRATOS), r.contratos, true),
      tabelaDePisos(),
      escolha("Inglês", "radio", Object.entries(INGLES), (v) => v === r.ingles, (v, _, texto) => { r.ingles = v; desenhar(texto); }),
    ],
    conferir: () => !r.modelos.size ? "Escolha pelo menos um modelo." : precisaCidade() && !/[a-z]/i.test(r.cidade) ? "Informe sua cidade."
      : !r.contratos.size ? "Escolha pelo menos um contrato." : Object.values(r.pisos).some((p) => Object.values(p).some((x) => x < 0)) && "O salário não pode ser negativo.",
    campos: () => ({ modelos: emOrdem(MODELOS, r.modelos), cidade: precisaCidade() ? r.cidade.trim() : null, contratos: emOrdem(CONTRATOS, r.contratos), pisos: r.pisos, ingles: r.ingles, onde: r.onde }),
    resumo: () => [separar(nomesDe(MODELOS, r.modelos)), precisaCidade() && r.cidade.trim(), separar(nomesDe(CONTRATOS, r.contratos)), INGLES[r.ingles], r.onde === "fora" && "Brasil e fora"].filter(Boolean).join(" · ") },

  { nome: "Empresas bloqueadas", icone: "bloqueio", titulo: "Empresas que você não quer", ajuda: "Vagas delas nunca aparecem.",
    corpo: empresas, conferir: () => false, campos: () => ({ bloqueio: r.bloqueio }),
    resumo: () => r.bloqueio.length ? String(r.bloqueio.length) : "Nenhuma" },

  { nome: "Vagas afirmativas", icone: "grupos", titulo: "Vagas afirmativas", ajuda: "Opcional. Marque as que quer ver.",
    corpo: () => [
      varias("Mostrar vagas para", Object.entries(GRUPOS), r.grupos, true),
      h("p", { class: "suave" }, r.grupos.size ? "As de outros grupos não aparecem." : "Sem marcar, nenhuma vaga afirmativa aparece."),
      r.grupos.size ? h("div", { class: "papel corpo" },
        h("div", {}, "Essa resposta pode revelar um dado sensível. Ela só filtra vagas: não vai para empresas nem para o currículo."),
        aceite("Autorizo esse uso.", r.consentimento, (v) => { r.consentimento = v; }),
        h("button", { type: "button", class: "btn neutro", onclick: () => { r.grupos.clear(); r.consentimento = false; desenhar(); } }, "Apagar resposta")) : null,
    ],
    conferir: () => r.grupos.size && !r.consentimento && "Autorize o uso ou apague a resposta.",
    campos: () => ({ grupos: emOrdem(GRUPOS, r.grupos) }),
    resumo: () => r.grupos.size ? `${r.grupos.size} ${r.grupos.size === 1 ? "grupo" : "grupos"}` : "Nenhuma" },
];
const RESUMO = PASSOS.length, EXCLUIR = RESUMO + 1, RESPOSTAS = RESUMO + 2, NOTA = RESUMO + 3, PRONTAS = RESUMO + 4;
const primeiro = real ? 1 : 0; // a conta já existe

function preencher({ linha, grupos }) {
  r.grupos = new Set(grupos);
  r.consentimento = grupos.length > 0;
  if (!linha) return;
  Object.assign(r, { curriculo: linha.curriculo, habilidades: linha.habilidades, cidade: linha.cidade ?? "", pisos: linha.pisos, ingles: linha.ingles, bloqueio: linha.bloqueio,
    cargo: linha.cargo, onde: linha.onde ?? "brasil", niveis: new Set(linha.niveis), modelos: new Set(linha.modelos), contratos: new Set(linha.contratos), nomes: new Set(linha.termos) });
  if (r.curriculo) r.curriculo = { ...vazio(), ...r.curriculo };
  avaliado = structuredClone(r.curriculo);
  r.proprios = linha.termos.filter((t) => !direto().includes(t) && !contexto().includes(t));
}

// ---- Salvar sozinho. Só vai ao banco o que mudou e está válido; o resto espera a pessoa completar.
const salvos = {}; // campo -> o que está no banco, em JSON
let novo = false;  // ainda não há linha no banco
let relogio, insistiu = false, falhou = false, situacao = "";
let fila = Promise.resolve(true);

const problemaDe = (i) => PASSOS[i].conferir() || "";
const primeiroProblema = () => PASSOS.findIndex((p, i) => i >= primeiro && problemaDe(i));
function mudancas() {
  const campos = Object.assign({}, ...PASSOS.filter((p, i) => i >= primeiro && !problemaDe(i)).map((p) => p.campos()));
  return Object.fromEntries(Object.entries(campos).filter(([k, v]) => JSON.stringify(v) !== salvos[k]));
}
const anotar = (campos) => { for (const [k, v] of Object.entries(campos)) salvos[k] = JSON.stringify(v); };
function mostrarSituacao(texto) { situacao = texto; const e = app.querySelector("#situacao"); if (e) e.textContent = texto; }
const indicador = () => h("span", { class: "suave", id: "situacao", role: "status" }, situacao);

function agendar() {
  if (!real || guiado) return;
  insistiu = false;
  const problema = passo < RESUMO ? problemaDe(passo) : "";
  if (passo < RESUMO && !r.rascunho) erro.textContent = problema;
  if (respostas.size || Object.keys(mudancas()).length) {
    clearTimeout(relogio);
    mostrarSituacao("Salvando...");
    relogio = setTimeout(guardar, 700);
  } else if (problema) mostrarSituacao("Não salvo");
  else if (situacao === "Não salvo") mostrarSituacao("");
}
function guardar() { clearTimeout(relogio); fila = fila.then(gravar); return fila; }
async function gravar() {
  const campos = structuredClone(mudancas());
  if (!respostas.size && !Object.keys(campos).length) return true;
  try {
    for (const [id, anos] of [...respostas]) {
      await dados.responder(id, anos);
      if (respostas.get(id) === anos) respostas.delete(id); // mudou enquanto gravava? fica para a próxima
    }
    if (Object.keys(campos).length) {
      await dados.salvarCadastro(campos, novo);
      anotar(campos);
      novo = false;
    }
    if (passo !== RESUMO) app.querySelector("nav")?.replaceWith(barra());
    if (falhou) avisar("Salvo");
    falhou = false;
    mostrarSituacao(passo < RESUMO && problemaDe(passo) ? "Não salvo" : "Salvo");
    return true;
  } catch (e) {
    if (e instanceof PrecisaEntrar) { location.href = "./"; return false; }
    falhou = true;
    mostrarSituacao("Não salvo");
    avisar(`Ainda não foi salvo. ${e.message}`, guardar, "Tentar");
    return false;
  }
}
// As empresas do currículo só entram no bloqueio quando a pessoa termina de editar, não a cada letra.
function fecharPasso() {
  if (PASSOS[passo]?.nome !== "Currículo" || !mexeu || problemaDe(passo)) return;
  bloquearEmpresas();
  mexeu = false;
}
// Sai para outra aba do app sem perder nada calado: o que falta é dito uma vez, e o segundo toque sai.
async function sair(href, antes) {
  fecharPasso();
  const i = primeiroProblema(), salvou = await guardar();
  if (!insistiu && (i >= 0 || !salvou)) {
    if (i >= 0) avisar(`${PASSOS[i].nome}: ${problemaDe(i)} Toque de novo para sair sem salvar.`);
    insistiu = true;
    return;
  }
  antes?.();
  location.href = href;
}
const barra = () => menu("pessoa", (aba, href) => { if (aba !== "pessoa") sair(href); else if (passo !== RESUMO) ir(RESUMO); return true; }, semResposta() > 0 || perguntasDaNota() > 0 || semRespostaPronta() > 0 || !r.curriculo);

// ---- Anos de experiência: o que as vagas pedem e o currículo só cita.
let perguntas = [];          // as sem resposta primeiro; a ordem não muda enquanto a pessoa responde
const respostas = new Map(); // id -> anos, ainda por salvar
const semResposta = () => perguntas.filter((p) => p.anos == null).length;
const faltam = () => { const n = semResposta(); return n ? `${n} sem resposta` : "Tudo respondido"; };
function experiencia() {
  erro = h("div", { class: "alerta", role: "alert" });
  const { fatia, botoes } = paginar("respostas", perguntas, pagina, cabem, (n, foco) => { pagina = n; desenhar(foco); });
  return [
    h("header", {}, h("div", { class: "titulo" }, redondo("voltar", "Voltar ao Perfil", { onclick: () => ir(RESUMO) }), h("h1", { tabindex: "-1" }, "Anos de experiência"), indicador()),
      h("p", { class: "suave" }, "As vagas pedem. Se nunca usou, responda 0.")),
    h("main", {}, h("div", { class: "papel" }, fatia.map((p) => h("label", { "data-lista": "", class: "linha lado" }, h("span", {}, p.habilidade),
      h("input", { class: "campo curto", type: "number", inputmode: "numeric", min: "0", max: "50", placeholder: "Anos", value: p.anos == null ? null : String(p.anos), oninput: (e) => {
        const texto = e.target.value, anos = texto === "" ? null : Number(texto);
        const valido = !e.target.validity.badInput && (anos === null || (Number.isInteger(anos) && anos >= 0 && anos <= 50));
        erro.textContent = valido ? "" : `${p.habilidade}: digite um número inteiro de 0 a 50.`;
        if (!valido) { respostas.delete(p.id); return; }
        p.anos = anos;
        respostas.set(p.id, anos);
      } })))), botoes, erro),
    barra(),
  ];
}

const item = (nome, figura, situacaoDele, destino, falta) => h("button", { type: "button", class: "linha lado abre", "aria-label": `Mudar ${nome}: ${situacaoDele}`, onclick: () => typeof destino === "function" ? destino() : ir(destino) },
  h("span", { class: "item" }, comBolinha(icone(figura), falta), h("span", {}, h("span", { class: "suave" }, nome), h("span", {}, situacaoDele))), icone("editar"));

function resumo() {
  const i = guiado ? -1 : primeiroProblema();
  erro = h("div", { class: "alerta", role: "status" }, i >= 0 ? `${PASSOS[i].nome}: ${problemaDe(i)}` : "");
  return [
    h("header", {}, h("div", { class: "titulo" }, real ? simbolo() : redondo("voltar", "Voltar", { onclick: () => ir(RESUMO - 1) }), h("h1", { tabindex: "-1" }, real ? "Perfil" : "Tudo certo?"), indicador(),
      real && redondo("sair", "Sair da conta", { onclick: () => sair("./", () => dados.sair()) }))),
    h("main", {}, h("div", { class: "papel" },
      real && r.curriculo ? item("Nota do currículo", "brilho", resumoDaNota(), NOTA, perguntasDaNota() > 0) : null,
      real && !guiado ? item("Respostas prontas", "conversa", resumoDasRespostas(), PRONTAS, semRespostaPronta() > 0) : null,
      perguntas.length ? item("Anos de experiência", "pergunta", faltam(), RESPOSTAS, semResposta() > 0) : null,
      PASSOS.slice(primeiro).map((p, i) => item(p.nome, p.icone, p.resumo(), i + primeiro, real && p.nome === "Currículo" && !r.curriculo))), erro,
      real && h("div", { class: "suave" }, "As mudanças são salvas sozinhas e valem na próxima busca."),
      h("div", { class: "rodape-conta" }, linkPrivacidade(), real && h("button", { type: "button", class: "simples perigo", onclick: () => ir(EXCLUIR) }, icone("lixeira"), "Excluir conta"))),
    real ? barra() : h("div", { class: "acoes unica" }, h("button", { type: "button", class: "btn cheio grande", onclick: () => location.reload() }, "Recomeçar")),
  ];
}

function exclusao() {
  erro = h("div", { class: "alerta", role: "alert" });
  const senha = h("input", { class: "campo", type: "password", autocomplete: "current-password" });
  const botao = h("button", { class: "btn perigo grande" }, icone("lixeira"), "Excluir para sempre");
  return [h("form", { novalidate: true, onsubmit: async (e) => {
    e.preventDefault();
    if (!senha.value) { erro.textContent = "Digite sua senha."; senha.focus(); return; }
    botao.disabled = true;
    erro.textContent = "";
    try {
      await dados.excluirConta(senha.value);
      app.replaceChildren(porta(h("h1", {}, "Conta excluída"), h("div", {}, "Seus dados foram apagados."), h("a", { class: "btn", href: "./" }, "Ir para o início")));
    } catch (x) {
      if (x instanceof PrecisaEntrar) { location.href = "./"; return; }
      erro.textContent = navigator.onLine ? x.message : "Sem internet. Nada foi apagado.";
      botao.disabled = false;
    }
  } },
    h("header", {}, h("div", { class: "titulo" }, redondo("voltar", "Voltar", { onclick: () => ir(RESUMO) }), h("h1", { tabindex: "-1" }, "Excluir conta"))),
    h("main", {},
      h("div", { class: "papel corpo" },
        h("div", { class: "forte" }, "Não dá para desfazer."),
        h("div", {}, "Apaga sua conta, currículo, preferências, vagas e o andamento das candidaturas."),
        h("div", { class: "suave" }, "Arquivos do robô no seu computador não são apagados.")),
      h("label", { class: "rotulo" }, `Senha de ${dados.email || "sua conta"}`, senha), erro),
    h("div", { class: "acoes unica" }, botao))];
}

async function avancar(botao) {
  const problema = problemaDe(passo);
  if (problema) { erro.textContent = problema; erro.scrollIntoView({ block: "center" }); return; }
  fecharPasso();
  if (!real || passo < RESUMO - 1) { ir(passo + 1); return; }
  botao.disabled = true;
  if (await guardar()) { guiado = false; ir(RESUMO); } else botao.disabled = false;
}

function etapa() {
  const p = PASSOS[passo], total = RESUMO - primeiro, atual = passo - primeiro + 1;
  erro = h("div", { class: "alerta", role: "alert" });
  const seta = !guiado ? redondo("voltar", "Voltar ao Perfil", { onclick: () => ir(RESUMO) })
    : passo > primeiro ? redondo("voltar", "Voltar", { onclick: () => ir(passo - 1) })
      : real ? redondo("sair", "Sair da conta", { onclick: () => { dados.sair(); location.href = "./"; } }) : redondo("voltar", "Voltar ao app", { href: "./" });
  // No primeiro cadastro o botão leva ao próximo passo. Depois não há botão, a não ser para trocar o currículo pelo do PDF.
  const rodape = guiado ? h("div", { class: "acoes unica" }, h("button", { class: "btn cheio grande" }, passo < RESUMO - 1 ? "Continuar" : real ? "Concluir" : r.grupos.size ? "Continuar" : "Pular"))
    : r.rascunho && p.nome === "Currículo" ? h("div", { class: "acoes" }, h("button", { type: "button", class: "btn neutro grande", onclick: desfazerTroca }, "Descartar"),
      h("button", { type: "button", class: "btn cheio grande", onclick: confirmarCurriculo }, "Usar este currículo")) : barra();
  return [h("form", { novalidate: true, onsubmit: (e) => { e.preventDefault(); if (guiado) avancar(e.submitter ?? {}); else document.activeElement?.blur(); } },
    h("header", {},
      guiado && h("progress", { max: String(total), value: String(atual), "aria-label": `Passo ${atual} de ${total}` }),
      h("div", { class: "titulo" }, seta, h("h1", { tabindex: "-1" }, p.titulo), guiado ? h("span", { class: "suave" }, `${atual}/${total}`) : indicador()),
      p.ajuda && h("p", { class: "suave" }, p.ajuda)),
    h("main", {}, p.corpo(), erro), rodape)];
}

function telaCriarConta() {
  const email = h("input", { class: "campo", type: "email", autocomplete: "username", required: true });
  const senha = h("input", { class: "campo", type: "password", autocomplete: "new-password", required: true, minlength: "8" });
  const falha = h("div", { class: "alerta", role: "alert" });
  const botao = h("button", { class: "btn cheio grande" }, "Criar conta");
  let leu = false;
  app.replaceChildren(h("form", { novalidate: true, onsubmit: async (e) => {
    e.preventDefault();
    falha.textContent = !/^\S+@\S+\.\S+$/.test(email.value.trim()) ? "Digite um e-mail válido." : senha.value.length < 8 ? "A senha precisa de pelo menos 8 caracteres."
      : !leu ? "Marque que leu e aceita a política." : "";
    if (falha.textContent) return;
    botao.disabled = true;
    try {
      if (await dados.criarConta(email.value.trim(), senha.value)) { location.reload(); return; }
      app.replaceChildren(porta(h("h1", {}, "Confira seu e-mail"),
        h("div", {}, `Enviamos um link para ${email.value.trim()}. Abra o link e depois entre com sua senha.`),
        h("div", { class: "suave" }, "Não chegou? Veja o spam. Se você já tinha conta, é só entrar."), h("a", { class: "btn", href: "./" }, "Ir para a entrada")));
    } catch (x) {
      falha.textContent = navigator.onLine ? x.message : "Sem internet. Tente de novo.";
      botao.disabled = false;
    }
  } },
    h("header", {}, h("div", { class: "titulo" }, redondo("voltar", "Voltar", { href: "./" }), h("h1", { tabindex: "-1" }, "Crie sua conta"))),
    h("main", {}, h("label", { class: "rotulo" }, "E-mail", email), h("label", { class: "rotulo" }, "Senha, com 8 caracteres ou mais", senha),
      aceite("Tenho 18 anos ou mais, li e aceito a política de privacidade.", false, (v) => { leu = v; falha.textContent = ""; }), linkPrivacidade(), falha),
    h("div", { class: "acoes unica" }, botao)));
}

function ir(n) { fecharPasso(); passo = n; pagina = 0; desenhar(); scrollTo(0, 0); app.querySelector("h1").focus({ preventScroll: true }); }

const mostrar = () => app.replaceChildren(...[!real && h("div", { class: "demo" }, "Demonstração: nada é salvo. Não use sua senha real."), ...(passo < RESUMO ? etapa() : passo === EXCLUIR ? exclusao() : passo === RESPOSTAS ? experiencia() : passo === PRONTAS ? telaDasRespostas({ voltar: () => ir(RESUMO), indicador: indicador(), barra: barra(), pagina, cabem, virar: (n, foco) => { pagina = n; desenhar(foco); } }) : passo === NOTA ? telaDaNota({ voltar: () => ir(RESUMO), indicador: indicador(), barra: barra() }) : resumo())].filter(Boolean));

// `foco` devolve o cursor à opção ou ao campo que a pessoa acabou de usar.
function desenhar(foco) {
  cabem = Infinity;
  mostrar();
  const linhas = app.querySelectorAll("[data-lista]");
  if (linhas.length) { cabem = quantosCabem(linhas, 3, 60); mostrar(); }
  redesenharFolha();
  agendar();
  if (!foco) return;
  const alvo = [...document.querySelectorAll("[data-foco]")].find((e) => e.dataset.foco === foco)
    ?? [...document.querySelectorAll(".opcao")].find((e) => e.textContent === foco)?.querySelector("input");
  alvo?.focus({ preventScroll: true });
}

for (const evento of ["input", "change"]) document.addEventListener(evento, agendar);
addEventListener("online", () => { if (real && !guiado) guardar(); });
document.addEventListener("visibilitychange", () => {
  if (!document.hidden || !real || guiado) return;
  if (!document.activeElement?.matches("input,textarea")) fecharPasso();
  guardar();
});

async function iniciar() {
  try {
    if (real) {
      const [acesso, cadastro, lista] = await Promise.all([dados.situacao(), dados.cadastro(), dados.perguntas()]);
      perguntas = [...lista.filter((p) => p.anos == null), ...lista.filter((p) => p.anos != null)];
      if (!acesso.aceitou) { location.href = "./"; return; } // o aceite é pedido lá
      preencher(cadastro);
      await carregarNota({ curriculo: () => r.curriculo, salvar: guardar, desenhar, aberta: () => passo === NOTA || passo === RESUMO,
        trocar: (onde, texto) => { escrever(r.curriculo, onde, texto); reavaliar(); mexeu = false; } });
      await carregarRespostas({ desenhar, contratos: () => r.contratos,
        cadastro: () => ({ ...r.curriculo, pisos: r.pisos, ingles: r.ingles, cidade: precisaCidade() ? r.cidade : "", niveis: emOrdem(NIVEIS, r.niveis) }) });
      novo = guiado = !cadastro.linha;
      if (!novo) for (const p of PASSOS.slice(primeiro)) anotar(p.campos());
      passo = novo ? primeiro : RESUMO;
    } else if (await dados.cadastroAberto()) { telaCriarConta(); return; }
  } catch (e) {
    if (e instanceof PrecisaEntrar) { location.href = "./"; return; }
    app.replaceChildren(porta(h("p", {}, navigator.onLine ? e.message : "Você está sem internet."), h("button", { class: "btn cheio grande", onclick: iniciar }, "Tentar de novo")));
    return;
  }
  desenhar();
}
iniciar();
