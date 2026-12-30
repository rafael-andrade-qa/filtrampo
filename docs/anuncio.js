// O anúncio direto ao ponto, para quem vai trabalhar: o que faz, o que pedem e o que oferecem. Sem IA e sem texto novo:
// só escolhe e encurta trechos do próprio anúncio. O que não dá para reconhecer fica de fora; o anúncio inteiro está no link.
const simples = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9+#/ ]+/g, " ").replace(/\s+/g, " ").trim();

// A ordem importa: "requisitos desejáveis" é diferencial, e "sobre a vaga" não é atividade.
const TITULOS = [
  ["fora", /\b(sobre (nos|a empresa|o time|a oportunidade|a vaga)|quem somos|about (us|the company)|nossa (cultura|historia|missao)|nossos valores|diversidade|etapas|processo seletivo|hiring process|como se candidatar|equal opportunity|informacoes adicionais|additional information)\b/],
  ["extra", /\b(diferencia\w*|desejave\w*|nice to have|sera um plus|plus|preferred|bonus points|conta pontos)\b/],
  ["oferece", /\b(beneficios?|benefits|(o que|que) (nos )?(oferecemos|voce (vai )?(encontrar\w*|ganha))|oferecemos|what we offer|we offer|vantagens|perks|contam com|vem com a gente)\b/],
  ["faz", /\b(responsabilidades?|responsibilities|atividades|atribuicoes|o que voce (vai |ira )?(faz\w*|fara)|voce (vai|ira|sera)( ser)? (responsavel|atuar)|what you (ll|will) (do|be doing)|dia a dia|day to day|(seu|your|o) (papel|role|desafio|missao)|principais (desafios|entregas)|suas missoes)\b/],
  ["pede", /\b(requisitos?|requirements?|qualificac\w+|qualifications?|o que (nos )?(buscamos|esperamos|procuramos|voce precisa\w*)|(que )?voce precisa|what (we re|we are) looking for|what you (ll )?(need|bring)|perfil|conhecimentos( tecnicos)?|must have|hard skills|competencias|habilidades|experiencia necessaria|stack)\b/],
];
const CONDICAO = /^(horario|jornada|carga horaria|regime|contrato|contratacao|tipo de contrat\w+|modelo (de )?(trabalho|contrat\w+)|salario|remuneracao|faixa salarial|local( de trabalho)?|duracao|inicio)\b/;
const FAZER = /^(?!lugar|familiar|popular|particular|qualquer|mulher|prazer|poder )[a-z]{2,}(ar|er|ir|or)\b/;
const PEDIR = /^(experiencias?|vivencias?|conhecimentos?|dominio|solid[oa]s?|formacao|graduacao|ensino superior|certificac\w+|familiaridade|capacidade|ingles|nocoes|habilidade|boa comunicacao|experience|knowledge|proficiency|strong|familiarity|proven|bachelor)\b/;
// Propaganda e virtude genérica: não dizem nada sobre o trabalho.
const PROPAGANDA = /\b(apaixonad\w+|incrive\w+|propositos?|transformar (o mundo|vidas)|faca parte|venha|sonhos?|vestir a camisa|ambiente (dinamico|descontraido|inovador|colaborativo)|crescimento profissional|exposicao frequente|perfil empreendedor|dinamismo|proativ\w+|foco em resultados?|raciocinio logico|vontade de aprender|movid\w+ (por|a) desafios?|great place|passionate|fast paced|rockstar|remuneracao (diferenciada|competitiva|compativel)|originally posted)\b/;
const LIMITE = 150;
// Há anúncio que vem em um parágrafo só: cada frase ou item vira uma linha.
const emLinhas = (texto) => texto.split(/\n+/).flatMap((l) => l.length > 600 ? l.split(/;\s+|(?<=[.!?])\s+(?=[A-ZÀ-Ú])/) : [l]).map((l) => l.trim()).filter(Boolean);

function encurtar(texto) {
  let t = texto.replace(/[\p{Extended_Pictographic}\p{Emoji_Modifier}\u200d\ufe0f]/gu, "").replace(/^[\s•·●▪◦✔➡*–—-]+/u, "").replace(/^\d{1,2}[.)]\s+/, "").replace(/\s+/g, " ").replace(/[;,.\s]+$/, "").trim();
  if (t.length > LIMITE) t = t.split(/(?<=[a-zà-ú)]{2})\.\s+(?=[A-ZÀ-Ú])/)[0]; // a primeira frase
  if (t.length > LIMITE) t = `${t.slice(0, LIMITE).replace(/\s+\S*$/, "").replace(/[,;:(]+$/, "")}…`;
  return t && t[0].toUpperCase() + t.slice(1);
}

// O título de uma parte: linha curta, sem ponto final. "Requisitos: Java" já traz conteúdo e não é só título.
function parteDoTitulo(linha) {
  const [antes, depois = ""] = linha.split(/:(.*)/s), t = simples(antes);
  if (t.length > 70 || t.split(" ").length > 9 || /[.;,]$/.test(linha.trim()) || FAZER.test(t)) return null; // "Analisar requisitos" é tarefa
  // com muitas palavras depois do termo, é frase, e não título: "Atividades de teste em sistemas legados"
  const achada = TITULOS.find(([, padrao]) => { const m = padrao.exec(t); return m && t.slice(0, m.index).split(" ").length <= 4 && t.slice(m.index + m[0].length).trim().split(" ").length <= 4; });
  return achada ? { parte: achada[0], resto: depois.trim() } : null;
}

export function resumirAnuncio(descricao) {
  const partes = { faz: [], pede: [], extra: [], oferece: [], condicoes: [] }, vistos = new Set();
  const guardar = (parte, linha) => {
    const item = encurtar(linha), t = simples(item);
    if (t.length < 4 || vistos.has(t) || PROPAGANDA.test(t)) return;
    vistos.add(t);
    partes[parte].push(item);
  };
  let atual = null;
  for (const linha of emLinhas(descricao ?? "")) {
    const t = simples(linha.replace(/^[^\p{L}\d]+/u, "")), titulo = parteDoTitulo(linha);
    if (CONDICAO.test(t) && /:\s*\S/.test(linha) && linha.length <= LIMITE) { guardar("condicoes", linha); continue; }
    if (titulo) { atual = titulo.parte; if (titulo.resto && atual !== "fora") guardar(atual, titulo.resto); continue; }
    if (atual && atual !== "fora") {
      // parágrafo longo no meio da lista costuma ser texto da empresa
      if (linha.length > 420 || /:$/.test(linha)) continue;
      // "Auxílio Creche – Apoio para a educação dos filhos": o nome do benefício já diz
      if (atual === "oferece") { if (!/^para (o |a |os |as |voce|celebrar)/.test(t)) guardar(atual, linha.length > 60 ? linha.split(/\s+[–—]\s*|\s-\s/).slice(0, /^[^–—]{0,12}\s-\s/.test(linha) ? 2 : 1).join(" - ") : linha); }
      else guardar(atual, linha);
    } else if (linha.length <= 420) { // sem título reconhecido, vale o jeito da frase
      if (PEDIR.test(t)) guardar("pede", linha); else if (FAZER.test(t)) guardar("faz", linha);
    }
  }
  // Há anúncio que lista as tarefas em "Requisitos": o que começa com verbo é o que se faz.
  const tarefa = (item) => { const t = simples(item); return FAZER.test(t) && !/^(ter|ser|estar|possuir|saber|poder|residir|morar)\b/.test(t); };
  if (!partes.faz.length && partes.pede.filter(tarefa).length >= 3) {
    partes.faz = partes.pede.filter(tarefa);
    partes.pede = partes.pede.filter((item) => !tarefa(item));
  }
  return partes;
}
