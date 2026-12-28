// Volta para a tela de onde a pessoa veio; quem abriu o endereço direto vai para o início.
document.getElementById("voltar").addEventListener("click", (e) => {
  if (history.length > 1) { e.preventDefault(); history.back(); }
});
