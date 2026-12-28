import { dados, PrecisaEntrar } from "./dados.js";

const ETAPAS = { aprovada: "Para enviar", enviada: "Enviada", em_analise: "Em análise", entrevista: "Entrevista", proposta: "Proposta", encerrada: "Encerrada", descartada: "Descartada" };
const app = document.getElementById("app");
const est = { tela: "hoje", etapa: null, vagaId: null, volta: "hoje", desmarcadas: new Set(), marcadas: new Set(), d: null, ocupado: false };

// Todo texto entra como nó de texto, nunca como HTML: títulos e descrições vêm da internet.
function h(tag, props = {}, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...filhos.flat().filter((f) => f != null && f !== false));
  return el;
}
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
function abrir(v) { est.volta = est.tela; est.vagaId = v.id; est.tela = "vaga"; desenhar(); scrollTo(0, 0); }
function ir(tela) { est.tela = tela; desenhar(); scrollTo(0, 0); }

function enviei(v) {
  mudar([v.id], { status: "enviada", enviada_em: new Date().toISOString() }, "Marcada como enviada", { status: v.status, enviada_em: v.enviada_em ?? null });
}

function telaHoje() {
  const { vagas, perguntas, robo } = est.d;
  const novas = vagas.filter((v) => v.status === "nova").sort((a, b) => b.nota - a.nota);
  const prontas = vagas.filter((v) => v.status === "aprovada");
  const proxima = vagas.filter((v) => v.status === "entrevista" && v.compromisso_em && new Date(v.compromisso_em) > Date.now() - 3600e3)
    .sort((a, b) => a.compromisso_em.localeCompare(b.compromisso_em))[0];
  const escolhidas = novas.filter(selecionada);
  const rotulo = (n) => n ? `Aprovar ${plural(n, "vaga", "vagas")}` : "Nenhuma vaga marcada";
  const botao = h("button", { class: "btn cheio grande", disabled: !escolhidas.length, onclick: () => {
    const ids = novas.filter(selecionada).map((v) => v.id);
    mudar(ids, { status: "aprovada" }, `${plural(ids.length, "vaga aprovada", "vagas aprovadas")}`, { status: "nova" });
  } }, rotulo(escolhidas.length));

  return [
    h("header", {},
      h("div", {}, h("h1", {}, "Hoje"), h("div", { class: "suave" },
        br(new Date().toISOString(), { day: "numeric", month: "long" }),
        h("br"), dados.exemplo ? "Dados de exemplo" : robo.pausado ? "Robô pausado" : robo.ultima_rodada ? `Última busca ${ha(robo.ultima_rodada)}` : "O robô ainda não rodou")),
      h("button", { class: "btn neutro", onclick: () => agir(() => dados.pausar(!robo.pausado), robo.pausado ? "Robô retomado" : "Robô pausado") }, robo.pausado ? "Retomar robô" : "Pausar robô")),
    h("main", {},
      proxima && h("div", { class: "entrevista" },
        h("div", {}, h("small", {}, `Entrevista em ${diaHora(proxima.compromisso_em)}`), h("div", { class: "forte" }, `${proxima.titulo} · ${nomeEmpresa(proxima)}`)),
        h("button", { class: "btn", onclick: () => abrir(proxima) }, "Abrir")),
      h("section", {},
        h("div", { class: "topo" }, h("h2", {}, "Para aprovar"), novas.length ? h("span", { class: "suave" }, "desmarque o que não quiser") : null),
        h("div", { class: "papel" }, novas.length ? novas.map((v) => {
          const linha = h("div", { class: `vaga${selecionada(v) ? "" : " fora"}` },
            h("label", { class: "marca" }, h("input", { type: "checkbox", checked: selecionada(v), "aria-label": `Incluir ${v.titulo}, ${nomeEmpresa(v)}`, onchange: () => {
              alternar(v);
              linha.classList.toggle("fora", !selecionada(v));
              const n = novas.filter(selecionada).length;
              botao.textContent = rotulo(n); botao.disabled = !n;
            } })),
            h("button", { class: "texto", onclick: () => abrir(v) },
              h("span", { class: "lado" }, h("span", { class: "forte" }, v.titulo), h("span", { class: "nota" }, `${v.preliminar ? "~" : ""}${numero(v.nota)}`)),
              h("span", { class: "suave" }, linhaMeta(v)),
              h("span", { class: grave(v) ? "alerta" : "" }, grave(v)?.texto ?? v.motivo)));
          return linha;
        }) : h("div", { class: "vazio" }, "Nada esperando sua aprovação.")),
        novas.length ? botao : null),
      prontas.length ? h("section", {},
        h("h2", {}, "Para você enviar"),
        h("div", { class: "papel" }, prontas.map((v) => h("div", { class: "linha" },
          h("button", { class: "texto", onclick: () => abrir(v) }, h("span", { class: "forte" }, v.titulo), h("span", { class: "suave" }, linhaMeta(v))),
          h("div", { class: "lado" }, abrirLink(v), h("button", { class: "btn", onclick: () => enviei(v) }, "Já enviei")))))) : null,
      perguntas.length ? h("section", {}, h("h2", {}, "Falta sua resposta"), pergunta(perguntas[0], perguntas.length)) : null),
    menu(),
  ];
}

function abrirLink(v, classe = "btn cheio") {
  const url = linkSeguro(v.link);
  return url && h("a", { class: classe, href: url, target: "_blank", rel: "noopener noreferrer" }, "Abrir vaga");
}

function pergunta(p, total) {
  const campo = h("input", { class: "campo", id: "anos", type: "number", inputmode: "numeric", min: "0", max: "50", placeholder: "Anos" });
  const salvar = () => {
    const anos = Number(campo.value);
    if (campo.value === "" || !Number.isInteger(anos) || anos < 0 || anos > 50) { avisar("Digite um número inteiro de 0 a 50."); campo.focus(); return; }
    agir(() => dados.responder(p.id, anos), "Resposta salva. A nota muda na próxima busca.");
  };
  campo.addEventListener("keydown", (e) => e.key === "Enter" && salvar());
  return h("div", { class: "papel corpo" },
    h("label", { class: "forte", for: "anos" }, `Quantos anos de experiência você tem com ${p.habilidade}?`),
    h("div", { class: "lado" }, campo, h("button", { class: "btn cheio", onclick: salvar }, "Salvar")),
    h("div", { class: "suave" }, total > 1 ? `Use 0 se não tiver. Faltam ${total} respostas.` : "Use 0 se não tiver."));
}

function telaVaga() {
  const v = est.d.vagas.find((x) => x.id === est.vagaId);
  if (!v) { est.tela = "hoje"; return telaHoje(); }
  const nova = v.status === "nova";
  const detalhes = [nomeEmpresa(v), v.local, v.contrato, v.salario_max && `até ${reais(v.salario_max)}`].filter(Boolean).join(" · ");
  return [
    h("header", {}, h("div", {},
      h("button", { class: "voltar", onclick: () => ir(est.volta) }, `‹ ${est.volta === "hoje" ? "Hoje" : "Pipeline"}`),
      h("h1", {}, v.titulo), h("div", { class: "suave" }, detalhes, h("br"), `${v.canal}${v.publicada_em ? ` · ${ha(v.publicada_em)}` : ""}`)),
      v.nota != null && h("div", {}, h("h1", { class: "nota" }, numero(v.nota)), h("div", { class: "suave" }, v.preliminar ? "preliminar" : "de 5"))),
    h("main", {},
      v.status === "descartada" ? h("section", {}, h("h2", {}, "Por que foi descartada"), h("div", { class: "papel corpo" }, v.motivo,
        h("button", { class: "btn", onclick: () => mudar([v.id], { status: "aprovada" }, "Vaga recuperada", { status: "descartada" }) }, "Recuperar mesmo assim"))) : null,
      v.avisos.length ? h("section", {}, h("h2", {}, "Atenção"), h("div", { class: "papel" }, v.avisos.map((a) => h("div", { class: `linha${a.grave ? " alerta" : ""}` }, a.texto)))) : null,
      v.requisitos.length ? h("section", {}, h("h2", {}, "O que pedem e onde você comprova"),
        h("div", { class: "papel" }, v.requisitos.map((r) => h("div", { class: "linha lado" },
          h("div", {}, h("div", { class: "forte" }, r.nome, r.desejavel ? h("span", { class: "suave" }, " desejável") : null), h("div", { class: "suave" }, r.prova)),
          h("span", { class: `selo ${["atende", "parcial"].includes(r.situacao) ? r.situacao : "falta"}` }, { atende: "Atende", parcial: "Parcial" }[r.situacao] ?? "Falta"))))) : null,
      !nova && v.status !== "descartada" ? andamento(v) : null,
      abrirLink(v, "btn grande")),
    nova ? h("div", { class: "acoes" },
      h("button", { class: "btn neutro grande", onclick: () => decidir(v, "pulada", "Vaga pulada") }, "Pular"),
      h("button", { class: "btn cheio grande", onclick: () => decidir(v, "aprovada", "Vaga aprovada") }, "Aprovar")) : menu(),
  ];
}
function decidir(v, status, texto) { est.tela = est.volta; mudar([v.id], { status }, texto, { status: "nova" }); }

function andamento(v) {
  const local = v.compromisso_em ? new Date(new Date(v.compromisso_em) - new Date(v.compromisso_em).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "";
  const etapa = h("select", { class: "campo", id: "etapa" }, Object.entries(ETAPAS).filter(([k]) => k !== "descartada").map(([k, n]) => h("option", { value: k, selected: k === v.status }, n)));
  const passo = h("input", { class: "campo", id: "passo", maxlength: "200" }); passo.value = v.proximo ?? "";
  const data = h("input", { class: "campo", id: "data", type: "datetime-local" }); data.value = local;
  return h("section", {}, h("h2", {}, "Andamento"), h("div", { class: "papel corpo" },
    h("label", { for: "etapa" }, "Etapa"), etapa,
    h("label", { for: "passo" }, "Próximo passo"), passo,
    h("label", { for: "data" }, "Data e hora"), data,
    h("button", { class: "btn cheio", onclick: () => {
      const s = etapa.value, agora = new Date().toISOString();
      mudar([v.id], { status: s, proximo: passo.value.trim() || null, compromisso_em: data.value ? new Date(data.value).toISOString() : null,
        enviada_em: s === "aprovada" ? null : v.enviada_em ?? agora,
        entrevista_em: ["entrevista", "proposta"].includes(s) ? v.entrevista_em ?? agora : v.entrevista_em ?? null }, "Andamento salvo");
    } }, "Salvar")));
}

function telaPipeline() {
  const { vagas } = est.d;
  const conta = (k) => vagas.filter((v) => v.status === k).length;
  est.etapa ??= ["entrevista", "em_analise", "enviada"].find(conta) ?? "enviada";
  const maior = Math.max(1, ...Object.keys(ETAPAS).map(conta));
  const itens = vagas.filter((v) => v.status === est.etapa);
  const canais = {};
  for (const v of vagas) if (v.enviada_em) {
    const c = canais[v.canal] ??= { envios: 0, entrevistas: 0 };
    c.envios++; if (v.entrevista_em) c.entrevistas++;
  }
  return [
    h("header", {}, h("div", {}, h("h1", {}, "Pipeline"), h("div", { class: "suave" }, dados.exemplo ? "Dados de exemplo" : "Todas as suas vagas")),
      dados.exemplo ? null : h("button", { class: "btn neutro", onclick: () => { dados.sair(); telaEntrar(); } }, "Sair")),
    h("main", {},
      h("div", { class: "papel etapas" }, Object.entries(ETAPAS).map(([k, nome]) => {
        const barra = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        barra.setAttribute("aria-hidden", "true");
        const r = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        r.setAttribute("width", `${(conta(k) / maior) * 100}%`); r.setAttribute("height", "12"); r.setAttribute("rx", "3");
        barra.append(r);
        return h("button", { class: "etapa", "aria-pressed": String(k === est.etapa), onclick: () => { est.etapa = k; desenhar(); } }, h("span", {}, nome), barra, h("b", {}, String(conta(k))));
      })),
      h("section", {}, h("h2", {}, ETAPAS[est.etapa]),
        h("div", { class: "papel" }, itens.length ? itens.map((v) => h("div", { class: "linha" }, h("button", { class: "texto", onclick: () => abrir(v) },
          h("span", { class: "forte" }, v.titulo), h("span", { class: "suave" }, linhaMeta(v)),
          est.etapa === "descartada" ? h("span", {}, v.motivo) : (v.proximo || v.compromisso_em) ? h("span", {}, [v.proximo, v.compromisso_em && diaHora(v.compromisso_em)].filter(Boolean).join(" · ")) : null))) : h("div", { class: "vazio" }, "Nenhuma vaga nesta etapa."))),
      Object.keys(canais).length ? h("section", {}, h("h2", {}, "Entrevistas por canal"),
        h("div", { class: "papel" }, Object.entries(canais).map(([c, n]) => h("div", { class: "linha lado" }, h("span", {}, c), h("strong", {}, `${n.entrevistas} de ${plural(n.envios, "envio", "envios")}`))))) : null),
    menu(),
  ];
}

function menu() {
  const atual = est.tela === "vaga" ? est.volta : est.tela;
  return h("nav", { "aria-label": "Principal" }, [["hoje", "Hoje"], ["pipeline", "Pipeline"]].map(([t, n]) =>
    h("button", { "aria-current": t === atual ? "page" : null, onclick: () => ir(t) }, n)));
}

function telaEntrar(mensagem) {
  const email = h("input", { class: "campo", type: "email", autocomplete: "username", required: true });
  const senha = h("input", { class: "campo", type: "password", autocomplete: "current-password", required: true });
  const erro = h("div", { class: "alerta", role: "alert" }, mensagem ?? "");
  app.replaceChildren(h("form", { class: "entrar", onsubmit: async (e) => {
    e.preventDefault(); erro.textContent = "";
    try { await dados.entrar(email.value.trim(), senha.value); iniciar(); } catch (x) { erro.textContent = x.message; }
  } }, h("h1", {}, "Candidaturas QA"), h("label", {}, "E-mail", email), h("label", {}, "Senha", senha), erro, h("button", { class: "btn cheio grande" }, "Entrar")));
}

function desenhar() {
  app.replaceChildren(...{ hoje: telaHoje, vaga: telaVaga, pipeline: telaPipeline }[est.tela]().filter(Boolean));
}

async function iniciar() {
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
