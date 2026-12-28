// Falar em vez de digitar. Quem transforma a voz em texto é o navegador ou o aparelho; aqui só chega o texto.
// No iPhone (iOS 27) há um defeito da Apple: depois da primeira escuta, as outras abrem o microfone e não ouvem nada
// (bugs.webkit.org 326069 e 321436). O contorno que funciona, e que só vale com as duas partes juntas:
// - o aparelho diz uma frase curta antes de cada escuta, e ela começa logo depois;
// - a escuta termina sozinha, na pausa da pessoa. Se for cortada com stop ou abort, as próximas ficam surdas.
// Quando a Apple publicar a correção, dá para tratar o iPhone como os outros. A saída é o microfone do teclado.
import { h, icone } from "./elemento.js";

const Ouvinte = window.SpeechRecognition ?? window.webkitSpeechRecognition;
const IPHONE = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
const SEM_COMECAR = 20000; // antes de começar, a pessoa pode estar lendo o pedido de permissão
const SEM_RESPOSTA = 8000, REFAZER = 5000;
const TERMINAR = IPHONE ? 6000 : 1000; // quanto esperar pelo fim antes de cortar: o microfone não fica aberto à toa
const TECLADO = "Toque no campo e use o microfone do teclado.";
const juntar = (...partes) => partes.map((t) => t.trim()).filter(Boolean).join(" ");

let funcionou = false; // já ouviu algo nesta visita: falha seguinte é passageira
let desligado = false; // nunca funcionou aqui: vai direto ao teclado
let aberta = null;     // a escuta que ainda não acabou de fechar, uma só para o app todo
let aviso = null;      // a frase falada pelo aparelho; guardada para o navegador não a descartar no meio

function abrirEscuta() {
  const escuta = { ouvinte: new Ouvinte() };
  escuta.fim = new Promise((pronto) => { escuta.acabou = () => { if (aberta === escuta) aberta = null; pronto(); }; });
  aberta = escuta;
  return escuta;
}
function cortar(escuta, jeito = "abort") { if (escuta && escuta === aberta) try { escuta.ouvinte[jeito](); } catch { /* já tinha parado */ } }
// Se o aviso de fim não vier, força; e, em último caso, segue sem ele.
function encerrar(escuta, jeito) {
  if (!escuta || escuta !== aberta || escuta.encerrando) return;
  escuta.encerrando = true;
  if (!IPHONE) cortar(escuta, jeito);
  setTimeout(() => cortar(escuta), TERMINAR);
  setTimeout(escuta.acabou, TERMINAR + 600);
}
function avisar() {
  const voz = window.speechSynthesis;
  if (!IPHONE || !voz) return Promise.resolve();
  return new Promise((pronto) => {
    if (voz.speaking || voz.pending) voz.cancel();
    aviso = new SpeechSynthesisUtterance("Pode falar");
    aviso.lang = "pt-BR";
    aviso.onend = aviso.onerror = pronto;
    setTimeout(pronto, 4000); // a fila de voz às vezes trava
    voz.speak(aviso);
  });
}
// Saiu do app: aqui o microfone fecha na hora, mesmo que a próxima escuta falhe por isso.
document.addEventListener("visibilitychange", () => { if (document.hidden) cortar(aberta); });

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
    if (IPHONE && funcionou) parar(`O iPhone parou de ouvir. ${TECLADO} Fechar e abrir o app também resolve.`);
    else parar(desligado ? `${texto} ${TECLADO}` : `${texto} Toque em Falar para tentar de novo.`);
  }
  function comecar() {
    if (!Ouvinte || desligado) { campo.focus(); mostrar(TECLADO); return; }
    campo.blur(); // com o teclado aberto, ele cobriria o botão
    ativo = true;
    ouviu = refez = false;
    mostrar("Abrindo o microfone...");
    ouvir();
  }
  const podeRefazer = () => !IPHONE && !refez; // no iPhone, refazer cortaria a escuta
  function refazer() { refez = true; encerrar(atual, "abort"); ouvir(); }
  function vigiar(prazo) {
    clearTimeout(relogio);
    relogio = setTimeout(() => { if (!ativo || ouviu) return; if (funcionou && podeRefazer()) refazer(); else desistir("Não ouvi nada."); }, prazo);
  }
  async function ouvir() {
    const minha = ++vez;
    vigiar(SEM_COMECAR);
    if (aberta) {
      await aberta.fim;
      await new Promise((r) => setTimeout(r, 150)); // o aparelho ainda está soltando o microfone
      if (minha !== vez || !ativo) return;
    }
    await avisar();
    if (minha !== vez || !ativo) return;
    const escuta = atual = abrirEscuta(), { ouvinte } = escuta, base = campo.value;
    let nestaVez = false, motivo = "";
    const valendo = () => escuta === atual && campo.isConnected;
    const naVez = () => valendo() && ativo && minha === vez; // tocou em Parar e já em Falar: a escuta velha não manda na nova
    ouvinte.lang = "pt-BR";
    ouvinte.interimResults = true;
    ouvinte.continuous = !IPHONE && !/Android/.test(navigator.userAgent); // no Android, contínuo repete as frases
    ouvinte.onstart = () => { if (naVez()) { mostrar("Ouvindo..."); if (!ouviu) vigiar(funcionou && podeRefazer() ? REFAZER : SEM_RESPOSTA); } };
    ouvinte.onresult = (e) => {
      const texto = juntar(...[...e.results].map((r) => r[0].transcript));
      if (!valendo() || !texto) return;
      nestaVez = funcionou = true;
      if (naVez()) { ouviu = true; mostrar("Ouvindo..."); }
      campo.value = juntar(base, texto).slice(0, campo.maxLength > 0 ? campo.maxLength : undefined);
      campo.scrollTop = campo.scrollHeight;
      aoMudar();
    };
    ouvinte.onerror = ({ error }) => {
      motivo = error;
      if (!naVez()) return;
      if (error === "not-allowed") parar(`O microfone não foi liberado. ${TECLADO}`);
      else if (error === "network") parar("Sem internet para ouvir. Tente de novo.");
    };
    // O navegador encerra sozinho nas pausas. No iPhone, a pessoa toca de novo para continuar; nos outros, segue ouvindo.
    ouvinte.onend = () => {
      escuta.acabou();
      const era = naVez();
      if (escuta === atual) atual = null;
      if (!era) return;
      if (nestaVez && IPHONE) parar("Para continuar, toque em Falar.");
      else if (nestaVez) ouvir();
      else if (ouviu) parar();
      else if (motivo === "no-speech") parar("Não ouvi nada. Toque em Falar para tentar de novo.");
      else if (podeRefazer()) refazer();
      else desistir("Não deu para ouvir aqui.");
    };
    try { ouvinte.start(); } catch { escuta.acabou(); if (podeRefazer()) refazer(); else desistir("Não deu para ouvir aqui."); }
  }
  // Fechou o pop-up, saiu do app ou começou a digitar: o que chegar atrasado não entra no campo.
  function largar() {
    if (!ativo && !atual) return;
    const escuta = atual;
    atual = null;
    ativo = false;
    vez++;
    clearTimeout(relogio);
    if (IPHONE) window.speechSynthesis?.cancel();
    encerrar(escuta, "abort");
    mostrar();
  }
  campo.addEventListener("input", largar);
  const aoSair = () => { if (!campo.isConnected) document.removeEventListener("visibilitychange", aoSair); if (document.hidden) largar(); };
  document.addEventListener("visibilitychange", aoSair);
  return [botao, recado, largar];
}
