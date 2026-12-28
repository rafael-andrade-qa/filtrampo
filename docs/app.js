import { dados, PrecisaEntrar } from "./dados.js";
import { h, icone, paginar, quantosCabem, redondo } from "./elemento.js";

const ETAPAS = { aprovada: "Para enviar", enviada: "Enviada", em_analise: "Em análise", entrevista: "Entrevista", proposta: "Proposta", encerrada: "Encerrada", descartada: "Descartada" };
const SITUACOES = { atende: ["feito", "Atende"], parcial: ["parcial", "Parcial"], falta: ["tirar", "Falta"] };
const app = document.getElementById("app");
const est = { tela: "hoje", etapa: null, vagaId: null, historico: [], paginas: {}, cabem: Infinity, medida: null, desmarcadas: new Set(), marcadas: new Set(), d: null, ocupado: false };

const br = (iso, op) => new Intl.DateTimeFormat("pt-BR", op).format(new Date(iso));
const diaHora = (iso) => br(iso, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
const numero = (n) => Number(n).toLocaleString("pt-BR", { minimumFractionDigits: 1 });
const reais = (n) => Number(n).toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
const linkSeguro = (u) => { try { return new URL(u).protocol === "https:" ? u : null; } catch { return null; } };
const nomeEmpresa = (v) => v.empresa || "Empresa não informada";
const linhaMeta = (v) => [nomeEmpresa(v), v.contrato, v.canal].filter(Boolean).join(" · ");
const grave = (v) => v.avisos.find((a) => a.grave);

function ha(iso) {
  const min = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  if (min < 60) return `há ${min} min`;
  return min < 2880 ? `há ${Math.round(min / 60)} h` : `há ${Math.round(min / 1440)} dias`;
}

let relogio;
function avisar(texto, desfazer) {
  const caixa = document.getElementById("aviso");
  clearTimeout(relogio);
  const fechar = () => caixa.replaceChildren();
  caixa.replaceChildren(h("div", {}, h("span", {}, texto),
    desfazer && h("button", { onclick: () => { fechar(); desfazer(); } }, "Desfazer")));
  relogio = setTimeout(fechar, desfazer ? 8000 : 4500);
}

// Uma ação por vez; depois dela, a tela sempre mostra o que está no banco.
async function agir(acao, texto, desfazer) {
  if (est.ocupado) return false;
  est.ocupado = true;
  try {
    await acao();
    est.d = await dados.carregar();
    desenhar();
    if (texto) avisar(texto, desfazer);
    return true;
  } catch (erro) {
    if (erro instanceof PrecisaEntrar) telaEntrar();
    else avisar(navigator.onLine ? erro.message : "Sem internet. Nada foi alterado.");
    return false;
  } finally { est.ocupado = false; }
}
const mudar = (ids, campos, texto, antes) => agir(() => dados.mudar(ids, campos), texto, antes && (() => agir(() => dados.mudar(ids, antes), "Desfeito")));

// Vagas com alerta grave começam desmarcadas.
const selecionada = (v) => est.marcadas.has(v.id) || (!grave(v) && !est.desmarcadas.has(v.id));
function alternar(v) {
  const estava = selecionada(v);
  est.marcadas.delete(v.id); est.desmarcadas.delete(v.id);
  (estava ? est.desmarcadas : est.marcadas).add(v.id);
}
const NOMES = { hoje: "Hoje", pipeline: "Pipeline", vaga: "a vaga" };
const CHAVE_VOLTA = "vagas-qa-volta"; // onde a pessoa estava ao abrir o Cadastro, que é outra página
function ir(tela, vagaId = null) {
  if (tela === est.tela && vagaId === est.vagaId) return;
  est.historico = [...est.historico, { tela: est.tela, vagaId: est.vagaId }].slice(-20);
  Object.assign(est, { tela, vagaId });
  est.paginas.requisitos = 0;
  desenhar(); scrollTo(0, 0);
}
const abrir = (v) => ir("vaga", v.id);
const recuar = () => Object.assign(est, est.historico.pop() ?? { tela: "hoje", vagaId: null });
function voltar() { recuar(); desenhar(); scrollTo(0, 0); }
// Sem tela anterior, como ao abrir o app, não há para onde voltar.
const seta = () => est.historico.length > 0 && redondo("voltar", `Voltar para ${NOMES[est.historico.at(-1).tela]}`, { onclick: voltar });

const emPaginas = (lista, itens, porPagina) => paginar(lista, itens, est.paginas[lista] ?? 0, porPagina, (n, foco) => {
  est.paginas[lista] = n;
  desenhar();
  app.querySelector(`[data-foco="${foco}"]`)?.focus({ preventScroll: true });
});

function enviei(v) {
  mudar([v.id], { status: "enviada", enviada_em: new Date().toISOString() }, "Marcada como enviada", { status: v.status, enviada_em: v.enviada_em ?? null });
}
const botaoAbrir = (v) => { const url = linkSeguro(v.link); return url && redondo("abrir", `Abrir anúncio: ${v.titulo}`, { href: url, target: "_blank", rel: "noopener noreferrer" }); };
const comIcone = (nome, texto, classe = "") => h("span", { class: `com-icone ${classe}` }, icone(nome), h("span", {}, texto));

function telaHoje() {
  const { vagas, perguntas, robo } = est.d;
  const novas = vagas.filter((v) => v.status === "nova").sort((a, b) => b.nota - a.nota);
  const proxima = vagas.filter((v) => v.status === "entrevista" && v.compromisso_em && new Date(v.compromisso_em) > Date.now() - 3600e3)
    .sort((a, b) => a.compromisso_em.localeCompare(b.compromisso_em))[0];
  const prontas = emPaginas("prontas", vagas.filter((v) => v.status === "aprovada"), 3);
  const { fatia, botoes } = emPaginas("novas", novas, est.cabem);
  // Só aprova o que está à vista: nada das outras páginas entra junto.
  const escolhidas = () => fatia.filter(selecionada);
  const rotulo = () => escolhidas().length ? `Aprovar ${plural(escolhidas().length, "vaga", "vagas")}` : "Nenhuma marcada";
  const aprovar = h("button", { class: "btn cheio", disabled: !escolhidas().length, onclick: () => {
    const ids = escolhidas().map((v) => v.id);
    mudar(ids, { status: "aprovada" }, plural(ids.length, "vaga aprovada", "vagas aprovadas"), { status: "nova" });
  } }, rotulo());

  return [
    h("header", {}, seta(),
      h("div", { class: "texto" }, h("h1", {}, "Hoje"), h("div", { class: "suave" },
        dados.exemplo ? "Dados de exemplo" : robo.pausado ? "Robô pausado" : robo.ultima_rodada ? `Última busca ${ha(robo.ultima_rodada)}` : "O robô ainda não rodou")),
      redondo(robo.pausado ? "retomar" : "pausar", robo.pausado ? "Retomar robô" : "Pausar robô",
        { onclick: () => agir(() => dados.pausar(!robo.pausado), robo.pausado ? "Robô retomado" : "Robô pausado") })),
    h("main", {},
      proxima && h("button", { class: "entrevista", onclick: () => abrir(proxima) }, icone("relogio"),
        h("span", { class: "texto" }, h("small", {}, `Entrevista em ${diaHora(proxima.compromisso_em)}`), h("span", { class: "forte" }, `${proxima.titulo} · ${nomeEmpresa(proxima)}`))),
      prontas.fatia.length ? h("section", {},
        h("div", { class: "cabeca" }, h("h2", {}, "Para você enviar"), prontas.botoes),
        h("div", { class: "papel" }, prontas.fatia.map((v) => h("div", { class: "linha acao lado" },
          h("button", { class: "texto", onclick: () => abrir(v) }, h("span", { class: "forte uma" }, v.titulo), h("span", { class: "suave uma" }, linhaMeta(v))),
          botaoAbrir(v), redondo("feito", `Já enviei: ${v.titulo}`, { onclick: () => enviei(v) }))))) : null,
      h("section", {},
        h("h2", {}, novas.length ? `Para aprovar · ${novas.length}` : "Para aprovar"),
        h("div", { class: "papel" }, fatia.length ? fatia.map((v) => {
          const linha = h("div", { "data-lista": "", class: `vaga${selecionada(v) ? "" : " fora"}` },
            h("label", { class: "marca" }, h("input", { type: "checkbox", checked: selecionada(v), "aria-label": `Incluir ${v.titulo}, ${nomeEmpresa(v)}`, onchange: () => {
              alternar(v);
              linha.classList.toggle("fora", !selecionada(v));
              aprovar.textContent = rotulo(); aprovar.disabled = !escolhidas().length;
            } })),
            h("button", { class: "texto", onclick: () => abrir(v) },
              h("span", { class: "lado" }, h("span", { class: "forte uma" }, v.titulo), h("span", { class: "nota" }, `${v.preliminar ? "~" : ""}${numero(v.nota)}`)),
              h("span", { class: "suave uma" }, linhaMeta(v)),
              grave(v) ? comIcone("alerta", grave(v).texto, "alerta") : null));
          return linha;
        }) : h("div", { class: "vazio" }, "Nada esperando sua aprovação.")),
        fatia.length ? h("div", { class: "rodape" }, botoes, aprovar) : null),
      perguntas.length ? pergunta(perguntas[0], perguntas.length) : null),
    menu(),
  ];
}

function pergunta(p, total) {
  const campo = h("input", { class: "campo curto", id: "anos", type: "number", inputmode: "numeric", min: "0", max: "50", placeholder: "Anos" });
  const salvar = () => {
    const anos = Number(campo.value);
    if (campo.value === "" || !Number.isInteger(anos) || anos < 0 || anos > 50) { avisar("Digite um número inteiro de 0 a 50."); campo.focus(); return; }
    agir(() => dados.responder(p.id, anos), "Resposta salva. A nota muda na próxima busca.");
  };
  campo.addEventListener("keydown", (e) => e.key === "Enter" && salvar());
  return h("section", {}, h("h2", {}, total > 1 ? `Falta sua resposta · ${total}` : "Falta sua resposta"),
    h("div", { class: "papel linha acao lado" }, h("label", { class: "texto", for: "anos" }, h("span", {}, `Anos com ${p.habilidade} (ou 0)`), h("span", { class: "suave" }, "Vagas pedem; seu currículo só lista")),
      campo, redondo("feito", "Salvar resposta", { onclick: salvar })));
}

function telaVaga() {
  const v = est.d.vagas.find((x) => x.id === est.vagaId);
  const nova = v.status === "nova";
  const detalhes = [nomeEmpresa(v), v.local, v.contrato, v.salario_max && `até ${reais(v.salario_max)}`, v.canal, v.publicada_em && ha(v.publicada_em)].filter(Boolean).join(" · ");
  const requisitos = emPaginas("requisitos", v.requisitos, est.cabem);
  return [
    h("header", {},
      seta(),
      h("div", { class: "texto" }, h("h1", { class: "vaga-titulo" }, v.titulo), h("div", { class: "suave" }, detalhes)),
      v.nota != null && h("span", { class: "nota maior", "aria-label": `Nota ${numero(v.nota)} de 5${v.preliminar ? ", preliminar" : ""}` }, `${v.preliminar ? "~" : ""}${numero(v.nota)}`),
      botaoAbrir(v)),
    h("main", {},
      v.status === "descartada" ? h("div", { class: "papel corpo" }, comIcone("bloqueio", v.motivo),
        h("button", { class: "btn", onclick: () => mudar([v.id], { status: "aprovada" }, "Vaga recuperada", { status: "descartada" }) }, "Recuperar mesmo assim")) : null,
      v.status === "aprovada" ? h("button", { class: "btn cheio grande", onclick: () => enviei(v) }, icone("feito"), "Já enviei") : null,
      v.avisos.length ? h("div", { class: "papel corpo" }, [...v.avisos].sort((a, b) => Number(b.grave) - Number(a.grave)).map((a) => comIcone(a.grave ? "alerta" : "info", a.texto, a.grave ? "alerta" : ""))) : null,
      v.requisitos.length ? h("section", {}, h("div", { class: "cabeca" }, h("h2", {}, "Requisitos e suas provas"), requisitos.botoes),
        h("div", { class: "papel" }, requisitos.fatia.map((r) => {
          const situacao = SITUACOES[r.situacao] ? r.situacao : "falta", [figura, nome] = SITUACOES[situacao];
          return h("div", { "data-lista": "", class: "requisito" }, h("span", { class: situacao, role: "img", "aria-label": nome, title: nome }, icone(figura)),
            h("span", { class: "forte" }, r.nome, r.desejavel ? h("span", { class: "suave" }, " desejável") : null), h("span", { class: "suave" }, r.prova));
        }))) : null,
      !nova && v.status !== "descartada" ? andamento(v) : null),
    nova ? h("div", { class: "acoes" },
      h("button", { class: "btn neutro grande", onclick: () => decidir(v, "pulada", "Vaga pulada") }, icone("tirar"), "Pular"),
      h("button", { class: "btn cheio grande", onclick: () => decidir(v, "aprovada", "Vaga aprovada") }, icone("feito"), "Aprovar")) : menu(),
  ];
}
function decidir(v, status, texto) { recuar(); mudar([v.id], { status }, texto, { status: "nova" }); }

function andamento(v) {
  const local = v.compromisso_em ? new Date(new Date(v.compromisso_em) - new Date(v.compromisso_em).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "";
  const etapa = h("select", { class: "campo" }, Object.entries(ETAPAS).filter(([k]) => k !== "descartada").map(([k, n]) => h("option", { value: k, selected: k === v.status }, n)));
  const passo = h("input", { class: "campo", maxlength: "200", placeholder: "Próximo passo", "aria-label": "Próximo passo" }); passo.value = v.proximo ?? "";
  const data = h("input", { class: "campo", type: "datetime-local" }); data.value = local;
  return h("section", {}, h("h2", {}, "Andamento"), h("div", { class: "papel corpo" },
    h("div", { class: "dupla" }, h("label", {}, "Etapa", etapa), h("label", {}, "Data e hora", data)),
    passo,
    h("button", { class: "btn", onclick: () => {
      const s = etapa.value, agora = new Date().toISOString();
      mudar([v.id], { status: s, proximo: passo.value.trim() || null, compromisso_em: data.value ? new Date(data.value).toISOString() : null,
        enviada_em: s === "aprovada" ? null : v.enviada_em ?? agora,
        entrevista_em: ["entrevista", "proposta"].includes(s) ? v.entrevista_em ?? agora : v.entrevista_em ?? null }, "Andamento salvo");
    } }, "Salvar andamento")));
}

function telaPipeline() {
  const { vagas } = est.d;
  const conta = (k) => vagas.filter((v) => v.status === k).length;
  est.etapa ??= ["entrevista", "em_analise", "enviada", "aprovada"].find(conta) ?? "enviada";
  const { fatia, botoes } = emPaginas("etapa", vagas.filter((v) => v.status === est.etapa), est.cabem);
  const canais = {};
  for (const v of vagas) if (v.enviada_em) {
    const c = canais[v.canal] ??= { envios: 0, entrevistas: 0 };
    c.envios++; if (v.entrevista_em) c.entrevistas++;
  }
  const descartadas = est.etapa === "descartada";
  const detalhe = (v) => !descartadas && [v.proximo, v.compromisso_em && diaHora(v.compromisso_em)].filter(Boolean).join(" · ");
  return [
    h("header", {}, seta(), h("div", { class: "texto" }, h("h1", {}, "Pipeline"), dados.exemplo ? h("div", { class: "suave" }, "Dados de exemplo") : null),
      dados.exemplo ? null : redondo("sair", "Sair da conta", { onclick: () => { dados.sair(); telaEntrar(); } })),
    h("main", {},
      h("div", { class: "etapas" }, Object.entries(ETAPAS).map(([k, nome]) =>
        h("button", { class: `etapa${conta(k) ? "" : " vazia"}`, "aria-pressed": String(k === est.etapa), "data-foco": k, onclick: () => {
          est.etapa = k; est.paginas.etapa = 0; desenhar(); app.querySelector(`[data-foco="${k}"]`).focus({ preventScroll: true });
        } }, nome, h("b", {}, String(conta(k)))))),
      h("section", {},
        h("div", { class: "papel" }, fatia.length ? fatia.map((v) => h("div", { "data-lista": "", class: "linha" }, h("button", { class: "texto", onclick: () => abrir(v) },
          h("span", { class: "forte uma" }, v.titulo), h("span", { class: "suave uma" }, descartadas ? `${v.motivo} · ${nomeEmpresa(v)}` : linhaMeta(v)),
          detalhe(v) ? h("span", {}, detalhe(v)) : null))) : h("div", { class: "vazio" }, "Nenhuma vaga nesta etapa.")),
        botoes),
      Object.keys(canais).length ? h("section", {}, h("h2", {}, "Entrevistas por canal"),
        h("div", { class: "papel" }, Object.entries(canais).map(([c, n]) => h("div", { class: "linha lado" }, h("span", {}, c), h("strong", {}, `${n.entrevistas} de ${plural(n.envios, "envio", "envios")}`))))) : null),
    menu(),
  ];
}

function menu() {
  const atual = est.tela !== "vaga" ? est.tela : est.historico.findLast((x) => x.tela !== "vaga")?.tela ?? "hoje";
  return h("nav", { "aria-label": "Principal" }, [["hoje", "Hoje"], ["pipeline", "Pipeline"]].map(([t, n]) =>
    h("button", { "aria-current": t === atual ? "page" : null, onclick: () => ir(t) }, icone(t), n)),
    h("a", { href: "cadastro.html", onclick: () => {
      try { sessionStorage.setItem(CHAVE_VOLTA, JSON.stringify({ tela: est.tela, vagaId: est.vagaId, etapa: est.etapa, historico: est.historico })); } catch { /* sem armazenamento, volta para Hoje */ }
    } }, icone("pessoa"), "Cadastro"));
}

function telaEntrar(mensagem) {
  const email = h("input", { class: "campo", type: "email", autocomplete: "username", required: true });
  const senha = h("input", { class: "campo", type: "password", autocomplete: "current-password", required: true });
  const erro = h("div", { class: "alerta", role: "alert" }, mensagem ?? "");
  app.replaceChildren(h("form", { class: "entrar", onsubmit: async (e) => {
    e.preventDefault(); erro.textContent = "";
    try { await dados.entrar(email.value.trim(), senha.value); iniciar(); } catch (x) { erro.textContent = x.message; }
  } }, h("h1", {}, "Candidaturas QA"), h("label", {}, "E-mail", email), h("label", {}, "Senha", senha), erro, h("button", { class: "btn cheio grande" }, "Entrar"), h("a", { href: "privacidade.html" }, "Privacidade")));
}

const mostrar = () => app.replaceChildren(...{ hoje: telaHoje, vaga: telaVaga, pipeline: telaPipeline }[est.tela]().filter(Boolean));

// Mínimo de linhas por página e altura dos botões de página, quando ocupam uma faixa só deles.
const AJUSTE = { hoje: [3, 0], vaga: [4, 0], pipeline: [3, 50] };
function desenhar() {
  if (est.tela === "vaga" && !est.d.vagas.some((v) => v.id === est.vagaId)) recuar();
  const { clientHeight, clientWidth } = document.documentElement;
  const chave = [est.tela, est.vagaId, est.etapa, clientHeight, clientWidth].join();
  if (est.medida?.chave !== chave || est.medida.d !== est.d) {
    est.cabem = Infinity;
    mostrar();
    est.cabem = quantosCabem(app.querySelectorAll("[data-lista]"), ...AJUSTE[est.tela]);
    est.medida = { chave, d: est.d };
  }
  mostrar();
}
let espera;
addEventListener("resize", () => {
  clearTimeout(espera);
  espera = setTimeout(() => { if (app.querySelector("main") && !document.activeElement?.matches("input,select")) desenhar(); }, 150);
});

async function iniciar() {
  try {
    Object.assign(est, JSON.parse(sessionStorage.getItem(CHAVE_VOLTA)));
    sessionStorage.removeItem(CHAVE_VOLTA);
  } catch { /* começa em Hoje */ }
  try { est.d = await dados.carregar(); desenhar(); } catch (erro) {
    if (erro instanceof PrecisaEntrar) return telaEntrar();
    app.replaceChildren(h("div", { class: "entrar" }, h("h1", {}, "Não deu para carregar"), h("p", {}, navigator.onLine ? erro.message : "Você está sem internet."), h("button", { class: "btn cheio grande", onclick: iniciar }, "Tentar de novo")));
  }
}

// Ao voltar para o app, atualiza, a menos que você esteja no meio de uma edição.
document.addEventListener("visibilitychange", async () => {
  if (document.hidden || !est.d || est.ocupado || est.tela === "vaga" || document.activeElement?.matches("input,select")) return;
  try { est.d = await dados.carregar(); desenhar(); } catch (e) { if (e instanceof PrecisaEntrar) telaEntrar(); }
});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
iniciar();
