import { resumirAnuncio } from "./anuncio.js";
import { confiavel, dados, duvidasDe, grave, PrecisaEntrar } from "./dados.js";
import { abrirFolha, avisar, fecharFolha, h, icone, menu, paginar, porta, quantosCabem, redesenharFolha, redondo, simbolo } from "./elemento.js";
import { contar, VISOES } from "./metricas.js";

const ETAPAS = { aprovada: "Para enviar", enviada: "Enviada", em_analise: "Em análise", entrevista: "Entrevista", proposta: "Proposta", encerrada: "Encerrada", descartada: "Descartada" };
const SITUACOES = { atende: ["feito", "Atende"], parcial: ["parcial", "Parcial"], falta: ["tirar", "Falta"] };
const app = document.getElementById("app");
// aba é a tela principal em uso; tela só difere dela com uma vaga aberta.
const est = { tela: "hoje", aba: "hoje", etapa: null, visao: "site", vagaId: null, paginas: {}, cabem: Infinity, medida: null, desmarcadas: new Set(), marcadas: new Set(), d: null, ocupado: false };

// O que a lista mostra. "Avisos" são só os sérios (empresa bloqueada citada, modelo não informado): quase toda vaga omite o salário.
const PADRAO = { nota: 3, avisos: false, descartadas: false, contrato: "", modelo: "", pais: "", origem: "" };
const CHAVE_FILTRO = "vagas-qa-filtro";
est.filtro = { ...PADRAO };
try {
  const salvo = JSON.parse(localStorage.getItem(CHAVE_FILTRO));
  if (salvo) est.filtro = { nota: [0, 3, 4].includes(salvo.nota) ? salvo.nota : 3, avisos: salvo.avisos === true, descartadas: salvo.descartadas === true,
    ...Object.fromEntries(["contrato", "modelo", "pais", "origem"].map((k) => [k, typeof salvo[k] === "string" ? salvo[k] : ""])) };
} catch { /* sem armazenamento: vale o padrão */ }
const noPadrao = () => Object.keys(PADRAO).every((k) => est.filtro[k] === PADRAO[k]);
const notaBaixa = (v) => v.status === "descartada" && /^Nota /.test(v.motivo ?? "");
// Empresa bloqueada e vaga repetida nunca entram na lista, com filtro nenhum.
const listavel = (v) => v.status === "nova" || (v.status === "descartada" && !/^(Empresa bloqueada|Parece a mesma vaga)/.test(v.motivo ?? ""));
const paisDe = (v) => v.internacional ? "fora" : "brasil";
const combina = (v, f = est.filtro) => (!f.contrato || (v.contrato ?? "").split("/").includes(f.contrato)) && (!f.modelo || v.modalidade === f.modelo)
  && (!f.pais || paisDe(v) === f.pais) && (!f.origem || v.canal === f.origem);
function passa(v) {
  if (!combina(v)) return false;
  if (v.status === "descartada" && !notaBaixa(v)) return est.filtro.descartadas;
  return (v.nota ?? 0) >= est.filtro.nota && (est.filtro.avisos || !grave(v));
}
function filtrar(campos, foco) {
  Object.assign(est.filtro, campos);
  try { localStorage.setItem(CHAVE_FILTRO, JSON.stringify(est.filtro)); } catch { /* vale só agora */ }
  est.paginas.novas = 0;
  desenhar();
  redesenharFolha();
  document.querySelector(`[data-foco="${foco}"]`)?.focus({ preventScroll: true });
}

const br = (iso, op) => new Intl.DateTimeFormat("pt-BR", op).format(new Date(iso));
const diaHora = (iso) => br(iso, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
const numero = (n) => Number(n).toLocaleString("pt-BR", { minimumFractionDigits: 1 });
const reais = (n) => Number(n).toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
const linkSeguro = (u) => { try { return new URL(u).protocol === "https:" ? u : null; } catch { return null; } };
const nomeEmpresa = (v) => v.empresa || "Empresa não informada";
const linhaMeta = (v) => [nomeEmpresa(v), v.contrato, v.canal].filter(Boolean).join(" · ");

function ha(iso) {
  const min = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  if (min < 60) return `há ${min} min`;
  return min < 2880 ? `há ${Math.round(min / 60)} h` : `há ${Math.round(min / 1440)} dias`;
}

// O que a pessoa digita é salvo sozinho, pouco depois da última tecla ou ao sair da tela.
let pendente = null;
let fila = Promise.resolve(); // gravações que não redesenham a tela
function esquecer() { clearTimeout(pendente?.timer); pendente = null; }
function adiar(salvar, ms = 1000) { esquecer(); pendente = { salvar, timer: setTimeout(liberar, ms) }; }
function liberar() { const p = pendente; esquecer(); p?.salvar(); }

// Uma ação por vez; depois dela, a tela sempre mostra o que está no banco.
async function agir(acao, texto, desfazer) {
  if (est.ocupado) return false;
  est.ocupado = true;
  try {
    await fila;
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

// Só a vaga confiável começa marcada. As outras aparecem desmarcadas, com o motivo.
const selecionada = (v) => est.marcadas.has(v.id) || (confiavel(v) && !est.desmarcadas.has(v.id));
function alternar(v) {
  const estava = selecionada(v);
  est.marcadas.delete(v.id); est.desmarcadas.delete(v.id);
  (estava ? est.desmarcadas : est.marcadas).add(v.id);
}
const NOMES = { hoje: "Vagas", pipeline: "Candidaturas" };
function ir(tela, vagaId = null) {
  liberar();
  Object.assign(est, { tela, vagaId, aba: tela in NOMES ? tela : est.aba });
  est.paginas.requisitos = 0;
  desenhar(); scrollTo(0, 0);
}
const abrir = (v) => ir("vaga", v.id);
const recuar = () => Object.assign(est, { tela: est.aba, vagaId: null });
// O Perfil é outra página: o próprio link leva até lá.
const barra = () => menu(est.aba, (aba) => aba !== "pessoa" && (ir(aba), true), est.semCurriculo || est.d.falta || est.d.perguntas.length > 0);

const emPaginas = (lista, itens, porPagina) => paginar(lista, itens, est.paginas[lista] ?? 0, porPagina, (n, foco) => {
  est.paginas[lista] = n;
  desenhar();
  app.querySelector(`[data-foco="${foco}"]`)?.focus({ preventScroll: true });
});

function enviei(v) {
  mudar([v.id], { status: "enviada", enviada_em: new Date().toISOString() }, "Marcada como enviada", { status: v.status, enviada_em: v.enviada_em ?? null });
}
// O pedido de candidatura: o app só pede; quem abre a vaga e preenche é o computador da busca, e quem envia é a pessoa.
const NA_JANELA = ["preenchendo", "abrir", "conferir"];
const andando = (c) => ["pedida", "muse"].includes(c?.situacao) || NA_JANELA.includes(c?.situacao);
const pedidoDe = (v) => v.status === "aprovada" ? est.d.candidaturas.find((c) => c.vaga_id === v.id) : null;
const RESUMO = { pedida: "Esperando o computador", preenchendo: "Preenchendo", abrir: "Aberta no computador", conferir: "Falta enviar no computador", muse: "Esperando o Muse" };
// Do Muse, a primeira frase do recado já é o resumo.
const resumoDoPedido = (c) => c && (c.situacao === "muse" && c.recado?.split(".")[0] || (RESUMO[c.situacao] ?? "Não foi enviada"));
function textoDoPedido(c) {
  if (c.situacao === "pedida") return est.d.candidaturas.some((x) => NA_JANELA.includes(x.situacao)) ? "Na fila. Há outra vaga aberta no computador."
    : Date.now() - Date.parse(c.pedida_em) > 60e3 ? "Esperando o computador. Confira se ele está ligado, com a busca aberta." : "Abrindo no computador...";
  // respondidas, o recado antigo ainda pede resposta até o computador atualizar
  if (c.situacao === "muse" && /^O Muse tem/.test(c.recado ?? "") && !duvidasDe(est.d.duvidas, c.vaga_id).length) return "Respostas enviadas. O Muse continua daqui a pouco.";
  if (c.situacao === "muse") return c.recado || "Esperando o Muse. A vaga já está na fila dele.";
  if (c.situacao === "preenchendo") return "Preenchendo no computador...";
  if (c.situacao === "abrir") return c.recado || "Aberta no computador. Vá até o formulário, que eu preencho.";
  if (c.situacao === "conferir") return c.faltam ? `Preenchida. ${c.faltam === 1 ? "Falta 1 resposta" : `Faltam ${c.faltam} respostas`}: complete e envie no computador.` : "Preenchida. Confira e envie no computador.";
  return c.recado || "Não deu certo. Tente de novo.";
}
function candidatar(v) {
  agir(async () => {
    if (v.status !== "aprovada") await dados.mudar([v.id], { status: "aprovada" });
    await dados.pedirCandidatura(v.id);
  }, "Pedido enviado ao computador");
}
// O que o Muse não soube responder. O botão envia tudo de uma vez, para ele não continuar pela metade.
function responderAoMuse(v) {
  const duvidas = duvidasDe(est.d.duvidas, v.id), ditas = new Map();
  const campos = duvidas.map((d) => {
    const anotar = (texto) => ditas.set(d.chave, texto.trim());
    // uma opção só é a resposta do Muse, para confirmar ou mudar
    const sugestao = d.opcoes.length === 1 ? d.opcoes[0] : "", opcoes = sugestao ? [] : d.opcoes;
    const campo = opcoes.length ? null : h(d.tipo === "longo" || sugestao.length > 40 ? "textarea" : "input", { class: "campo", type: d.tipo === "longo" || sugestao.length > 40 ? null : "text", inputmode: d.tipo === "numero" ? "numeric" : null, maxlength: "1500", autocomplete: "off", "aria-label": d.pergunta, oninput: (e) => anotar(e.target.value) });
    if (sugestao) { campo.value = sugestao; anotar(sugestao); }
    return h("div", { class: "duvida" }, h("div", { class: "forte" }, d.pergunta), opcoes.length
      ? h("div", { class: "opcoes", role: "radiogroup", "aria-label": d.pergunta }, opcoes.map((o) => h("label", { class: "opcao" }, h("input", { type: "radio", name: d.chave, onchange: () => anotar(o) }), o)))
      : campo, sugestao ? h("span", { class: "suave" }, "O Muse escreveu isto. Mude se precisar.") : null);
  });
  abrirFolha("Perguntas do Muse", () => [...campos,
    h("div", { class: "suave" }, "Fica em Respostas prontas para as próximas vagas. Em branco, ele decide."),
    h("button", { type: "button", class: "btn cheio grande", onclick: () => {
      fecharFolha();
      agir(() => dados.responderDuvidas(duvidas.map((d) => ({ chave: d.chave, resposta: ditas.get(d.chave) || null }))), "Respostas enviadas ao Muse");
    } }, "Enviar respostas")]);
}
// O que foi respondido em nome da pessoa: serve para conferir e para reler antes da entrevista.
const DE = { perfil: "Do seu perfil", voce: "Resposta sua", muse: "Escrita pelo Muse", site: "Já estava no site" };
function verResumo(v) {
  let r, falhou = "", aba = "respostas", pagina = 0;
  const trocar = (campos) => { ({ aba = aba, pagina = 0 } = campos); redesenharFolha(); };
  const abas = () => [["respostas", "Respostas", r.respostas.length], ["curriculo", "Currículo", r.curriculo?.mudancas.length ?? 0]].map(([k, nome, n]) =>
    h("button", { type: "button", class: "etapa", "aria-pressed": String(k === aba), onclick: () => trocar({ aba: k }) }, nome, h("b", {}, String(n))));
  const corpo = () => {
    if (falhou) return h("div", { class: "alerta" }, falhou);
    if (r === undefined) return h("div", { class: "suave", role: "status" }, "Abrindo...");
    if (!r) return h("div", { class: "suave" }, "Ainda não há resumo desta candidatura.");
    const itens = aba === "respostas" ? r.respostas : r.curriculo?.mudancas ?? [];
    const { fatia, botoes } = paginar("resumo", itens, pagina, aba === "respostas" ? 4 : 2, (n) => trocar({ pagina: n }));
    return [
      h("div", { class: "suave" }, [v.enviada_em ? `Enviada em ${diaHora(v.enviada_em)}` : "Ainda não enviada", r.site].filter(Boolean).join(" · ")),
      r.faltam.length ? comIcone("alerta", `Sem resposta: ${r.faltam.join("; ")}`, "alerta") : null,
      h("div", { class: "etapas" }, abas()),
      aba === "curriculo" ? h("div", { class: "suave" }, r.curriculo ? `Trechos escritos para esta vaga. Nota ATS: ${r.curriculo.antes} antes, ${r.curriculo.depois} depois.` : "Foi o seu currículo, sem trechos novos.") : null,
      fatia.map((x) => aba === "respostas"
        ? h("div", { class: "resposta" }, h("span", { class: "suave" }, x.pergunta), h("span", { class: "forte" }, x.resposta || "Respondida por você, sem guardar aqui"),
          x.conferir ? comIcone("alerta", `Confira: ${x.conferir}`, "alerta") : h("small", { class: "suave" }, DE[x.de] ?? DE.perfil))
        : h("div", { class: "resposta" }, h("span", { class: "forte" }, x.depois), h("span", { class: "suave" }, `Antes: ${x.antes}`))),
      botoes ? h("div", { class: "centro" }, botoes) : null];
  };
  abrirFolha("Resumo da candidatura", corpo);
  dados.resumo(v.id).then((x) => { r = x; }, (e) => { falhou = navigator.onLine ? "Não deu para abrir o resumo. Tente de novo." : "Sem internet. O resumo não abriu."; if (e instanceof PrecisaEntrar) telaEntrar(); }).finally(redesenharFolha);
}
const botaoResumo = (v) => {
  const c = est.d.candidaturas.find((x) => x.vaga_id === v.id);
  return c && c.situacao !== "pedida" ? h("button", { type: "button", class: "btn neutro", "aria-haspopup": "dialog", "data-foco": "resumo", onclick: () => verResumo(v) }, icone("conversa"), "Ver o que foi respondido") : null;
};

// O anúncio sem a propaganda (docs/anuncio.js). Uma parte por vez, para não esticar a tela.
const PARTES = { faz: "O que você faz", pede: "O que pedem", extra: "Conta pontos", oferece: "O que oferecem", condicoes: "Condições" };
function blocoAnuncio(v) {
  const partes = resumirAnuncio(v.descricao), tem = Object.keys(PARTES).filter((k) => partes[k].length);
  if (!tem.length) return v.status === "descartada" ? null : h("section", {}, h("div", { class: "cabeca" }, h("h2", {}, "A vaga")),
    h("div", { class: "papel corpo suave" }, v.descricao ? "Este anúncio não separa tarefas e requisitos. Leia no site." : "O site não enviou o texto do anúncio. Leia no site."));
  const parte = tem.includes(est.parte) ? est.parte : tem[0];
  const { fatia, botoes } = emPaginas("anuncio", partes[parte], 5);
  return h("section", {}, h("div", { class: "cabeca" }, h("h2", {}, "A vaga"), botoes),
    h("div", { class: "etapas" }, tem.map((k) => h("button", { type: "button", class: "etapa", "aria-pressed": String(k === parte), "data-foco": `parte-${k}`, onclick: () => {
      est.parte = k; est.paginas.anuncio = 0; desenhar(); app.querySelector(`[data-foco="parte-${k}"]`)?.focus({ preventScroll: true });
    } }, PARTES[k]))),
    h("ul", { class: "papel topicos" }, fatia.map((t) => h("li", {}, t))));
}

function blocoCandidatar(v) {
  const c = pedidoDe(v), segue = andando(c), duvidas = c?.situacao === "muse" ? duvidasDe(est.d.duvidas, v.id) : [];
  return h("div", { class: "papel corpo" },
    c ? h("div", { role: "status" }, comIcone(segue ? c.situacao === "conferir" ? "editar" : "relogio" : "alerta", textoDoPedido(c), segue ? "" : "alerta")) : null,
    duvidas.length ? h("button", { type: "button", class: "btn cheio grande", "aria-haspopup": "dialog", onclick: () => responderAoMuse(v) }, icone("editar"), `Responder ${plural(duvidas.length, "pergunta", "perguntas")}`) : null,
    h("div", { class: "par" },
      h("button", { type: "button", class: "btn neutro grande", onclick: () => enviei(v) }, icone("feito"), "Já enviei"),
      !segue ? h("button", { type: "button", class: "btn cheio grande", onclick: () => candidatar(v) }, icone("enviar"), c ? "Tentar de novo" : "Candidatar")
        : ["pedida", "muse"].includes(c.situacao) ? h("button", { type: "button", class: "btn neutro grande", onclick: () => agir(() => dados.cancelarCandidatura(v.id), "Pedido cancelado") }, icone("tirar"), "Cancelar") : null),
    c && botaoResumo(v),
    segue ? null : h("button", { type: "button", class: "simples", onclick: () => { recuar(); mudar([v.id], { status: "pulada" }, "Vaga retirada", { status: "aprovada" }); } }, "Desistir desta vaga"));
}
// Enquanto há pedido em andamento, a tela segue a situação sozinha, menos no meio de uma edição.
const editando = () => Boolean(pendente || document.querySelector("dialog[open]") || document.activeElement?.matches("input:not([type=checkbox]),select"));
let vigia;
function acompanhar() {
  clearTimeout(vigia);
  const pedidos = () => est.d.vagas.map(pedidoDe).filter(Boolean);
  const vivos = pedidos().filter(andando);
  if (!vivos.length) return;
  const mostrado = () => JSON.stringify(pedidos().map(textoDoPedido));
  const antes = mostrado(), d = est.d;
  vigia = setTimeout(async () => {
    try {
      if (!document.hidden && !est.ocupado && !editando()) {
        const agora = await dados.candidaturas();
        const enviada = agora.some((c) => c.situacao === "enviada" && vivos.some((x) => x.vaga_id === c.vaga_id));
        // recado novo do Muse pode trazer pergunta nova
        const recados = (lista) => lista.filter((c) => c.situacao === "muse").map((c) => c.vaga_id + c.recado).sort().join();
        const novo = enviada || recados(agora) !== recados(d.candidaturas) ? await dados.carregar() : { ...d, candidaturas: agora };
        if (est.d === d && !est.ocupado && !editando()) { // nada mudou por aqui enquanto a resposta vinha
          est.d = novo;
          if (enviada) avisar("Candidatura enviada");
          if (enviada || mostrado() !== antes) { desenhar(); return; }
        }
      }
    } catch (e) { if (e instanceof PrecisaEntrar) { telaEntrar(); return; } /* sem conexão: tenta na próxima */ }
    acompanhar();
  }, vivos.some((c) => c.situacao !== "conferir" && c.situacao !== "abrir") ? 4000 : 10000);
}
const botaoAbrir = (v) => { const url = linkSeguro(v.link); return url && redondo("abrir", `Abrir anúncio: ${v.titulo}`, { href: url, target: "_blank", rel: "noopener noreferrer" }); };
const comIcone = (nome, texto, classe = "") => h("span", { class: `com-icone ${classe}` }, icone(nome), h("span", {}, texto));

// Conteúdo do pop-up do filtro. Só oferece o que existe na lista.
const foraDoFiltro = (lista) => lista.filter((v) => !passa(v) && (v.status === "nova" || notaBaixa(v)));
const MODELOS = { remoto: "Remoto", hibrido: "Híbrido", presencial: "Presencial" };
function opcoesDoFiltro() {
  const f = est.filtro, lista = est.d.vagas.filter(listavel), mostradas = lista.filter(passa).length, fora = foraDoFiltro(lista).length;
  const opcao = (foco, nome, ligada, campos) => h("button", { type: "button", class: "etapa", "aria-pressed": String(ligada), "data-foco": foco, onclick: () => filtrar(campos, foco) }, nome);
  const grupo = (nome, botoes) => [h("span", {}, nome), h("div", { class: "etapas", role: "group", "aria-label": nome }, botoes)];
  // com um valor só na lista, não há o que filtrar
  const valores = (nome, chave, achados, nomes = {}) => {
    const itens = [...new Set([...achados, f[chave]])].filter(Boolean).sort();
    return itens.length > 1 || f[chave] ? grupo(nome, ["", ...itens].map((v) => opcao(`f-${chave}-${v}`, v ? nomes[v] ?? v : "Todos", f[chave] === v, { [chave]: v }))) : null;
  };
  return [h("div", { class: "filtros" },
    grupo("Nota", [[0, "Todas"], [3, "3+"], [4, "4+"]].map(([n, nome]) => opcao(`f-nota-${n}`, nome, f.nota === n, { nota: n }))),
    grupo("Incluir", [opcao("f-avisos", "Com avisos", f.avisos, { avisos: !f.avisos }), opcao("f-descartadas", "Descartadas", f.descartadas, { descartadas: !f.descartadas })]),
    valores("Contrato", "contrato", lista.flatMap((v) => (v.contrato ?? "").split("/"))),
    valores("Modelo", "modelo", lista.map((v) => v.modalidade), MODELOS),
    valores("Onde", "pais", lista.map(paisDe), { brasil: "Brasil", fora: "Fora" }),
    valores("Site", "origem", lista.map((v) => v.canal))),
  fora ? h("div", { class: "suave" }, plural(fora, "vaga fica de fora.", "vagas ficam de fora.")) : null,
  h("div", { class: `acoes${noPadrao() ? " unica" : ""}` }, noPadrao() ? null : h("button", { type: "button", class: "btn neutro grande", onclick: () => filtrar(PADRAO, "f-nota-3") }, "Padrão"),
    h("button", { type: "button", class: "btn cheio grande", onclick: fecharFolha }, mostradas ? `Ver ${plural(mostradas, "vaga", "vagas")}` : "Fechar"))];
}

// Cada vaga volta ao estado em que estava: a lista pode misturar novas e descartadas.
function aprovarVarias(escolhidas) {
  const ids = (status) => escolhidas.filter((v) => v.status === status).map((v) => v.id);
  const novas = ids("nova"), descartadas = ids("descartada");
  agir(() => dados.mudar([...novas, ...descartadas], { status: "aprovada" }), plural(escolhidas.length, "vaga aprovada", "vagas aprovadas"), () => agir(async () => {
    if (novas.length) await dados.mudar(novas, { status: "nova" });
    if (descartadas.length) await dados.mudar(descartadas, { status: "descartada" });
  }, "Desfeito"));
}

function telaHoje() {
  const { vagas, robo } = est.d;
  const listaveis = vagas.filter(listavel);
  // Com a mesma nota, vem antes a vaga que já abre no formulário da empresa.
  const novas = listaveis.filter(passa).sort((a, b) => (b.nota ?? -1) - (a.nota ?? -1) || (b.canal === "Site da empresa") - (a.canal === "Site da empresa"));
  const fora = foraDoFiltro(listaveis).length;
  const proxima = vagas.filter((v) => v.status === "entrevista" && v.compromisso_em && new Date(v.compromisso_em) > Date.now() - 3600e3)
    .sort((a, b) => a.compromisso_em.localeCompare(b.compromisso_em))[0];
  const prontas = emPaginas("prontas", vagas.filter((v) => v.status === "aprovada"), 3);
  const { fatia, botoes } = emPaginas("novas", novas, est.cabem);
  // Só aprova o que está à vista: nada das outras páginas entra junto.
  const escolhidas = () => fatia.filter(selecionada);
  const rotulo = () => escolhidas().length ? `Aprovar ${plural(escolhidas().length, "vaga", "vagas")}` : "Nenhuma marcada";
  const aprovar = h("button", { class: "btn cheio", disabled: !escolhidas().length, onclick: () => aprovarVarias(escolhidas()) }, rotulo());

  return [
    h("header", {}, simbolo(),
      h("div", { class: "texto" }, h("h1", {}, "Vagas"), h("div", { class: "suave" },
        dados.exemplo ? "Dados de exemplo" : robo.pausado ? "Busca pausada" : robo.ultima_rodada ? `Última busca ${ha(robo.ultima_rodada)}` : "Nenhuma busca ainda")),
      redondo(robo.pausado ? "retomar" : "pausar", robo.pausado ? "Retomar busca" : "Pausar busca",
        { onclick: () => agir(() => dados.pausar(!robo.pausado), robo.pausado ? "Busca retomada" : "Busca pausada") })),
    h("main", {},
      proxima && h("button", { class: "entrevista", onclick: () => abrir(proxima) }, icone("relogio"),
        h("span", { class: "texto" }, h("small", {}, `Entrevista em ${diaHora(proxima.compromisso_em)}`), h("span", { class: "forte" }, `${proxima.titulo} · ${nomeEmpresa(proxima)}`))),
      prontas.fatia.length ? h("section", {},
        h("div", { class: "cabeca" }, h("h2", {}, "Para você enviar"), prontas.botoes),
        h("div", { class: "papel" }, prontas.fatia.map((v) => h("div", { class: "linha acao lado" },
          h("button", { class: "texto", onclick: () => abrir(v) }, h("span", { class: "forte uma" }, v.titulo), h("span", { class: "suave uma" }, [resumoDoPedido(pedidoDe(v)), linhaMeta(v)].filter(Boolean).join(" · "))),
          botaoAbrir(v), redondo("feito", `Já enviei: ${v.titulo}`, { onclick: () => enviei(v) }))))) : null,
      // Página completa ocupa a altura toda: o que sobra se divide entre as linhas. A última, mais curta, não estica.
      h("section", { class: fatia.length === est.cabem ? "cheia" : null },
        h("div", { class: "cabeca lado" }, h("h2", {}, novas.length ? `Para aprovar · ${novas.length}` : "Para aprovar"), redondo("filtro", noPadrao() ? "Filtrar vagas" : "Filtrar vagas, filtro alterado",
          { class: `redondo filtro${noPadrao() ? "" : " mudou"}`, "aria-haspopup": "dialog", "data-foco": "filtro", onclick: () => abrirFolha("Filtrar vagas", opcoesDoFiltro) })),
        h("div", { class: "papel" }, fatia.length ? fatia.map((v) => {
          const linha = h("div", { "data-lista": "", class: `vaga${selecionada(v) ? "" : " fora"}` },
            h("label", { class: "marca" }, h("input", { type: "checkbox", checked: selecionada(v), "aria-label": `Incluir ${v.titulo}, ${nomeEmpresa(v)}`, onchange: () => {
              alternar(v);
              linha.classList.toggle("fora", !selecionada(v));
              aprovar.textContent = rotulo(); aprovar.disabled = !escolhidas().length;
            } })),
            h("button", { class: "texto", onclick: () => abrir(v) },
              h("span", { class: "lado" }, h("span", { class: "forte uma" }, v.titulo), v.nota == null ? null : h("span", { class: "nota" }, `${v.preliminar ? "~" : ""}${numero(v.nota)}`)),
              h("span", { class: "suave uma" }, linhaMeta(v)),
              v.status === "descartada" ? comIcone("bloqueio", v.motivo, "suave") : grave(v) ? comIcone("alerta", grave(v).texto, "alerta")
                : confiavel(v) ? null : h("span", { class: "suave uma" }, v.preliminar ? "Nota preliminar: leia o anúncio" : v.motivo)));
          return linha;
        }) : h("div", { class: "vazio" }, fora ? `Nada neste filtro. ${plural(fora, "vaga ficou", "vagas ficaram")} de fora.` : "Tudo em dia. As próximas vagas aparecem aqui.")),
        fatia.length ? h("div", { class: "rodape" }, botoes, aprovar) : null)),
    barra(),
  ];
}

function telaVaga() {
  const v = est.d.vagas.find((x) => x.id === est.vagaId);
  const nova = v.status === "nova";
  const detalhes = [nomeEmpresa(v), v.local, v.contrato, v.salario_max && `até ${reais(v.salario_max)}`, v.canal, v.publicada_em && ha(v.publicada_em)].filter(Boolean).join(" · ");
  const requisitos = emPaginas("requisitos", v.requisitos, est.cabem);
  return [
    h("header", {},
      redondo("voltar", `Voltar para ${NOMES[est.aba]}`, { onclick: () => ir(est.aba) }),
      h("div", { class: "texto" }, h("h1", { class: "vaga-titulo" }, v.titulo), h("div", { class: "suave" }, detalhes)),
      v.nota != null && h("span", { class: "nota maior", "aria-label": `Nota ${numero(v.nota)} de 5${v.preliminar ? ", preliminar" : ""}` }, `${v.preliminar ? "~" : ""}${numero(v.nota)}`),
      botaoAbrir(v)),
    h("main", {},
      v.status === "descartada" ? h("div", { class: "papel corpo" }, comIcone("bloqueio", v.motivo),
        h("button", { class: "btn", onclick: () => mudar([v.id], { status: "aprovada" }, "Vaga recuperada", { status: "descartada" }) }, "Recuperar mesmo assim")) : null,
      v.status === "aprovada" ? blocoCandidatar(v) : null,
      v.avisos.length ? h("div", { class: "papel corpo" }, [...v.avisos].sort((a, b) => Number(b.grave) - Number(a.grave)).map((a) => comIcone(a.grave ? "alerta" : "info", a.texto, a.grave ? "alerta" : ""))) : null,
      !nova && !["descartada", "aprovada"].includes(v.status) ? andamento(v) : null,
      blocoAnuncio(v),
      v.requisitos.length ? h("section", {}, h("div", { class: "cabeca" }, h("h2", {}, "Seu currículo e a vaga"), requisitos.botoes),
        h("div", { class: "papel" }, requisitos.fatia.map((r) => {
          const situacao = SITUACOES[r.situacao] ? r.situacao : "falta", [figura, nome] = SITUACOES[situacao];
          return h("div", { "data-lista": "", class: "requisito" }, h("span", { class: situacao, role: "img", "aria-label": nome, title: nome }, icone(figura)),
            h("span", { class: "forte" }, r.nome, r.desejavel ? h("span", { class: "suave" }, " desejável") : null), h("span", { class: "suave" }, r.prova));
        }))) : null),
    nova ? h("div", { class: "acoes tres" },
      h("button", { class: "btn neutro grande", onclick: () => decidir(v, "pulada", "Vaga pulada") }, icone("tirar"), "Pular"),
      h("button", { class: "btn neutro grande", onclick: () => decidir(v, "aprovada", "Vaga aprovada") }, icone("feito"), "Aprovar"),
      h("button", { class: "btn cheio grande", onclick: () => candidatar(v) }, icone("enviar"), "Candidatar")) : barra(),
  ];
}
// Abre o Google Agenda já preenchido; quem salva é a pessoa. Nada vai para o Google antes do toque.
export function enderecoDaAgenda(v) {
  const hora = (ms) => new Date(ms).toISOString().replace(/[-:]|\.\d+/g, ""), inicio = Date.parse(v.compromisso_em);
  return `https://calendar.google.com/calendar/render?${new URLSearchParams({ action: "TEMPLATE", text: `Entrevista: ${v.titulo} · ${nomeEmpresa(v)}`,
    dates: `${hora(inicio)}/${hora(inicio + 3600e3)}`, details: [v.proximo, linkSeguro(v.link)].filter(Boolean).join("\n") })}`;
}
function decidir(v, status, texto) { recuar(); mudar([v.id], { status }, texto, { status: "nova" }); }

const RESPOSTA = {
  enviada: "Esperando a empresa. Se ela responder por e-mail, a etapa muda sozinha. Se chamar por outro meio, mude aqui.",
  em_analise: "A empresa respondeu. Anote o que vem agora.", entrevista: "Anote o dia e a hora para não perder a entrevista.",
  proposta: "Você recebeu uma proposta. Anote até quando responder.", encerrada: "Este processo terminou." };
function andamento(v) {
  const local = v.compromisso_em ? new Date(new Date(v.compromisso_em) - new Date(v.compromisso_em).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "";
  const etapa = h("select", { class: "campo" }, Object.entries(ETAPAS).filter(([k]) => k !== "descartada" && k !== "aprovada").map(([k, n]) => h("option", { value: k, selected: k === v.status }, n)));
  const passo = h("input", { class: "campo", maxlength: "200", placeholder: "Ex.: entrevista com a líder de QA" }); passo.value = v.proximo ?? "";
  const data = h("input", { class: "campo", type: "datetime-local" }); data.value = local;
  const situacao = h("span", { class: "suave", role: "status" });
  const ler = () => {
    const s = etapa.value, agora = new Date().toISOString();
    return { status: s, proximo: passo.value.trim() || null,
      // data digitada pela metade não apaga a que já estava salva
      compromisso_em: data.validity.badInput ? v.compromisso_em ?? null : data.value ? new Date(data.value).toISOString() : null,
      enviada_em: s === "aprovada" ? null : v.enviada_em ?? agora,
      entrevista_em: ["entrevista", "proposta"].includes(s) ? v.entrevista_em ?? agora : v.entrevista_em ?? null };
  };
  const guardados = (campos) => Object.fromEntries(Object.keys(campos).map((k) => [k, v[k] ?? null]));
  // Texto e data não redesenham a tela, para não tirar o teclado de quem está digitando.
  const gravar = () => {
    const campos = ler(), antes = guardados(campos);
    Object.assign(v, campos);
    situacao.textContent = "Salvando...";
    fila = fila.then(() => dados.mudar([v.id], campos)).then(() => { situacao.textContent = "Salvo"; }, (e) => {
      Object.assign(v, antes);
      situacao.textContent = "Não salvo";
      if (e instanceof PrecisaEntrar) telaEntrar();
      else avisar(navigator.onLine ? e.message : "Sem internet. O andamento não foi salvo.", gravar, "Tentar");
    });
  };
  const digitou = () => adiar(gravar);
  passo.addEventListener("input", digitou);
  data.addEventListener("input", digitou);
  etapa.addEventListener("change", async () => {
    esquecer();
    const campos = ler();
    if (!await mudar([v.id], campos, `Etapa: ${ETAPAS[campos.status]}`, guardados(campos))) etapa.value = v.status;
  });
  return h("section", {}, h("div", { class: "cabeca" }, h("h2", {}, "Resposta da empresa"), situacao), h("div", { class: "papel corpo" },
    h("div", { class: "suave" }, RESPOSTA[v.status] ?? ""),
    h("label", { class: "rotulo" }, "Etapa", etapa),
    // antes de a empresa chamar, não há compromisso para anotar
    v.status === "enviada" && !v.compromisso_em && !v.proximo ? null : [h("label", { class: "rotulo" }, "Próximo passo", passo), h("label", { class: "rotulo" }, "Dia e hora", data)],
    botaoResumo(v),
    v.compromisso_em && Date.parse(v.compromisso_em) > Date.now() ? h("a", { class: "btn neutro", href: enderecoDaAgenda(v), target: "_blank", rel: "noopener noreferrer" }, icone("relogio"), "Pôr na agenda") : null));
}

function telaPipeline() {
  const { vagas } = est.d;
  const conta = (k) => vagas.filter((v) => v.status === k).length;
  est.etapa ??= ["entrevista", "em_analise", "enviada", "aprovada"].find(conta) ?? "enviada";
  const { fatia, botoes } = emPaginas("etapa", vagas.filter((v) => v.status === est.etapa), est.cabem);
  const descartadas = est.etapa === "descartada";
  const detalhe = (v) => !descartadas && [resumoDoPedido(pedidoDe(v)), v.proximo, v.compromisso_em && diaHora(v.compromisso_em)].filter(Boolean).join(" · ");
  return [
    h("header", {}, simbolo(), h("div", { class: "texto" }, h("h1", {}, "Candidaturas"), dados.exemplo ? h("div", { class: "suave" }, "Dados de exemplo") : null),
      redondo("grafico", "Métricas", { onclick: () => ir("metricas") })),
    h("main", {},
      h("div", { class: "etapas" }, Object.entries(ETAPAS).map(([k, nome]) =>
        h("button", { class: `etapa${conta(k) ? "" : " vazia"}`, "aria-pressed": String(k === est.etapa), "data-foco": k, onclick: () => {
          est.etapa = k; est.paginas.etapa = 0; desenhar(); app.querySelector(`[data-foco="${k}"]`).focus({ preventScroll: true });
        } }, nome, h("b", {}, String(conta(k)))))),
      h("section", {},
        h("div", { class: "papel" }, fatia.length ? fatia.map((v) => h("div", { "data-lista": "", class: "linha" }, h("button", { class: "texto", onclick: () => abrir(v) },
          h("span", { class: "forte uma" }, v.titulo), h("span", { class: "suave uma" }, descartadas ? `${v.motivo} · ${nomeEmpresa(v)}` : linhaMeta(v)),
          detalhe(v) ? h("span", {}, detalhe(v)) : null))) : h("div", { class: "vazio" }, "Nenhuma vaga nesta etapa.")),
        botoes)),
    barra(),
  ];
}

function telaMetricas() {
  const grupos = contar(est.d.vagas, est.visao);
  const soma = (campo) => grupos.reduce((n, g) => n + g[campo], 0), envios = soma("envios");
  const { fatia, botoes } = emPaginas("metricas", grupos, est.cabem);
  const numeros = (g) => [g.envios, g.respostas, g.entrevistas].map((n) => h("td", { class: n ? null : "suave" }, String(n)));
  return [
    h("header", {}, redondo("voltar", "Voltar para Candidaturas", { onclick: () => ir("pipeline") }), h("div", { class: "texto" }, h("h1", {}, "Métricas"))),
    h("main", {},
      h("div", { class: "etapas", role: "group", "aria-label": "Separar por" }, Object.entries(VISOES).map(([k, [nome]]) =>
        h("button", { class: "etapa", "aria-pressed": String(k === est.visao), "data-foco": k, onclick: () => {
          est.visao = k; est.paginas.metricas = 0; desenhar(); app.querySelector(`[data-foco="${k}"]`).focus({ preventScroll: true });
        } }, nome))),
      h("section", {},
        h("div", { class: "papel" }, envios ? h("table", { class: "metricas" },
          h("thead", {}, h("tr", {}, [VISOES[est.visao][0], "Envios", "Respostas", "Entrevistas"].map((t) => h("th", { scope: "col" }, t)))),
          h("tbody", {}, fatia.map((g) => h("tr", { "data-lista": "" }, h("th", { scope: "row" }, g.nome), numeros(g)))),
          h("tfoot", {}, h("tr", {}, h("th", { scope: "row" }, "Total"), numeros({ envios, respostas: soma("respostas"), entrevistas: soma("entrevistas") }))))
          : h("div", { class: "vazio" }, "Os números aparecem depois do primeiro envio.")),
        botoes,
        envios ? h("div", { class: "suave" }, `Resposta: chegou a Em análise ou além.${envios < 20 ? " Com poucos envios, a diferença pode ser acaso." : ""}`) : null)),
    barra(),
  ];
}

function telaEntrar(mensagem) {
  const email = h("input", { class: "campo", type: "email", autocomplete: "username", required: true });
  const senha = h("input", { class: "campo", type: "password", autocomplete: "current-password", required: true });
  const erro = h("div", { class: "alerta", role: "alert" }, mensagem ?? "");
  const criar = h("a", { href: "cadastro.html", hidden: true }, "Criar conta");
  dados.cadastroAberto().then((aberto) => { criar.hidden = !aberto; });
  app.replaceChildren(porta(h("form", { onsubmit: async (e) => {
    e.preventDefault(); erro.textContent = "";
    try { await dados.entrar(email.value.trim(), senha.value); iniciar(); } catch (x) { erro.textContent = x.message; }
  } }, h("h1", {}, "Entre na sua conta"), h("label", {}, "E-mail", email), h("label", {}, "Senha", senha), erro, h("button", { class: "btn cheio grande" }, "Entrar"),
  h("div", { class: "lado" }, h("a", { href: "privacidade.html" }, "Privacidade"), criar))));
}

// Quem ainda não aceitou a versão atual da política passa por aqui uma vez.
function telaAceite() {
  const erro = h("div", { class: "alerta", role: "alert" });
  app.replaceChildren(porta(h("h1", {}, "Sua privacidade"),
    h("div", {}, "Seus dados servem só para achar vagas para você. Leia a política antes de continuar."),
    h("a", { href: "privacidade.html" }, "Ler a política"), erro,
    h("button", { class: "btn cheio grande", onclick: async (e) => {
      e.target.disabled = true; erro.textContent = "";
      try { await dados.aceitar(); iniciar(); } catch (x) {
        if (x instanceof PrecisaEntrar) { telaEntrar(); return; }
        erro.textContent = navigator.onLine ? x.message : "Sem internet. Tente de novo."; e.target.disabled = false;
      }
    } }, "Tenho 18 anos e aceito"),
    h("button", { class: "btn neutro", onclick: () => { dados.sair(); telaEntrar(); } }, "Sair")));
}

const mostrar = () => app.replaceChildren(...{ hoje: telaHoje, vaga: telaVaga, pipeline: telaPipeline, metricas: telaMetricas }[est.tela]().filter(Boolean));

// Mínimo de linhas por página e altura dos botões de página, quando ocupam uma faixa só deles.
const AJUSTE = { hoje: [3, 0], vaga: [4, 0], pipeline: [3, 50], metricas: [3, 50] };
function desenhar() {
  if (est.tela === "vaga" && !est.d.vagas.some((v) => v.id === est.vagaId)) recuar();
  const { clientHeight, clientWidth } = document.documentElement;
  const rolagem = app.querySelector(".etapas")?.scrollLeft;
  const chave = [est.tela, est.vagaId, est.etapa, est.visao, clientHeight, clientWidth, ...Object.values(est.filtro)].join();
  if (est.medida?.chave !== chave || est.medida.d !== est.d) {
    est.cabem = Infinity;
    mostrar();
    est.cabem = quantosCabem(app.querySelectorAll("[data-lista]"), ...AJUSTE[est.tela]);
    est.medida = { chave, d: est.d };
  }
  mostrar();
  centrarEtapa(rolagem);
  acompanhar();
}
// As etapas rolam para o lado: a escolhida fica no meio, para as vizinhas aparecerem.
function centrarEtapa(antes) {
  const faixa = app.querySelector(".etapas");
  if (!faixa) return;
  faixa.scrollLeft = antes ?? 0;
  const f = faixa.getBoundingClientRect(), b = faixa.querySelector("[aria-pressed=true]").getBoundingClientRect();
  const suave = antes !== undefined && !matchMedia("(prefers-reduced-motion:reduce)").matches;
  faixa.scrollBy({ left: b.left + b.width / 2 - f.left - f.width / 2, behavior: suave ? "smooth" : "instant" });
}
let espera;
addEventListener("resize", () => {
  clearTimeout(espera);
  espera = setTimeout(() => { if (app.querySelector("main") && !document.activeElement?.matches("input,select")) desenhar(); }, 150);
});

// O endereço pode trazer a aba (#pipeline) ou a volta do link de confirmação do e-mail.
// O login que vem no link é ignorado: um link de outra pessoa abriria a conta dela.
let recado;
if (location.hash) {
  const volta = new URLSearchParams(location.hash.slice(1));
  if (location.hash === "#pipeline") est.tela = est.aba = "pipeline";
  else if (volta.has("error")) recado = "O link venceu ou já foi usado. Tente entrar com sua senha.";
  else if (volta.has("access_token")) recado = "E-mail confirmado. Entre com sua senha.";
  history.replaceState(null, "", location.pathname);
}

async function iniciar() {
  try {
    const [situacao, d] = await Promise.all([dados.situacao(), dados.carregar()]);
    if (!situacao.aceitou) { telaAceite(); return; }
    if (!situacao.temCadastro) { location.href = "cadastro.html"; return; }
    est.d = d;
    est.semCurriculo = !situacao.temCurriculo;
    desenhar();
  } catch (erro) {
    if (erro instanceof PrecisaEntrar) return telaEntrar(recado);
    app.replaceChildren(porta(h("h1", {}, "Não deu para carregar"), h("p", {}, navigator.onLine ? erro.message : "Você está sem internet."), h("button", { class: "btn cheio grande", onclick: iniciar }, "Tentar de novo")));
  }
}

// Ao voltar para o app, atualiza, a menos que você esteja no meio de uma edição.
document.addEventListener("visibilitychange", async () => {
  if (document.hidden) liberar();
  if (document.hidden || !est.d || est.ocupado || est.tela === "vaga" || document.activeElement?.matches("input,select")) return;
  try { est.d = await dados.carregar(); desenhar(); } catch (e) { if (e instanceof PrecisaEntrar) telaEntrar(); }
});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
iniciar();
