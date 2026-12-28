// Nota do currículo, melhorias com IA e perguntas. O app só faz o pedido: a chave da IA fica no computador da busca, que analisa e grava o resultado.
import { dados } from "./dados.js";
import { ditado } from "./ditado.js";
import { abrirFolha, avisar, fecharFolha, h, icone, redondo } from "./elemento.js";

const CRITERIOS = { aderencia: "Combina com o cargo", resultados: "Mostra resultados", clareza: "Clareza", trajetoria: "Trajetória" };
const IMPACTO = { alto: "Muda muito", medio: "Muda um pouco", baixo: "Detalhe" };
const DEMORA = 2 * 60e3, DESISTE = 6 * 60e3;

let a = null;        // a linha guardada no banco
let lista = "melhorias";
let espera, gravando;
let tela;            // { curriculo(), trocar(onde, texto), salvar(), desenhar(), aberta() }

const pendente = () => a?.situacao === "pedida" || a?.situacao === "fazendo";
const haQuanto = () => Date.now() - Date.parse(a?.pedida_em ?? 0);
const resultado = () => a?.resultado;
const respostaDe = (p) => a.respostas.find((x) => x.pergunta === p.pergunta)?.resposta ?? "";
const semResposta = () => resultado()?.perguntas.filter((p) => !respostaDe(p).trim()).length ?? 0;
export { semResposta as perguntasDaNota };
const melhorias = () => [...resultado().melhorias, ...resultado().a_confirmar];

// Os endereços são os de robo/avaliador.py: titulo, resumo.0, experiencias.1.texto.0...
export const ler = (c, onde) => onde.split(".").reduce((lugar, p) => lugar?.[p], c);
export function escrever(c, onde, texto) {
  const caminho = onde.split("."), ultimo = caminho.pop();
  caminho.reduce((lugar, p) => lugar[p], c)[ultimo] = texto;
}
function nomeDoTrecho(onde) {
  const [parte, n, campo] = onde.split(".");
  if (parte === "titulo") return "Título";
  if (parte === "resumo") return "Resumo";
  if (parte === "experiencias") { const e = tela.curriculo().experiencias[n]; return `${e?.empresa || e?.cargo || "Experiência"}${campo === "itens" ? ", tópico" : ""}`; }
  return { ferramentas: "Ferramentas", competencias: "Competências", formacao: "Formação" }[parte] ?? "Currículo";
}
const situacaoDe = (m) => { const agora = ler(tela.curriculo(), m.onde); return agora === m.sugestao ? "usada" : agora === m.original ? "aberta" : "mudou"; };
// Só o que a IA lê; a ordem dos campos muda ao passar pelo banco.
const essencia = (c) => JSON.stringify([c.titulo ?? "", c.resumo ?? [], c.competencias ?? [], (c.ferramentas ?? []).map((g) => [g.grupo, g.itens]), (c.experiencias ?? []).map((e) => [e.empresa, e.cargo, e.periodo, e.texto, e.itens]), c.formacao ?? []]);

export async function carregarNota(ligacao) {
  tela = ligacao;
  a = await dados.avaliacao();
  acompanhar();
}
export function resumoDaNota() {
  if (pendente()) return "Analisando...";
  if (!resultado()) return "Avaliar com IA";
  const abertas = melhorias().filter((m) => situacaoDe(m) === "aberta").length, n = semResposta();
  return [`${resultado().nota} de 100`, abertas && `${abertas} ${abertas === 1 ? "melhoria" : "melhorias"}`, n && `${n} ${n === 1 ? "pergunta" : "perguntas"}`].filter(Boolean).join(" · ");
}

function acompanhar() {
  clearTimeout(espera);
  if (!pendente() || haQuanto() > 60 * 60e3) return;
  espera = setTimeout(async () => {
    const antes = a.situacao;
    try { if (!document.hidden) { const nova = await dados.avaliacao(); a = { ...nova, respostas: a.respostas }; } } catch { /* sem conexão: tenta de novo na próxima */ }
    if (antes !== a.situacao && !pendente()) avisar(a.situacao === "pronta" ? "Seu currículo foi avaliado" : a.erro || "A análise falhou. Tente de novo.");
    redesenhar();
    acompanhar();
  }, 4000);
}
// Com um pop-up aberto, espera fechar: redesenhar apagaria o que a pessoa está escrevendo.
function redesenhar() {
  if (document.querySelector("dialog[open]")) setTimeout(redesenhar, 1000);
  else if (tela.aberta()) tela.desenhar();
}
async function pedir(e) {
  e.currentTarget.disabled = true;
  try {
    if (!await tela.salvar()) { tela.desenhar(); return; } // a análise lê o que está salvo
    await gravando;
    const quando = new Date().toISOString();
    await dados.pedirAvaliacao(quando);
    a = { respostas: [], ...a, situacao: "pedida", pedida_em: quando, erro: null };
    acompanhar();
  } catch (x) { avisar(x.message); }
  tela.desenhar();
}

const guardar = () => { gravando = dados.guardarRespostas(a.respostas).then(() => true, (x) => { avisar(`Ainda não foi salvo. ${x.message}`, guardar, "Tentar"); return false; }); return gravando; };
function abrirPergunta(p) {
  const salvo = h("span", { class: "suave", role: "status" });
  let relogio, mudou = false;
  const gravar = async () => { clearTimeout(relogio); if (!mudou) return; mudou = false; salvo.textContent = await guardar() ? "Salvo" : "Não salvo"; };
  const mudar = () => {
    const outras = a.respostas.filter((x) => x.pergunta !== p.pergunta);
    a.respostas = campo.value.trim() ? [...outras, { onde: p.onde, pergunta: p.pergunta, resposta: campo.value.trim() }] : outras;
    mudou = true;
    salvo.textContent = "Salvando...";
    clearTimeout(relogio);
    relogio = setTimeout(gravar, 700);
  };
  const campo = h("textarea", { class: "campo", maxlength: "1500", placeholder: "Fale ou digite. Se não fez, diga que não.", "aria-label": p.pergunta, oninput: mudar, onblur: gravar }, respostaDe(p));
  const [falar, recado, largar] = ditado(campo, mudar);
  abrirFolha(nomeDoTrecho(p.onde), () => [h("div", {}, p.pergunta), campo, recado,
    h("div", { class: "lado" }, falar, salvo, h("button", { type: "button", class: "btn", onclick: () => fecharFolha() }, "Pronto"))]);
  // Fechar pelo X ou tocando fora também vale: solta o microfone, salva e atualiza a lista.
  campo.closest("dialog").addEventListener("close", () => { largar(); gravar(); tela.desenhar(); });
}

function abrirMelhoria(m) {
  const estado = situacaoDe(m);
  const usar = () => {
    tela.trocar(m.onde, m.sugestao);
    fecharFolha();
    tela.desenhar();
    avisar("Currículo atualizado", () => { tela.trocar(m.onde, m.original); tela.desenhar(); });
  };
  abrirFolha(nomeDoTrecho(m.onde), () => [
    h("div", { class: "suave" }, m.motivo),
    h("div", { class: "trecho" }, h("b", {}, "Hoje"), m.original),
    h("div", { class: "trecho novo" }, h("b", {}, "Sugestão"), m.sugestao),
    estado === "aberta" && m.novidades?.length ? h("div", { class: "alerta com-icone" }, icone("alerta"), h("span", {}, `Confira se é verdade: ${m.novidades.join(", ")}. Não achei isso nesse trecho do seu currículo.`)) : null,
    estado === "aberta" ? h("button", { type: "button", class: "btn cheio grande", onclick: usar }, m.novidades?.length ? "É verdade, usar" : "Usar este texto")
      : h("div", { class: "suave" }, estado === "usada" ? "Já está no seu currículo." : "Você mudou esse trecho depois da avaliação."),
  ]);
}

// As que dá para aceitar de uma vez. As que pedem conferência ficam de fora: cada uma afirma algo que só a pessoa confirma.
const prontas = () => resultado().melhorias.filter((m, i, todas) => situacaoDe(m) === "aberta" && todas.findIndex((x) => x.onde === m.onde) === i);
function abrirPrevia() {
  const lote = prontas(), novo = structuredClone(tela.curriculo()), mudou = new Set(lote.map((m) => m.onde));
  for (const m of lote) escrever(novo, m.onde, m.sugestao);
  const conferir = resultado().a_confirmar.filter((m) => situacaoDe(m) === "aberta").length;
  const texto = (onde, topico) => { const t = ler(novo, onde); return t && h("div", { class: mudou.has(onde) ? "trecho novo" : topico ? "topico" : "" }, t); };
  const parte = (titulo, ...corpo) => corpo.flat(Infinity).some(Boolean) && h("section", { class: "parte" }, h("h2", {}, titulo), corpo);
  const usar = () => {
    for (const m of lote) tela.trocar(m.onde, m.sugestao);
    fecharFolha();
    tela.desenhar();
    // Desfaz só o que continua como a sugestão: o que a pessoa editou depois fica.
    avisar(`${lote.length} trechos atualizados`, () => { for (const m of lote) if (situacaoDe(m) === "usada") tela.trocar(m.onde, m.original); tela.desenhar(); });
  };
  abrirFolha("Como ficaria", () => [
    h("div", { class: "suave" }, `Os ${lote.length} trechos marcados mudam. O resto fica igual.`,
      conferir > 0 && ` ${conferir === 1 ? "Outra sugestão pede" : `Outras ${conferir} sugestões pedem`} sua conferência e não ${conferir === 1 ? "entra" : "entram"} aqui.`),
    parte("Título", texto("titulo")),
    parte("Resumo", (novo.resumo ?? []).map((_, i) => texto(`resumo.${i}`))),
    parte("Experiência", (novo.experiencias ?? []).map((e, i) => h("div", { class: "parte" },
      h("div", {}, h("b", {}, [e.cargo, e.empresa].filter(Boolean).join(" · ")), h("div", { class: "suave" }, e.periodo)),
      (e.texto ?? []).map((_, j) => texto(`experiencias.${i}.texto.${j}`)), (e.itens ?? []).map((_, j) => texto(`experiencias.${i}.itens.${j}`, true))))),
    parte("Competências", (novo.competencias ?? []).join(", ")),
    parte("Ferramentas", (novo.ferramentas ?? []).map((g) => h("div", {}, `${g.grupo}: ${g.itens.join(", ")}`))),
    parte("Formação", (novo.formacao ?? []).map((f) => h("div", {}, f))),
    h("div", { class: "rodape-folha" }, h("button", { type: "button", class: "btn cheio grande", onclick: usar }, `Usar as ${lote.length} melhorias`)),
  ]);
}

const itens = (titulo, lista_) => lista_.length ? h("div", {}, h("h2", {}, titulo), h("ul", { class: "pontos" }, lista_.map((t) => h("li", {}, t)))) : null;
const abrirIa = () => abrirFolha("Leitura da IA", () => { const r = resultado(); return [h("div", {}, r.parecer),
  Object.entries(CRITERIOS).map(([k, nome]) => h("div", {}, h("div", { class: "lado" }, h("b", {}, nome), h("span", { class: "nota" }, `${r.criterios[k].nota}/10`)), h("div", { class: "suave" }, r.criterios[k].motivo))),
  itens("Pontos fortes", r.pontos_fortes)]; });
const abrirAts = () => abrirFolha("Leitura do sistema (ATS)", () => { const s = resultado().ats; return [
  h("div", {}, s.vagas ? `Média nas suas ${s.vagas} melhores vagas. É uma estimativa: cada empresa usa um sistema diferente.` : "Só a estrutura do currículo, porque ainda não há vagas para comparar."),
  itens("O que essas vagas pedem e não achei", s.faltam), s.soltas.length ? itens("Só aparecem na lista: conte onde usou", [s.soltas.join(", ")]) : null, itens("Para corrigir", s.dicas)]; });

const placar = (nome, nota, abrir) => h("button", { type: "button", class: "placar", "aria-label": `${nome}: ${nota} de 100. Ver o motivo`, onclick: abrir },
  h("span", { class: "nota maior" }, String(nota)), h("span", { class: "suave" }, nome));
const linha = (titulo, apoio, feito, abrir) => h("button", { type: "button", class: `linha lado abre${feito ? " feita" : ""}`, onclick: abrir },
  h("span", { class: "item" }, h("span", {}, h("span", { class: "duas" }, titulo), h("span", { class: "suave" }, apoio))), icone(feito ? "feito" : "editar"));

function estado() {
  if (pendente() && haQuanto() < DESISTE) return h("div", { class: "papel corpo", role: "status" }, h("div", { class: "forte" }, "Analisando seu currículo..."), h("progress", { class: "andando" }),
    h("div", { class: "suave" }, haQuanto() > DEMORA ? "Está demorando. O computador da busca precisa estar ligado, com a busca aberta." : "Leva cerca de um minuto. Pode sair desta tela."));
  const r = resultado(), mudou = r && essencia(a.curriculo) !== essencia(tela.curriculo());
  const respondeu = r && a.respostas.some((x) => r.perguntas.some((p) => p.pergunta === x.pergunta));
  const falha = pendente() ? "A análise não começou. Ligue o computador da busca e tente de novo." : a?.situacao === "erro" ? a.erro : "";
  return [falha && h("div", { class: "alerta", role: "alert" }, falha),
    h("button", { type: "button", class: `btn grande${!r || mudou || respondeu ? " cheio" : ""}`, onclick: pedir }, icone("brilho"), respondeu ? "Melhorar com minhas respostas" : r ? "Avaliar de novo" : "Melhorar com IA"),
    h("div", { class: "suave" }, respondeu ? "Suas respostas viram novas sugestões." : mudou ? "Seu currículo mudou desde esta nota." : "O texto vai para a IA da Anthropic, sem seu nome e contatos.")];
}

export function telaDaNota({ voltar, indicador, barra }) {
  const r = resultado();
  let corpo = null;
  if (r) {
    const sugestoes = melhorias();
    const aba = (chave, nome, n) => h("button", { type: "button", class: "etapa", "aria-pressed": String(lista === chave), "data-foco": chave, onclick: () => { lista = chave; tela.desenhar(chave); } }, nome, h("b", {}, String(n)));
    const linhas = lista === "melhorias"
      ? sugestoes.map((m) => { const s = situacaoDe(m); return linha(nomeDoTrecho(m.onde), s === "usada" ? "No seu currículo" : s === "mudou" ? "Você mudou este trecho" : `${IMPACTO[m.impacto]}${m.novidades?.length ? " · confira antes" : ""}`, s === "usada", () => abrirMelhoria(m)); })
      : r.perguntas.map((p) => linha(p.pergunta, respostaDe(p) ? "Respondida" : nomeDoTrecho(p.onde), Boolean(respostaDe(p)), () => abrirPergunta(p)));
    if (lista === "melhorias" && prontas().length > 1) linhas.unshift(h("button", { type: "button", class: "linha lado abre", "data-foco": "previa", onclick: abrirPrevia },
      h("b", {}, "Ver como ficaria com todas"), icone("curriculo")));
    corpo = [h("div", { class: "papel placares" }, placar("Leitura da IA", r.nota, abrirIa), placar("Sistema (ATS)", r.ats.nota, abrirAts)), estado(),
      h("div", { class: "etapas" }, aba("melhorias", "Melhorias", sugestoes.filter((m) => situacaoDe(m) === "aberta").length), aba("perguntas", "Perguntas", semResposta())),
      h("div", { class: "papel" }, linhas.length ? linhas : h("div", { class: "vazio" }, lista === "melhorias" ? "Nenhuma sugestão desta vez." : "Nenhuma pergunta desta vez."))];
  } else corpo = [h("div", { class: "papel corpo" }, h("div", { class: "forte" }, "Descubra como seu currículo é lido"),
    h("ul", { class: "pontos" }, ["Nota de quem recruta e do sistema da empresa (ATS)", "Trechos reescritos, para você aceitar ou não", "Perguntas que deixam o currículo mais forte"].map((t) => h("li", {}, t)))), estado()];
  return [h("header", {}, h("div", { class: "titulo" }, redondo("voltar", "Voltar", { onclick: voltar }), h("h1", { tabindex: "-1" }, "Nota do currículo"), indicador)), h("main", {}, corpo), barra];
}
