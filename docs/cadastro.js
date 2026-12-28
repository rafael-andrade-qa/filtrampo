// Cadastro. Quem já entrou no app edita o próprio, guardado no banco.
// Quem não entrou vê uma demonstração: tudo fica na memória desta aba e nada é enviado.
import { dados, PrecisaEntrar } from "./dados.js";
import { h, icone } from "./elemento.js";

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
  curriculo: { nome: "Fulano de Tal", titulo: "Analista de QA Pleno", experiencias: [{ empresa: "Empresa Atual" }, { empresa: "Empresa Anterior" }] },
  habilidades: ["Testes de API", "Testes E2E", "Testes manuais", "CI/CD", "Cypress", "Postman", "SQL"].map((nome) => ({ nome, situacao: "atende" })),
};
const POR_PAGINA = 5;

const r = {
  email: "fulano@example.com", senha: "senha-de-exemplo", termos: false,
  curriculo: null, habilidades: [],
  niveis: new Set(["pleno"]), nomes: new Set([...direto, ...contexto]), proprios: [],
  modelos: new Set(["remoto"]), cidade: "", contratos: new Set(["PJ", "CLT"]), pisos: {}, ingles: "nao",
  bloqueio: [], grupos: new Set(), consentimento: false,
};
let passo = 0;
let pagina = 0;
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
function redondo(nome, rotulo, props) {
  return h("button", { type: "button", class: "redondo", "aria-label": rotulo, title: rotulo, ...props }, icone(nome));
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
  const paginas = Math.max(1, Math.ceil(r.bloqueio.length / POR_PAGINA));
  pagina = Math.min(pagina, paginas - 1);
  const virar = (n) => { pagina += n; desenhar(); };
  return [
    h("div", { class: "papel" }, r.bloqueio.length ? r.bloqueio.slice(pagina * POR_PAGINA, (pagina + 1) * POR_PAGINA).map((b) => h("div", { class: "linha lado" },
      h("div", {}, b.nome), redondo("tirar", `Tirar ${b.nome}`, { onclick: () => { r.bloqueio = r.bloqueio.filter((x) => x !== b); desenhar("Nome da empresa"); } })))
      : h("div", { class: "vazio" }, "Nenhuma empresa bloqueada.")),
    paginas > 1 && h("div", { class: "paginas" }, redondo("voltar", "Página anterior", { disabled: pagina === 0, onclick: () => virar(-1) }),
      h("span", { class: "suave" }, `${pagina + 1} de ${paginas}`), redondo("voltar", "Próxima página", { disabled: pagina === paginas - 1, onclick: () => virar(1) })),
    acrescentar("Nome da empresa", (nome) => {
      if (!r.bloqueio.some((b) => igual(b.nome, nome))) r.bloqueio.push({ nome, contem: [nome] });
      pagina = Infinity;
    }),
  ];
}

const PASSOS = [
  { nome: "Conta", icone: "pessoa", titulo: "Crie sua conta",
    corpo: () => [
      campo("E-mail", { type: "email", autocomplete: "off", value: r.email }, (v) => { r.email = v; }),
      campo("Senha", { type: "password", autocomplete: "off", value: r.senha }, (v) => { r.senha = v; }),
      aceite("Aceito os termos de uso e a política de privacidade.", r.termos, (v) => { r.termos = v; }),
    ],
    conferir: () => !/^\S+@\S+\.\S+$/.test(r.email.trim()) ? "Digite um e-mail válido." : r.senha.length < 8 ? "A senha precisa de pelo menos 8 caracteres."
      : !r.termos && "Aceite os termos para continuar.",
    resumo: () => r.email.trim() },

  { nome: "Currículo", icone: "curriculo", titulo: "Seu currículo", ajuda: "Define a nota das vagas. Desmarque o que não estiver certo.",
    corpo: () => r.curriculo ? [
      h("div", { class: "papel corpo" }, h("div", {}, h("div", { class: "forte" }, r.curriculo.nome), h("div", { class: "suave" }, `${r.curriculo.titulo} · ${separar(empresasDoCurriculo())}`))),
      escolha("Habilidades", "checkbox", iguais(r.habilidades.filter((x) => x.situacao !== "falta").map((x) => x.nome)),
        (n) => !r.habilidades.find((x) => x.nome === n).desligada, (n, liga) => {
          const hab = r.habilidades.find((x) => x.nome === n);
          if (liga) delete hab.desligada; else hab.desligada = true;
        }),
      real ? h("p", { class: "suave" }, "A troca do currículo pelo app ainda não está pronta.") : null,
    ] : real ? h("div", { class: "papel vazio" }, "O envio do currículo pelo app ainda não está pronto.") : [
      h("div", { class: "papel corpo" },
        h("div", { class: "suave" }, "Na demonstração, o botão carrega um currículo fictício. Nenhum arquivo seu é lido."),
        h("button", { type: "button", class: "btn cheio", onclick: () => {
          Object.assign(r, structuredClone(EXEMPLO));
          r.bloqueio = empresasDoCurriculo().map((nome) => ({ nome, contem: [nome] }));
          desenhar();
        } }, "Usar currículo de exemplo")),
    ],
    conferir: () => !real && !r.curriculo && "Use o currículo de exemplo para continuar.",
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
const RESUMO = PASSOS.length;
const primeiro = real ? 1 : 0; // a conta já existe

function preencher({ linha, grupos }) {
  r.grupos = new Set(grupos);
  r.consentimento = grupos.length > 0;
  if (!linha) return;
  Object.assign(r, { curriculo: linha.curriculo, habilidades: linha.habilidades, cidade: linha.cidade ?? "", pisos: linha.pisos, ingles: linha.ingles, bloqueio: linha.bloqueio,
    niveis: new Set(linha.niveis), modelos: new Set(linha.modelos), contratos: new Set(linha.contratos), nomes: new Set(linha.termos) });
  r.proprios = linha.termos.filter((t) => !direto.includes(t) && !contexto.includes(t));
}
const paraOBanco = () => ({ cargo, niveis: emOrdem(NIVEIS, r.niveis), termos: [...r.nomes], modelos: emOrdem(MODELOS, r.modelos), cidade: precisaCidade() ? r.cidade.trim() : null,
  contratos: emOrdem(CONTRATOS, r.contratos), pisos: r.pisos, ingles: r.ingles, bloqueio: r.bloqueio, habilidades: r.habilidades });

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
    h("header", {}, h("div", { class: "titulo" }, real && h("a", { class: "redondo", href: "./", "aria-label": "Voltar ao app" }, icone("voltar")), h("h1", { tabindex: "-1" }, real ? "Meu cadastro" : "Tudo certo?"))),
    h("main", {}, h("div", { class: "papel" }, PASSOS.slice(primeiro).map((p, i) => h("div", { class: "linha lado" },
      h("div", { class: "item" }, icone(p.icone), h("div", {}, h("div", { class: "suave" }, p.nome), h("div", {}, p.resumo()))),
      redondo("editar", `Mudar ${p.nome}`, { onclick: () => ir(i + primeiro) })))), erro),
    real ? h("div", { class: "acoes unica" }, h("button", { type: "button", class: "btn cheio grande", onclick: (e) => salvar(e.target) }, "Salvar"))
      : h("div", { class: "acoes" }, h("button", { type: "button", class: "btn neutro grande", onclick: () => ir(RESUMO - 1) }, "Voltar"),
        h("button", { type: "button", class: "btn cheio grande", onclick: () => location.reload() }, "Recomeçar")),
  ];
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
      h("div", { class: "titulo" }, icone(p.icone), h("h1", { tabindex: "-1" }, p.titulo), !real && h("span", { class: "suave" }, `${passo + 1}/${RESUMO}`)),
      p.ajuda && h("p", { class: "suave" }, p.ajuda)),
    h("main", {}, p.corpo(), erro),
    real ? h("div", { class: "acoes unica" }, h("button", { class: "btn cheio grande" }, "Pronto"))
      : h("div", { class: "acoes" }, h("button", { type: "button", class: "btn neutro grande", disabled: passo === 0, onclick: () => ir(passo - 1) }, "Voltar"),
        h("button", { class: "btn cheio grande" }, passo === RESUMO - 1 && !r.grupos.size ? "Pular" : "Continuar")))];
}

function ir(n) { passo = n; pagina = 0; desenhar(); scrollTo(0, 0); app.querySelector("h1").focus({ preventScroll: true }); }

// `foco` devolve o cursor à opção ou ao campo que a pessoa acabou de usar.
function desenhar(foco) {
  app.replaceChildren(...[!real && h("div", { class: "demo" }, "Demonstração: nada é salvo. Não use sua senha real."), ...(passo < RESUMO ? etapa() : resumo())].filter(Boolean));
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
