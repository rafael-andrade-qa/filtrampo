// Falar em vez de digitar. Quem transforma a voz em texto é o navegador ou o aparelho; aqui só chega o texto.
// No app instalado do iPhone o ditado do navegador pode abrir o microfone e não devolver nada, sem avisar.
// Por isso há um limite de espera, e a saída é o microfone do teclado, que escreve em qualquer campo.
import { h, icone } from "./elemento.js";

const Ouvinte = window.SpeechRecognition ?? window.webkitSpeechRecognition;
const SEM_RESPOSTA = 8000, SEM_COMECAR = 20000; // antes de começar, a pessoa pode estar lendo o pedido de permissão
const TECLADO = "Toque no campo e use o microfone do teclado.";
const juntar = (...partes) => partes.map((t) => t.trim()).filter(Boolean).join(" ");
let falhou = false; // já não funcionou nesta visita: vai direto ao teclado

// Devolve [botão, recado]. `aoMudar` é chamado a cada trecho ouvido, com o campo já preenchido.
export function ditado(campo, aoMudar) {
  let ouvinte = null, ativo = false, base = "", ouviu = false, relogio;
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
    clearTimeout(relogio);
    ouvinte?.stop(); // o fim da frase ainda pode chegar
    mostrar(texto);
  }
  function desistir(texto) { falhou = true; parar(texto); }
  function comecar() {
    if (!Ouvinte || falhou) { campo.focus(); mostrar(TECLADO); return; }
    campo.blur(); // com o teclado aberto, ele cobriria o botão
    ativo = true;
    ouviu = false;
    mostrar("Ouvindo...");
    vigiar(SEM_COMECAR);
    ouvir();
  }
  function vigiar(prazo) {
    clearTimeout(relogio);
    relogio = setTimeout(() => { if (ativo && !ouviu) desistir(`Não ouvi nada. ${TECLADO}`); }, prazo);
  }
  function ouvir() {
    let nestaVez = false;
    const este = ouvinte = new Ouvinte();
    base = campo.value;
    este.lang = "pt-BR";
    este.interimResults = true;
    este.continuous = !/Android/.test(navigator.userAgent); // no Android, contínuo repete as frases
    este.onstart = () => { if (este === ouvinte && ativo && !ouviu) vigiar(SEM_RESPOSTA); };
    este.onresult = (e) => {
      if (este !== ouvinte || !campo.isConnected) return;
      const texto = juntar(...[...e.results].map((r) => r[0].transcript));
      if (!texto) return;
      nestaVez = ouviu = true;
      campo.value = juntar(base, texto).slice(0, campo.maxLength > 0 ? campo.maxLength : undefined);
      campo.scrollTop = campo.scrollHeight;
      aoMudar();
    };
    este.onerror = ({ error }) => {
      if (este !== ouvinte || !ativo) return;
      if (error === "not-allowed") parar(`O microfone não foi liberado. ${TECLADO}`);
      else if (error === "network") parar("Sem internet para ouvir. Tente de novo.");
      else if (error !== "no-speech" && error !== "aborted") desistir(`Não deu para ouvir aqui. ${TECLADO}`);
    };
    // O navegador encerra sozinho nas pausas: segue ouvindo enquanto a pessoa estiver falando.
    este.onend = () => {
      if (este !== ouvinte || !ativo) return;
      if (nestaVez) ouvir(); else parar(ouviu ? "" : "Não ouvi nada. Toque em Falar e tente de novo.");
    };
    try { este.start(); } catch { desistir(`Não deu para ouvir aqui. ${TECLADO}`); }
  }
  function largar() { // fechou o pop-up, saiu do app ou começou a digitar: o microfone não fica aberto
    if (!ouvinte) return;
    const este = ouvinte;
    ouvinte = null;
    ativo = false;
    clearTimeout(relogio);
    este.abort();
    mostrar();
  }
  campo.addEventListener("input", largar);
  const aoSair = () => { if (!campo.isConnected) document.removeEventListener("visibilitychange", aoSair); if (document.hidden) largar(); };
  document.addEventListener("visibilitychange", aoSair);
  return [botao, recado, largar];
}
