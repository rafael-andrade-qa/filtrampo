// Falar em vez de digitar. Quem transforma a voz em texto é o navegador ou o aparelho; aqui só chega o texto.
// Cuidados com o iPhone:
// - uma escuta nova só funciona depois que a anterior acabou de fechar, e sempre com um objeto novo;
// - às vezes ele abre o microfone e não devolve nada, sem avisar. Por isso há limite de espera e uma segunda tentativa.
// A saída é o microfone do teclado, que escreve em qualquer campo.
import { h, icone } from "./elemento.js";

const Ouvinte = window.SpeechRecognition ?? window.webkitSpeechRecognition;
const SEM_COMECAR = 20000; // antes de começar, a pessoa pode estar lendo o pedido de permissão
const SEM_RESPOSTA = 8000, REFAZER = 5000;
const TECLADO = "Toque no campo e use o microfone do teclado.";
const juntar = (...partes) => partes.map((t) => t.trim()).filter(Boolean).join(" ");

let funcionou = false; // já ouviu algo nesta visita: falha seguinte é passageira
let desligado = false; // nunca funcionou aqui: vai direto ao teclado
let aberta = null;     // a escuta que ainda não acabou de fechar, uma só para o app todo

function abrirEscuta() {
  const escuta = { ouvinte: new Ouvinte() };
  escuta.fim = new Promise((pronto) => { escuta.acabou = () => { if (aberta === escuta) aberta = null; pronto(); }; });
  aberta = escuta;
  return escuta;
}
// Se o aviso de fim não vier, força; e, em último caso, segue sem ele.
function encerrar(escuta, jeito) {
  if (!escuta || escuta !== aberta) return;
  try { escuta.ouvinte[jeito](); } catch { /* já tinha parado */ }
  setTimeout(() => { if (escuta === aberta) try { escuta.ouvinte.abort(); } catch { /* idem */ } }, 1000);
  setTimeout(escuta.acabou, 1600);
}

// Devolve [botão, recado, largar]. `aoMudar` é chamado a cada trecho ouvido, com o campo já preenchido.
export function ditado(campo, aoMudar) {
  let atual = null, ativo = false, ouviu = false, refez = false, vez = 0, relogio;
  const recado = h("div", { class: "suave recado", role: "status" });
  const rotulo = h("span", {}, "Falar");
  const botao = h("button", { type: "button", class: "btn falar", onclick: () => (ativo ? parar() : comecar()) }, icone("microfone"), rotulo);

  function mostrar(texto = "") {
    botao.classList.toggle("ouvindo", ativo);
    rotulo.textContent = ativo ? "Parar" : "Falar";
    recado.textContent = texto;
  }
  function parar(texto) {
    ativo = false;
    vez++;
    clearTimeout(relogio);
    encerrar(atual, "stop"); // o fim da frase ainda pode chegar
    mostrar(texto);
  }
  function desistir(texto) {
    desligado = !funcionou;
    parar(desligado ? `${texto} ${TECLADO}` : `${texto} Toque em Falar para tentar de novo.`);
  }
  function comecar() {
    if (!Ouvinte || desligado) { campo.focus(); mostrar(TECLADO); return; }
    campo.blur(); // com o teclado aberto, ele cobriria o botão
    ativo = true;
    ouviu = refez = false;
    mostrar("Abrindo o microfone...");
    ouvir();
  }
  function refazer() { refez = true; encerrar(atual, "abort"); ouvir(); }
  function vigiar(prazo) {
    clearTimeout(relogio);
    relogio = setTimeout(() => { if (!ativo || ouviu) return; if (funcionou && !refez) refazer(); else desistir("Não ouvi nada."); }, prazo);
  }
  async function ouvir() {
    const minha = ++vez;
    vigiar(SEM_COMECAR);
    if (aberta) {
      await aberta.fim;
      await new Promise((r) => setTimeout(r, 150)); // o aparelho ainda está soltando o microfone
      if (minha !== vez || !ativo) return;
    }
    const escuta = atual = abrirEscuta(), { ouvinte } = escuta, base = campo.value;
    let nestaVez = false, motivo = "";
    const valendo = () => escuta === atual && campo.isConnected;
    ouvinte.lang = "pt-BR";
    ouvinte.interimResults = true;
    ouvinte.continuous = !/Android/.test(navigator.userAgent); // no Android, contínuo repete as frases
    ouvinte.onstart = () => { if (valendo() && ativo) { mostrar("Ouvindo..."); if (!ouviu) vigiar(funcionou && !refez ? REFAZER : SEM_RESPOSTA); } };
    ouvinte.onresult = (e) => {
      const texto = juntar(...[...e.results].map((r) => r[0].transcript));
      if (!valendo() || !texto) return;
      nestaVez = ouviu = funcionou = true;
      if (ativo) mostrar("Ouvindo...");
      campo.value = juntar(base, texto).slice(0, campo.maxLength > 0 ? campo.maxLength : undefined);
      campo.scrollTop = campo.scrollHeight;
      aoMudar();
    };
    ouvinte.onerror = ({ error }) => {
      motivo = error;
      if (!valendo() || !ativo) return;
      if (error === "not-allowed") parar(`O microfone não foi liberado. ${TECLADO}`);
      else if (error === "network") parar("Sem internet para ouvir. Tente de novo.");
    };
    // O navegador encerra sozinho nas pausas: segue ouvindo enquanto a pessoa estiver falando.
    ouvinte.onend = () => {
      escuta.acabou();
      if (!valendo()) return;
      atual = null;
      if (!ativo) return;
      if (nestaVez) ouvir();
      else if (ouviu) parar();
      else if (motivo === "no-speech") parar("Não ouvi nada. Toque em Falar para tentar de novo.");
      else if (!refez) refazer();
      else desistir("Não deu para ouvir aqui.");
    };
    try { ouvinte.start(); } catch { escuta.acabou(); if (refez) desistir("Não deu para ouvir aqui."); else refazer(); }
  }
  // Fechou o pop-up, saiu do app ou começou a digitar: o microfone não fica aberto, e o que chegar atrasado não entra.
  function largar() {
    if (!ativo && !atual) return;
    const escuta = atual;
    atual = null;
    ativo = false;
    vez++;
    clearTimeout(relogio);
    encerrar(escuta, "abort");
    mostrar();
  }
  campo.addEventListener("input", largar);
  const aoSair = () => { if (!campo.isConnected) document.removeEventListener("visibilitychange", aoSair); if (document.hidden) largar(); };
  document.addEventListener("visibilitychange", aoSair);
  return [botao, recado, largar];
}
