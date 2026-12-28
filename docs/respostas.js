// Respostas prontas: o que os formulários de vaga sempre perguntam. A pessoa responde uma vez e o bot (robo/candidatura.py) reaproveita.
// O bot acrescenta aqui as perguntas novas que encontrar, menos as sensíveis e as que só valem para uma empresa.
// O que o cadastro e o currículo já dizem (jaInformado) aparece respondido; o que ela escrever aqui vale mais.
import { dados, ESSENCIAIS, faltamRespostas, jaInformado } from "./dados.js";
import { ditado } from "./ditado.js";
import { abrirFolha, avisar, fecharFolha, h, linha, paginar, redondo, salvarSozinho } from "./elemento.js";

const INGLES = ["Não falo", "Básico", "Intermediário", "Avançado", "Fluente"];
const FIXAS = [
  { chave: "dado:telefone", pergunta: "Telefone", tipo: "tel", exemplo: "+55 81 90000-0000", conferir: (t) => /^\+?[\d\s().-]+$/.test(t) && /^\d{10,13}$/.test(t.replace(/\D/g, "")) ? "" : "Digite com o DDD." },
  { chave: "dado:cidade", pergunta: "Cidade onde mora", exemplo: "Recife, PE", conferir: (t) => /^[^\d,/]{3,}[,/-]\s*[a-z]{2}$/i.test(t) ? "" : "Digite a cidade e o estado, como Recife, PE." },
  { chave: "dado:pretensao_pj", contrato: "PJ", pergunta: "Pretensão como PJ", ajuda: "Valor por mês, em reais.", exemplo: "9000", tipo: "dinheiro" },
  { chave: "dado:pretensao_clt", contrato: "CLT", pergunta: "Pretensão como CLT", ajuda: "Valor por mês, em reais.", exemplo: "7000", tipo: "dinheiro" },
  { chave: "dado:ingles", pergunta: "Nível de inglês", opcoes: INGLES },
  { chave: "dado:inicio", pergunta: "Quando pode começar", exemplo: "30 dias após a proposta" },
  { chave: "dado:github", pergunta: "GitHub", tipo: "url", exemplo: "https://github.com/seu-nome" },
  { chave: "dado:portfolio", pergunta: "Portfólio", tipo: "url", exemplo: "https://" },
];
const DINHEIRO = (t) => /^\d{4,5}$/.test(t) ? "" : "Digite só o valor por mês, como 9000.";
const NUMERO = (t) => /^\d+([.,]\d+)?$/.test(t) ? "" : "Digite só o número.";
const SITE = (t) => /^https:\/\/\S+\.\S+$/.test(t) ? "" : "Comece com https://";

let linhas = [];  // o que está no banco
let ordem = [];   // as que faltam vêm primeiro; a ordem não muda enquanto a pessoa responde
let tela;         // { desenhar(foco), contratos(), cadastro() }
let fila = Promise.resolve(true);

const NIVEIS = { estagio: "Estágio", junior: "Júnior", pleno: "Pleno", senior: "Sênior" };
const reais = (n) => `R$ ${Number(n).toLocaleString("pt-BR")}`;
const sabidas = () => jaInformado(tela.cadastro());
// O salário mínimo muda por nível; os outros são um texto só.
function emTexto(sabido) {
  if (typeof sabido !== "object") return sabido;
  const valores = Object.entries(sabido);
  return new Set(Object.values(sabido)).size === 1 ? reais(valores[0][1]) : valores.map(([n, v]) => `${NIVEIS[n]} ${reais(v)}`).join(", ");
}

const fixa = (chave) => FIXAS.find((f) => f.chave === chave);
const guardada = (chave) => linhas.find((l) => l.chave === chave);
const falta = (chave) => { const l = guardada(chave); return sabidas()[chave] ? false : l ? !l.resposta && !l.dispensada : ESSENCIAIS.includes(chave); };
const visiveis = () => ordem.filter((c) => !fixa(c)?.contrato || guardada(c) || tela.contratos().has(fixa(c).contrato));
export const semRespostaPronta = () => faltamRespostas(linhas, sabidas());
export function resumoDasRespostas() {
  const n = semRespostaPronta();
  return n ? `${n} sem resposta` : "Tudo respondido";
}

export async function carregarRespostas(ligacao) {
  tela = ligacao;
  linhas = await dados.respostasProntas();
  const todas = [...FIXAS.map((f) => f.chave), ...linhas.map((l) => l.chave).filter((c) => !fixa(c))];
  ordem = [...todas.filter(falta), ...todas.filter((c) => !falta(c))];
}

function guardar(l) {
  const copia = { ...l };
  fila = fila.then(() => dados.guardarRespostaPronta(copia)).then(() => true, (e) => { avisar(`Ainda não foi salvo. ${e.message}`, () => guardar(l), "Tentar"); return false; });
  return fila;
}
function mudar(chave, resposta, dispensada = false) {
  let l = guardada(chave);
  if (!l) linhas.push(l = { chave, pergunta: fixa(chave).pergunta, tipo: "texto", opcoes: [] });
  // apagar uma resposta opcional não a transforma em pendência
  Object.assign(l, { resposta: resposta || null, dispensada: dispensada || (!resposta && Boolean(fixa(chave)) && !ESSENCIAIS.includes(chave)) });
  return l;
}

function abrir(chave) {
  const f = fixa(chave), l = guardada(chave) ?? {}, sabido = sabidas()[chave];
  const atual = l.resposta ?? (typeof sabido === "string" ? sabido : "");
  const ajuda = !sabido ? f?.ajuda : typeof sabido === "object" ? `Sem valor aqui, vai seu salário mínimo: ${emTexto(sabido)}.` : l.resposta ? "" : "Veio do seu perfil. Mude se quiser responder outra coisa.";
  const pergunta = f?.pergunta ?? l.pergunta, opcoes = f?.opcoes ?? l.opcoes ?? [], tipo = f?.tipo ?? l.tipo;
  const conferir = f?.conferir ?? { dinheiro: DINHEIRO, numero: NUMERO, url: SITE }[tipo] ?? (() => "");
  const { salvo, mudou, gravar } = salvarSozinho(() => guardar(guardada(chave)));
  let problema = "", largar = () => {}, corpo;
  const anotar = (texto) => {
    problema = texto && conferir(texto);
    if (problema) { salvo.textContent = ""; aviso.textContent = problema; return; }
    aviso.textContent = "";
    mudar(chave, texto);
    mudou();
  };
  const aviso = h("div", { class: "alerta recado", role: "status" });
  if (opcoes.length) {
    corpo = h("div", { class: "opcoes", role: "radiogroup", "aria-label": pergunta }, opcoes.map((o) => h("label", { class: "opcao" },
      h("input", { type: "radio", name: "resposta", checked: o === atual, onchange: () => anotar(o) }), o)));
  } else {
    const ler = () => anotar(campo.value.trim());
    const longo = tipo === "longo" || (!f && tipo === "texto");
    const campo = h(longo ? "textarea" : "input", { class: "campo", type: longo ? null : { tel: "tel", url: "url" }[tipo] ?? "text", inputmode: tipo === "dinheiro" || tipo === "numero" ? "numeric" : null,
      autocomplete: tipo === "tel" ? "tel" : "off", maxlength: "1500", placeholder: f?.exemplo ?? (longo ? "Fale ou digite" : null), "aria-label": pergunta, oninput: ler, onblur: gravar }, ...(longo ? [atual] : []));
    if (!longo) campo.value = atual;
    if (longo) {
      const [falar, recado, soltar] = ditado(campo, ler);
      largar = soltar;
      corpo = [campo, recado, falar];
    } else corpo = campo;
  }
  const noSite = () => {
    const antes = guardada(chave).resposta;
    guardar(mudar(chave, null, true));
    problema = "";
    fecharFolha();
    avisar("Você responde no site", () => { guardar(mudar(chave, antes)); tela.desenhar(chave); });
  };
  abrirFolha(f ? pergunta : "Pergunta de vaga", () => [f ? ajuda && h("div", { class: "suave" }, ajuda) : h("div", {}, pergunta), corpo, aviso,
    h("div", { class: "lado" }, f ? null : h("button", { type: "button", class: "simples", onclick: noSite }, "Responder no site"), salvo,
      h("button", { type: "button", class: "btn", onclick: () => fecharFolha() }, "Pronto"))]);
  // Fechar pelo X ou tocando fora também vale: solta o microfone, salva e atualiza a lista.
  aviso.closest("dialog").addEventListener("close", () => {
    largar();
    gravar();
    if (problema) avisar(`${f ? pergunta : "Resposta"} não foi salvo. ${problema}`, () => abrir(chave), "Corrigir");
    tela.desenhar(chave);
  });
}

function situacao(chave) {
  const l = guardada(chave), sabido = sabidas()[chave];
  if (l?.resposta) return fixa(chave)?.tipo === "dinheiro" ? reais(l.resposta) : l.resposta;
  if (sabido) return `${emTexto(sabido)} · do seu perfil`;
  return falta(chave) ? "Falta responder" : fixa(chave) ? "Opcional" : "Você responde no site";
}

export function telaDasRespostas({ voltar, indicador, barra, pagina, cabem, virar }) {
  const { fatia, botoes } = paginar("prontas", visiveis(), pagina, cabem, virar);
  return [
    h("header", {}, h("div", { class: "titulo" }, redondo("voltar", "Voltar ao Perfil", { onclick: voltar }), h("h1", { tabindex: "-1" }, "Respostas prontas"), indicador),
      h("p", { class: "suave" }, "Preenchem suas candidaturas.")),
    h("main", {}, h("div", { class: "papel" }, fatia.map((chave) => linha(fixa(chave)?.pergunta ?? guardada(chave).pergunta, situacao(chave), Boolean(guardada(chave)?.resposta || sabidas()[chave]), () => abrir(chave),
      { "data-lista": "", "data-foco": chave }))), botoes),
    barra,
  ];
}
