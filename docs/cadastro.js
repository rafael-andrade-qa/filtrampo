// Cadastro. Quem já entrou no app edita o próprio, guardado no banco.
// Quem não entrou vê uma demonstração: tudo fica na memória desta aba e nada é enviado.
import { dados, PrecisaEntrar } from "./dados.js";
import { h, icone, paginar, quantosCabem, redondo } from "./elemento.js";
import { atualizarHabilidades, lerPdf, vazio } from "./curriculo.js";

const app = document.getElementById("app");
const real = dados.entrou;

// Um cargo por entrada; os termos vêm marcados e a pessoa ajusta. Os nomes são os de robo/cadastro.py.
const CARGOS = {
  "QA / Testes de software": {
    direto: ["QA", "Tester", "Testador", "Analista de testes", "SDET", "Engenheiro de testes", "Automação de testes", "Qualidade de software"],
    contexto: ["Analista de qualidade", "Engenheiro de qualidade"],
  },
};
const cargo = Object.keys(CARGOS)[0];
const { direto, contexto } = CARGOS[cargo];

// Código no banco -> texto na tela.
const NIVEIS = { estagio: "Estágio", junior: "Júnior", pleno: "Pleno", senior: "Sênior" };
const MODELOS = { remoto: "Remoto", hibrido: "Híbrido", presencial: "Presencial" };
const CONTRATOS = { PJ: "PJ", CLT: "CLT" };
const INGLES = { nao: "Sem inglês", le: "Leio e escrevo", conversa: "Converso" };
const GRUPOS = { negras: "Pessoas negras (pretas e pardas)", indigenas: "Pessoas indígenas", pcd: "Pessoas com deficiência (PCD)", mulheres: "Mulheres", lgbt: "Pessoas LGBTQIA+", "50mais": "Pessoas 50+" };

const EXEMPLO = {
  ...vazio(), nome: "Fulano de Tal", titulo: "Analista de QA Pleno", contato: ["Brasil", "fulano@example.com"], resumo: ["Analista de QA com foco em produtos digitais."],
  competencias: ["Testes E2E", "Scrum"], ferramentas: [{ grupo: "Automação", itens: ["Cypress", "Postman"] }], formacao: ["Faculdade Modelo · Sistemas de Informação"],
  experiencias: [{ empresa: "Empresa Atual", cargo: "Analista de QA Pleno", periodo: "2023 - atual", texto: [], itens: ["Testes de API", "Pipelines de CI/CD"] },
    { empresa: "Empresa Anterior", cargo: "Analista de QA Júnior", periodo: "2020 - 2022", texto: [], itens: ["Testes manuais", "Consultas em SQL"] }],
};

const r = {
  email: "fulano@example.com", senha: "senha-de-exemplo", termos: false,
  curriculo: null, habilidades: [],
  niveis: new Set(["pleno"]), nomes: new Set([...direto, ...contexto]), proprios: [],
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
      h("div", {}, b.nome), redondo("tirar", `Tirar ${b.nome}`, { onclick: () => { r.bloqueio = r.bloqueio.filter((x) => x !== b); desenhar("Nome da empresa"); } })))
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
  r.habilidades = atualizarHabilidades(r.habilidades, avaliado, r.curriculo);
  avaliado = structuredClone(r.curriculo);
}
function usarCurriculo(novo, texto) {
  anterior = r.curriculo && { curriculo: r.curriculo, habilidades: r.habilidades, avaliado };
  r.curriculo = novo;
  recado = texto;
  abertas.clear();
  reavaliar();
  desenhar();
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
        h("button", { type: "button", class: "btn neutro", onclick: () => { c.experiencias.splice(i, 1); abertas.delete(`exp${i}`); reavaliar(); desenhar(); } }, icone("tirar"), "Tirar experiência")))),
      h("button", { type: "button", class: "btn", onclick: () => {
        abertas.add(`exp${c.experiencias.push({ empresa: "", cargo: "", periodo: "", texto: [], itens: [] }) - 1}`); mexeu = true; desenhar();
      } }, icone("mais"), "Incluir experiência")),
    parte("listas", "Competências e ferramentas", () => String(c.competencias.length + c.ferramentas.reduce((s, g) => s + g.itens.length, 0)),
      texto("Competências, uma por linha", c.competencias, (v) => { c.competencias = v; }),
      texto("Ferramentas, como \"Grupo: item, item\"", c.ferramentas.map((g) => `${g.grupo}: ${g.itens.join(", ")}`), (v) => {
        c.ferramentas = v.map((l) => { const [, grupo, itens] = l.match(/^([^:]+):(.*)$/) ?? [null, "Ferramentas", l]; return { grupo: grupo.trim(), itens: itens.split(",").map((i) => i.trim()).filter(Boolean) }; }).filter((g) => g.itens.length);
      })),
    parte("formacao", "Formação", () => String(c.formacao.length), texto("Um curso por linha", c.formacao, (v) => { c.formacao = v; })),
    parte("habilidades", "Habilidades para a nota", () => String(ativas().length), quadroDeHabilidades));
}

function telaDoCurriculo() {
  return [
    h("div", { class: "papel corpo" },
      h("label", { class: `btn${r.curriculo ? "" : " cheio"} arquivo` }, icone("curriculo"),
        h("input", { type: "file", accept: "application/pdf,.pdf", "aria-label": "Escolher o PDF do currículo", onchange: (e) => escolherPdf(e.target) }), h("span", {}, r.curriculo ? "Trocar PDF" : "Escolher PDF")),
      !r.curriculo && !real ? h("button", { type: "button", class: "btn neutro", onclick: () => usarCurriculo(structuredClone(EXEMPLO), "Este é um currículo fictício.") }, "Usar currículo de exemplo") : null,
      h("div", { class: "suave" }, recado || (real ? "O PDF é lido neste aparelho. Só o texto conferido é salvo." : "O PDF é lido neste aparelho e nada é enviado.")),
      anterior ? h("button", { type: "button", class: "btn neutro", onclick: () => {
        Object.assign(r, { curriculo: anterior.curriculo, habilidades: anterior.habilidades }); avaliado = anterior.avaliado; anterior = null; recado = ""; abertas.clear(); desenhar();
      } }, "Desfazer a troca") : null),
    r.curriculo ? conferencia() : null,
  ];
}
function conferirCurriculo() {
  if (!r.curriculo) return !real && "Escolha um PDF ou use o currículo de exemplo.";
  if (!r.curriculo.nome) return "Falta o nome, em Dados e resumo.";
  if (r.curriculo.experiencias.some((e) => !e.empresa && !e.cargo)) return "Há uma experiência sem empresa e sem cargo.";
  if (mexeu) bloquearEmpresas();
  return false;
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

  { nome: "Currículo", icone: "curriculo", titulo: "Seu currículo", ajuda: "Define a nota das vagas e o PDF de cada candidatura.",
    corpo: telaDoCurriculo, conferir: conferirCurriculo,
    resumo: () => r.curriculo ? `${ativas().length} ${ativas().length === 1 ? "habilidade" : "habilidades"}` : "Não enviado" },

  { nome: "Vaga", icone: "busca", titulo: "Vaga que você procura", ajuda: cargo,
    corpo: () => [
      varias("Nível", Object.entries(NIVEIS), r.niveis),
      varias("Nomes que ela pode ter", iguais([...direto, ...r.proprios]), r.nomes),
      acrescentar("Outro nome", (t) => {
        const achado = [...direto, ...contexto, ...r.proprios].find((x) => igual(x, t));
        if (!achado) r.proprios.push(t);
        r.nomes.add(achado ?? t);
      }),
      varias("Só se falar de software", iguais(contexto), r.nomes),
    ],
    conferir: () => !r.niveis.size ? "Escolha pelo menos um nível." : !r.nomes.size ? "Deixe pelo menos um nome marcado." : r.nomes.size > 60 && "Use até 60 nomes.",
    resumo: () => `${separar(nomesDe(NIVEIS, r.niveis))} · ${r.nomes.size} ${r.nomes.size === 1 ? "nome" : "nomes"}` },

  { nome: "Condições", icone: "condicoes", titulo: "Suas condições", ajuda: "Vaga fora disso é descartada, com o motivo.",
    corpo: () => [
      varias("Modelo", Object.entries(MODELOS), r.modelos, true),
      precisaCidade() && campo("Sua cidade", { value: r.cidade, placeholder: "Curitiba, PR", maxlength: "80" }, (v) => { r.cidade = v; }),
      varias("Contrato", Object.entries(CONTRATOS), r.contratos, true),
      tabelaDePisos(),
      escolha("Inglês", "radio", Object.entries(INGLES), (v) => v === r.ingles, (v) => { r.ingles = v; }),
    ],
    conferir: () => !r.modelos.size ? "Escolha pelo menos um modelo." : precisaCidade() && !/[a-z]/i.test(r.cidade) ? "Informe sua cidade."
      : !r.contratos.size ? "Escolha pelo menos um contrato." : Object.values(r.pisos).some((p) => Object.values(p).some((x) => x < 0)) && "O salário não pode ser negativo.",
    resumo: () => [separar(nomesDe(MODELOS, r.modelos)), precisaCidade() && r.cidade.trim(), separar(nomesDe(CONTRATOS, r.contratos)), INGLES[r.ingles]].filter(Boolean).join(" · ") },

  { nome: "Empresas bloqueadas", icone: "bloqueio", titulo: "Empresas que você não quer", ajuda: "Vagas delas nunca aparecem.",
    corpo: empresas, conferir: () => false,
    resumo: () => r.bloqueio.length ? String(r.bloqueio.length) : "Nenhuma" },

  { nome: "Vagas afirmativas", icone: "grupos", titulo: "Vagas afirmativas", ajuda: "Opcional. Marque as que quer ver.",
    corpo: () => [
      varias("Mostrar vagas para", Object.entries(GRUPOS), r.grupos, true),
      h("p", { class: "suave" }, r.grupos.size ? "As exclusivas de outros grupos ficam escondidas." : "Sem marcar, você vê todas, com aviso."),
      r.grupos.size ? h("div", { class: "papel corpo" },
        h("div", {}, "Essa resposta pode revelar um dado sensível. Ela só filtra vagas: não vai para empresas nem para o currículo."),
        aceite("Autorizo esse uso.", r.consentimento, (v) => { r.consentimento = v; }),
        h("button", { type: "button", class: "btn neutro", onclick: () => { r.grupos.clear(); r.consentimento = false; desenhar(); } }, "Apagar resposta")) : null,
    ],
    conferir: () => r.grupos.size && !r.consentimento && "Autorize o uso ou apague a resposta.",
    resumo: () => r.grupos.size ? `${r.grupos.size} ${r.grupos.size === 1 ? "grupo" : "grupos"}` : "Todas, com aviso" },
];
const RESUMO = PASSOS.length, EXCLUIR = RESUMO + 1;
const primeiro = real ? 1 : 0; // a conta já existe

function preencher({ linha, grupos }) {
  r.grupos = new Set(grupos);
  r.consentimento = grupos.length > 0;
  if (!linha) return;
  Object.assign(r, { curriculo: linha.curriculo, habilidades: linha.habilidades, cidade: linha.cidade ?? "", pisos: linha.pisos, ingles: linha.ingles, bloqueio: linha.bloqueio,
    niveis: new Set(linha.niveis), modelos: new Set(linha.modelos), contratos: new Set(linha.contratos), nomes: new Set(linha.termos) });
  if (r.curriculo) r.curriculo = { ...vazio(), ...r.curriculo };
  avaliado = structuredClone(r.curriculo);
  r.proprios = linha.termos.filter((t) => !direto.includes(t) && !contexto.includes(t));
}
const paraOBanco = () => ({ cargo, niveis: emOrdem(NIVEIS, r.niveis), termos: [...r.nomes], modelos: emOrdem(MODELOS, r.modelos), cidade: precisaCidade() ? r.cidade.trim() : null,
  contratos: emOrdem(CONTRATOS, r.contratos), pisos: r.pisos, ingles: r.ingles, bloqueio: r.bloqueio, habilidades: r.habilidades, curriculo: r.curriculo });

async function salvar(botao) {
  const errado = PASSOS.findIndex((p, i) => i >= primeiro && p.conferir());
  if (errado >= 0) { ir(errado); erro.textContent = PASSOS[errado].conferir(); return; }
  botao.disabled = true;
  erro.textContent = "";
  try {
    await dados.salvarCadastro(paraOBanco(), emOrdem(GRUPOS, r.grupos));
    erro.className = "suave";
    erro.textContent = "Salvo. Vale a partir da próxima busca.";
  } catch (e) {
    if (e instanceof PrecisaEntrar) { location.href = "./"; return; }
    erro.className = "alerta";
    erro.textContent = navigator.onLine ? `Não deu para salvar. ${e.message}` : "Sem internet. Nada foi salvo.";
  }
  botao.disabled = false;
}

function resumo() {
  erro = h("div", { class: "alerta", role: "status" });
  return [
    h("header", {}, h("div", { class: "titulo" }, real ? redondo("voltar", "Voltar ao app", { href: "./" }) : redondo("voltar", "Voltar", { onclick: () => ir(RESUMO - 1) }), h("h1", { tabindex: "-1" }, real ? "Meu cadastro" : "Tudo certo?"))),
    h("main", {}, h("div", { class: "papel" }, PASSOS.slice(primeiro).map((p, i) => h("div", { class: "linha lado" },
      h("div", { class: "item" }, icone(p.icone), h("div", {}, h("div", { class: "suave" }, p.nome), h("div", {}, p.resumo()))),
      redondo("editar", `Mudar ${p.nome}`, { onclick: () => ir(i + primeiro) })))), erro,
      h("div", { class: "rodape-conta" }, linkPrivacidade(), real && h("button", { type: "button", class: "simples perigo", onclick: () => ir(EXCLUIR) }, icone("lixeira"), "Excluir conta"))),
    real ? h("div", { class: "acoes unica" }, h("button", { type: "button", class: "btn cheio grande", onclick: (e) => salvar(e.target) }, "Salvar"))
      : h("div", { class: "acoes unica" }, h("button", { type: "button", class: "btn cheio grande", onclick: () => location.reload() }, "Recomeçar")),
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
      app.replaceChildren(h("div", { class: "entrar" }, h("h1", {}, "Conta excluída"), h("div", {}, "Seus dados foram apagados do banco."), h("a", { class: "btn", href: "./" }, "Ir para o início")));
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
        h("div", {}, "Apaga do banco sua conta, currículo, preferências, vagas e o andamento das candidaturas."),
        h("div", { class: "suave" }, "Arquivos do robô no seu computador não são apagados.")),
      h("label", { class: "rotulo" }, `Senha de ${dados.email || "sua conta"}`, senha), erro),
    h("div", { class: "acoes unica" }, botao))];
}

function etapa() {
  const p = PASSOS[passo];
  erro = h("div", { class: "alerta", role: "alert" });
  // Editando, cada tela volta ao resumo; no cadastro novo, segue para a próxima.
  return [h("form", { novalidate: true, onsubmit: (e) => {
    e.preventDefault();
    const problema = p.conferir();
    if (problema) { erro.textContent = problema; erro.scrollIntoView({ block: "center" }); } else ir(real ? RESUMO : passo + 1);
  } },
    h("header", {},
      !real && h("progress", { max: String(RESUMO), value: String(passo + 1), "aria-label": `Passo ${passo + 1} de ${RESUMO}` }),
      h("div", { class: "titulo" }, !real && passo === 0 ? redondo("voltar", "Voltar ao app", { href: "./" }) : redondo("voltar", "Voltar", { onclick: () => ir(real ? RESUMO : passo - 1) }), h("h1", { tabindex: "-1" }, p.titulo), !real && h("span", { class: "suave" }, `${passo + 1}/${RESUMO}`)),
      p.ajuda && h("p", { class: "suave" }, p.ajuda)),
    h("main", {}, p.corpo(), erro),
    h("div", { class: "acoes unica" }, h("button", { class: "btn cheio grande" }, real ? "Pronto" : passo === RESUMO - 1 && !r.grupos.size ? "Pular" : "Continuar")))];
}

function ir(n) { passo = n; pagina = 0; desenhar(); scrollTo(0, 0); app.querySelector("h1").focus({ preventScroll: true }); }

const mostrar = () => app.replaceChildren(...[!real && h("div", { class: "demo" }, "Demonstração: nada é salvo. Não use sua senha real."), ...(passo < RESUMO ? etapa() : passo === EXCLUIR ? exclusao() : resumo())].filter(Boolean));

// `foco` devolve o cursor à opção ou ao campo que a pessoa acabou de usar.
function desenhar(foco) {
  cabem = Infinity;
  mostrar();
  const linhas = app.querySelectorAll("[data-lista]");
  if (linhas.length) { cabem = quantosCabem(linhas, 3, 60); mostrar(); }
  if (!foco) return;
  const alvo = [...app.querySelectorAll("[data-foco]")].find((e) => e.dataset.foco === foco)
    ?? [...app.querySelectorAll(".opcao")].find((e) => e.textContent === foco)?.querySelector("input");
  alvo?.focus({ preventScroll: true });
}

async function iniciar() {
  if (real) {
    try { preencher(await dados.cadastro()); passo = RESUMO; } catch (e) {
      if (e instanceof PrecisaEntrar) { location.href = "./"; return; }
      app.replaceChildren(h("div", { class: "entrar" }, h("p", {}, navigator.onLine ? e.message : "Você está sem internet."), h("button", { class: "btn cheio grande", onclick: iniciar }, "Tentar de novo")));
      return;
    }
  }
  desenhar();
}
iniciar();
