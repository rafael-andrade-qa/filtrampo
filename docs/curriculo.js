// Lê o currículo em PDF no próprio aparelho e separa o texto em partes. Nada aqui usa a rede,
// fora carregar o leitor de PDF (pdf.js), que é servido junto do app.
// O leitor só copia o que está no arquivo; o que ele errar, a pessoa corrige na tela.

// Nome -> sinônimos. O formato é o que robo/regras.py usa para comparar com as vagas.
const HABILIDADES = {
  "Testes de API": ["testes de api", "teste de api", "testes de apis", "api testing", "apis rest", "api rest"],
  "Testes de contrato": ["testes de contrato", "teste de contrato", "contract testing"],
  "Testes E2E": ["e2e", "end to end", "ponta a ponta"],
  "Testes manuais": ["testes manuais", "teste manual", "testes funcionais", "testes exploratorios"],
  "Automação de testes": ["automacao de testes", "testes automatizados", "automacao de teste"],
  "Performance": ["testes de performance", "testes de carga", "teste de carga", "testes de desempenho", "teste de performance", "testes de estresse"],
  "Acessibilidade": ["testes de acessibilidade", "acessibilidade", "wcag"],
  "CI/CD": ["ci cd", "integracao continua", "pipelines", "esteira"],
  "Metodologias ágeis": ["scrum", "kanban", "metodologias ageis", "agile"],
  "IA aplicada a QA": ["inteligencia artificial", "ia generativa", "chatgpt", "claude", "copilot"],
  "Banco de dados": ["sql", "sql server", "mysql", "postgresql", "postgres", "banco de dados", "bancos de dados"],
  "Docker e contêineres": ["docker", "containers", "conteineres"],
  "Cypress": ["cypress"], "Playwright": ["playwright"], "Selenium": ["selenium", "webdriver"], "Appium": ["appium"], "Robot Framework": ["robot framework"],
  "Postman": ["postman"], "RestAssured": ["rest assured", "restassured"], "SoapUI": ["soapui", "soap ui"], "Cucumber": ["cucumber", "bdd", "gherkin"],
  "K6": ["k6"], "JMeter": ["jmeter"], "Gatling": ["gatling"],
  "Jenkins": ["jenkins"], "GitHub Actions": ["github actions"], "Kubernetes": ["kubernetes", "k8s"], "SonarQube": ["sonarqube", "sonar"], "Jira": ["jira"],
  "MongoDB": ["mongodb", "mongo"], "Kafka": ["kafka"], "SAP": ["sap"],
  "Python": ["python"], "Java": ["java"], "JavaScript": ["javascript"], "TypeScript": ["typescript"], "Ruby": ["ruby"], "C#": ["c#"],
  "AWS": ["aws", "amazon web services"], "Azure": ["azure", "azure devops"], "GCP": ["gcp", "google cloud"],
  "Certificação ISTQB": ["istqb", "ctfl", "bstqb"],
};

// Igual a robo/texto.py.
export const normalizar = (t) => (t ?? "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9+#]+/g, " ").trim();
const compacto = (t) => normalizar(t).replaceAll(" ", "");

export function vazio() {
  return { nome: "", titulo: "", contato: [], resumo: [], competencias: [], ferramentas: [], experiencias: [], formacao: [] };
}

// ---------------------------------------------------------------- habilidades

function anos(periodo) {
  const [de, ate] = periodo.match(/\d{4}/g) ?? [];
  if (!de) return "";
  return ATUAL.test(periodo) ? `, desde ${de}` : ate && ate !== de ? `, ${de} a ${ate}` : `, ${de}`;
}

function comprovar(sinonimos, c) {
  const padrao = new RegExp(`\\b(${sinonimos.map((s) => normalizar(s).replaceAll("+", "\\+")).join("|")})(?![a-z0-9+#])`);
  const cita = (...textos) => textos.flat().some((t) => padrao.test(normalizar(t)));
  const onde = c.experiencias.filter((e) => cita(e.cargo, e.texto, e.itens));
  if (onde.length) return { situacao: "atende", prova: [...new Set(onde.map((e) => `${e.empresa || e.cargo}${anos(e.periodo)}`))].slice(0, 2).join("; ") };
  if (cita(c.competencias, c.ferramentas.flatMap((g) => [g.grupo, ...g.itens]))) return { situacao: "parcial", prova: "Só na lista de ferramentas" };
  if (cita(c.titulo, c.resumo, c.formacao)) return { situacao: "parcial", prova: "Só no resumo ou na formação" };
  return { situacao: "falta", prova: "Não consta no currículo" };
}

// O que não mudou de um currículo para o outro fica como estava, com os ajustes já feitos.
export function atualizarHabilidades(atuais, antes, depois) {
  const conhecidas = new Set(atuais.flatMap((h) => [h.nome, ...(h.sinonimos ?? [])].map(normalizar)));
  const novas = Object.entries(HABILIDADES).filter(([nome, s]) => ![nome, ...s].some((t) => conhecidas.has(normalizar(t))))
    .map(([nome, sinonimos]) => ({ nome, sinonimos, ...comprovar(sinonimos, depois) }));
  return [...atuais.map((h) => {
    const sinonimos = h.sinonimos?.length ? h.sinonimos : [h.nome];
    const agora = comprovar(sinonimos, depois), era = antes && comprovar(sinonimos, antes);
    return era && era.situacao === agora.situacao && era.prova === agora.prova ? h : { ...h, sinonimos, ...agora };
  }), ...novas];
}

// ---------------------------------------------------------------- texto em partes

const TITULOS = {
  contato: "contato contatos contact dadospessoais informacoespessoais informacoesdecontato",
  resumo: "resumo resumoprofissional sobre sobremim perfil perfilprofissional objetivo objetivoprofissional resumodequalificacoes summary about aboutme profile",
  competencias: "competencias principaiscompetencias habilidades competenciastecnicas habilidadestecnicas competenciasehabilidades habilidadesecompetencias conhecimentos conhecimentostecnicos qualificacoes skills topskills hardskills softskills technicalskills",
  ferramentas: "ferramentas tecnologias ferramentasetecnologias tecnologiaseferramentas stack tools",
  experiencias: "experiencia experiencias experienciaprofissional experienciasprofissionais historicoprofissional experience workexperience professionalexperience",
  formacao: "formacao formacaoacademica educacao escolaridade education cursos cursosecertificacoes cursoscomplementares certificacoes certificados certifications licencasecertificacoes formacaoecertificacoes formacaocomplementar",
  idiomas: "idiomas linguas languages",
  outros: "projetos projects publicacoes premios honorsawards interesses hobbies referencias informacoesadicionais informacoescomplementares voluntariado atividadescomplementares",
};
const SECAO_DE = new Map(Object.entries(TITULOS).flatMap(([s, nomes]) => nomes.split(" ").map((n) => [n, s])));

const MES = "(?:(?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez|feb|apr|may|aug|sep|oct|dec)[a-zç]*\\.?\\s*(?:de\\s+|/\\s*)?|\\d{1,2}/)?";
const ATUAL = /\b(atual|atualmente|presente|present|hoje|momento|current)\b/i;
const PERIODO = new RegExp(`\\(?\\b${MES}\\d{4}\\s*(?:-|–|—|\\ba\\b|\\baté\\b|\\bto\\b)\\s*(?:(?:o\\s+)?(?:atual(?:mente)?|presente|present|hoje|momento|current)\\b|${MES}\\d{4}\\b)\\)?`, "i");
const DURACAO = /\(?\b(?:\d+\s*(?:anos?|years?|yrs?)(?:\s*(?:e\s+)?\d+\s*(?:m[eê]s(?:es)?|months?|mos?))?|\d+\s*(?:m[eê]s(?:es)?|months?|mos?)|menos de um ano)\b\)?/i;
const MARCADOR = /^\s*(?:[•●▪◦‣·○■□➢➤✓✔*\uf0a7\uf0b7\uf0d8-]|[–—](?=\s))\s*/;
const CARGO = /\b(analista|analyst|engenheir|engineer|qa|tester|testador|sdet|desenvolvedor|developer|programador|estagi|intern|trainee|assistente|auxiliar|tecnic|consultor|coordenador|gerente|manager|lider|lead|especialista|specialist|arquitet|diretor|supervisor|atendente|vendedor|professor|suporte|quality|jovem aprendiz|scrum master|product owner)/;
const CONTATO = /@|https?:|www\.|linkedin|github\.com|\(?\d{2}\)?\s*9?\d{4}[-.\s]?\d{4}/i;
const LUGAR = /\b(brasil|brazil|remoto|h[ií]brido|presencial)\b|[,/-]\s*[A-Z]{2}$/i;
const RODAPE = /^(?:(?:page|p[aá]gina)\s+)?\d+(?:\s*(?:of|de|\/)\s*\d+)?$/i;

const limpo = (t) => t.replace(/\s+/g, " ").trim();
const semMarcador = (t) => limpo(t.replace(MARCADOR, ""));
const unicos = (itens) => { const vistos = new Set(); return itens.filter((i) => i && !vistos.has(normalizar(i)) && vistos.add(normalizar(i))); };
const separarItens = (t) => t.split(/[;|•●▪·\t]|,(?![^(]*\))/).map((i) => semMarcador(i).replace(/\.$/, "")).filter(Boolean);

// Junta as linhas que o PDF quebrou só por falta de espaço.
function paragrafos(linhas) {
  const saida = [];
  let anterior;
  for (const l of linhas) {
    const comMarca = MARCADOR.test(l.texto);
    const perto = anterior && (l.pagina === anterior.pagina ? anterior.y - l.y < l.tamanho * 1.9 : !/[.;:!?]$/.test(anterior.texto));
    const partida = anterior && /\w-$/.test(anterior.texto);
    const continua = perto && !comMarca && l.estilo === anterior.estilo && (partida || (anterior.cheia && !l.recuo === !anterior.recuo));
    if (continua) saida.at(-1).texto += (partida ? "" : " ") + l.texto;
    else saida.push({ texto: l.texto, marcado: comMarca || Boolean(l.recuo) });
    anterior = l;
  }
  return saida;
}

function lerExperiencias(linhas) {
  const datas = linhas.flatMap((l, i) => PERIODO.test(l.texto) && l.texto.length < 160 && !MARCADOR.test(l.texto) ? [i] : []);
  if (!datas.length) return [];
  // Muitos PDFs desenham o marcador em vez de escrevê-lo: sobra só o recuo do tópico.
  const margem = Math.min(...datas.map((i) => linhas[i].x));
  for (const l of linhas) l.recuo = l.x > margem + 6 && l.x < margem + 60;
  const pesos = {};
  for (const l of linhas) pesos[l.estilo] = (pesos[l.estilo] ?? 0) + l.texto.length;
  const corpo = Object.entries(pesos).sort((a, b) => b[1] - a[1])[0][0];
  // O primeiro cargo mostra o padrão do arquivo: quantas linhas vêm antes da data e se têm letra própria.
  const antes = Math.min(datas[0], 3);
  const comEstilo = linhas.slice(datas[0] - antes, datas[0] + 1).some((l) => l.estilo !== corpo);
  const soDuracao = (t) => DURACAO.test(t) && !limpo(t.replace(DURACAO, ""));
  const deTitulo = (l) => l && !MARCADOR.test(l.texto) && !l.recuo && !PERIODO.test(l.texto) && l.texto.length < 100
    && (soDuracao(l.texto) || (comEstilo ? l.estilo !== corpo : !/[.;:]$/.test(l.texto)));

  const blocos = datas.map((i, n) => {
    let inicio = i;
    const limite = n ? datas[n - 1] + 1 : 0;
    while (inicio > limite && i - inicio < (comEstilo ? 3 : antes) && deTitulo(linhas[inicio - 1])) inicio--;
    return { i, inicio, fim: i + 1 };
  });
  let empresaAnterior = "";
  return blocos.map((b, n) => {
    const data = linhas[b.i].texto, periodo = data.match(PERIODO)[0];
    const partes = (t) => t.replace(DURACAO, " ").split(/\t|\s[|·•–—-]\s|\s@\s/).map((p) => limpo(p).replace(/^[\s,|·–—-]+|[\s,|·–—(-]+$/g, "")).filter(Boolean);
    const topo = [...linhas.slice(b.inicio, b.i).map((l) => l.texto), data.replace(periodo, "\t")].flatMap(partes);
    const fim = blocos[n + 1]?.inicio ?? linhas.length;
    while (topo.length < 2 && b.fim < fim && b.fim - b.i < 3 && deTitulo(linhas[b.fim]) && !LUGAR.test(linhas[b.fim].texto)) topo.push(...partes(linhas[b.fim++].texto));
    const cargo = topo.find((p) => CARGO.test(normalizar(p))) ?? "";
    const resto = topo.filter((p) => p !== cargo);
    // Dois cargos na mesma empresa: o nome dela aparece só uma vez no arquivo.
    const empresa = resto.find((p) => !LUGAR.test(p)) ?? resto[0] ?? (cargo ? empresaAnterior : "");
    empresaAnterior = empresa || empresaAnterior;
    const depois = linhas.slice(b.fim, fim);
    if (depois[0] && depois[0].texto.length < 70 && LUGAR.test(depois[0].texto) && !/\.$/.test(depois[0].texto) && !MARCADOR.test(depois[0].texto)) depois.shift();
    const e = { empresa, cargo, periodo: limpo(periodo.replace(/^\(|\)$/g, "")), texto: [], itens: [] };
    for (const p of paragrafos(depois)) {
      if (p.marcado) e.itens.push(...p.texto.split("\t").map(semMarcador).filter(Boolean));
      else e.texto.push(limpo(p.texto));
    }
    return e;
  });
}

function lerTopo(linhas, c) {
  if (!linhas.length) return;
  const maior = Math.max(...linhas.slice(0, 6).map((l) => l.tamanho));
  const indice = linhas.findIndex((l) => l.tamanho === maior && !CONTATO.test(l.texto));
  const sobra = [];
  if (indice >= 0 && !c.nome) c.nome = limpo(linhas[indice].texto);
  for (const p of paragrafos(linhas.filter((_, i) => i !== indice))) {
    if (CONTATO.test(p.texto) || (p.texto.length < 70 && LUGAR.test(p.texto) && !CARGO.test(normalizar(p.texto)))) c.contato.push(...p.texto.split(/[|·•\t]/).map(limpo).filter(Boolean));
    else sobra.push(limpo(p.texto));
  }
  if (!c.titulo) c.titulo = sobra.shift() ?? "";
  c.resumo.push(...sobra);
}

function lerLista(linhas, c, secao) {
  for (const { texto } of paragrafos(linhas)) {
    const [, grupo, itens] = texto.match(/^([^:]{2,50}):\s*(.+)$/s) ?? [];
    if (grupo) c.ferramentas.push({ grupo: semMarcador(grupo), itens: unicos(separarItens(itens)) });
    // Um tópico é uma competência só, mesmo com vírgulas.
    else if (secao === "competencias") c.competencias.push(...(MARCADOR.test(texto) && !/[\t|]/.test(texto) ? [semMarcador(texto).replace(/[;.]$/, "")] : separarItens(texto)));
    else {
      const geral = c.ferramentas.find((g) => g.grupo === "Ferramentas") ?? c.ferramentas[c.ferramentas.push({ grupo: "Ferramentas", itens: [] }) - 1];
      geral.itens = unicos([...geral.itens, ...separarItens(texto)]);
    }
  }
}

// O PDF do LinkedIn cola as linhas do resumo ("...qualidade.Tenho", "testes;- Testes"). Separa de novo e,
// se o resumo trouxer títulos como "Ferramentas", leva cada trecho para a parte certa.
function lerResumo(textos, c) {
  const pedacos = textos.flatMap((t) => t.replace(/([.;:!?])(?=-\s?[A-ZÀ-Ú]|[A-ZÀ-Ú][a-zà-ú])|([a-zà-ú)])(?=- [A-ZÀ-Ú])/g, "$1$2\n").split("\n")).flatMap((t) => {
    for (const m of t.matchAll(/(?<=[a-zà-ú])(?=[A-ZÀ-Ú])/g)) if (SECAO_DE.has(compacto(t.slice(0, m.index)))) return [t.slice(0, m.index), t.slice(m.index)];
    return [t];
  }).map(limpo).filter(Boolean);
  let secao = "resumo";
  for (const p of pedacos) {
    const nova = p.length < 60 && SECAO_DE.get(compacto(p));
    if (nova) secao = nova;
    else if (secao === "competencias" || secao === "ferramentas") lerLista([{ texto: p }], c, secao);
    else c.resumo.push(semMarcador(p));
  }
}

// colunas: a principal primeiro. Cada linha: { texto, x, y, tamanho, estilo, pagina, cheia }.
// Devolve o currículo e os títulos das partes que ficaram de fora.
export function montar(colunas) {
  const c = vazio(), fora = [];
  for (const linhas of colunas) {
    const secoes = [{ nome: "topo", linhas: [] }];
    for (const l of linhas) {
      const nome = l.texto.length < 60 && SECAO_DE.get(compacto(l.texto));
      if (nome) { secoes.push({ nome, linhas: [] }); if (nome === "outros") fora.push(limpo(l.texto)); } else secoes.at(-1).linhas.push(l);
    }
    for (const { nome, linhas: dela } of secoes) {
      const textos = () => paragrafos(dela).map((p) => semMarcador(p.texto));
      if (nome === "topo") lerTopo(dela, c);
      else if (nome === "contato") c.contato.push(...textos().flatMap((t) => t.split(/\s[|·•]\s/)).map((t) => limpo(t.replace(/\((linkedin|mobile|home|work|celular)\)/i, ""))));
      else if (nome === "resumo") lerResumo(paragrafos(dela).map((p) => p.texto), c);
      else if (nome === "formacao") c.formacao.push(...textos());
      else if (nome === "idiomas") { if (dela.length) c.formacao.push(`Idiomas: ${textos().join(", ")}`); }
      else if (nome === "experiencias") c.experiencias.push(...lerExperiencias(dela));
      else if (nome !== "outros") lerLista(dela, c, nome);
    }
  }
  c.contato = unicos(c.contato);
  c.competencias = unicos(c.competencias);
  return { curriculo: c, fora };
}

// ---------------------------------------------------------------- PDF em linhas

// Agrupa por altura; um vão grande na mesma linha vira tabulação.
function emLinhas(itens, pagina) {
  const grupos = [];
  for (const i of [...itens].sort((a, b) => b.y - a.y || a.x - b.x)) {
    const g = grupos.at(-1);
    if (g && Math.abs(g.y - i.y) < Math.max(g.tamanho, i.tamanho) * 0.4) { g.itens.push(i); g.tamanho = Math.max(g.tamanho, i.tamanho); } else grupos.push({ y: i.y, tamanho: i.tamanho, itens: [i] });
  }
  const linhas = grupos.map((g) => {
    g.itens.sort((a, b) => a.x - b.x);
    let texto = "", fim = null;
    for (const i of g.itens) {
      const vao = fim === null ? 0 : i.x - fim;
      const soMarcador = MARCADOR.test(texto) && !texto.replace(MARCADOR, "");
      texto += (fim === null ? "" : vao > g.tamanho * 2.5 && !soMarcador ? "\t" : vao > g.tamanho * 0.15 ? " " : "") + i.texto;
      fim = i.x + i.largura;
    }
    const maior = g.itens.reduce((a, b) => b.texto.length > a.texto.length ? b : a);
    return { texto: texto.replace(/ *\t */g, "\t").replace(/ +/g, " ").trim(), x: g.itens[0].x, fim, y: g.y, tamanho: Math.round(maior.tamanho * 2) / 2,
      estilo: `${maior.fonte}/${Math.round(maior.tamanho * 2) / 2}`, pagina };
  }).filter((l) => l.texto && !RODAPE.test(l.texto));
  return linhas;
}

function marcarCheias(linhas) {
  if (!linhas.length) return linhas;
  const direita = Math.max(...linhas.map((l) => l.fim)), esquerda = Math.min(...linhas.map((l) => l.x));
  for (const l of linhas) l.cheia = l.fim > direita - (direita - esquerda) * 0.2;
  return linhas;
}

// Procura uma faixa vertical vazia que separe duas colunas. Datas alinhadas à direita não contam como coluna.
function acharDivisa(itens, largura, sugerida) {
  const caracteres = (l) => l.reduce((s, i) => s + i.texto.length, 0);
  const serve = (x, minimo) => {
    const esq = itens.filter((i) => i.x + i.largura <= x), dir = itens.filter((i) => i.x >= x);
    const cruzam = itens.length - esq.length - dir.length;
    const linhasEsq = emLinhas(esq), linhasDir = emLinhas(dir);
    // Uma lateral curta só conta como coluna se tiver um título próprio, como "Contato".
    const temTitulo = [linhasEsq, linhasDir].every((c) => c.length > 1) && [linhasEsq, linhasDir].some((c) => c.length < minimo && c.some((l) => SECAO_DE.has(compacto(l.texto))));
    if (cruzam > itens.length * 0.1 || (Math.min(linhasEsq.length, linhasDir.length) < minimo && !temTitulo)) return null;
    if (linhasDir.filter((l) => /\d{4}/.test(l.texto) && l.texto.length < 45).length > linhasDir.length * 0.4) return null;
    const menor = Math.min(caracteres(esq), caracteres(dir));
    return { x, cruzam, vao: Math.min(...dir.map((i) => i.x)) - Math.max(...esq.map((i) => i.x + i.largura)), menor, temTitulo };
  };
  if (sugerida) { const s = serve(sugerida, 1); if (s && !s.cruzam) return sugerida; }
  const total = caracteres(itens);
  const opcoes = [];
  for (let x = largura * 0.22; x < largura * 0.78; x += 4) { const s = serve(x, 6); if (s && (s.temTitulo || s.menor > total * 0.06) && s.vao > 6) opcoes.push(s); }
  return opcoes.sort((a, b) => a.cruzam - b.cruzam || b.vao - a.vao)[0]?.x ?? null;
}

// paginas: [{ largura, itens: [{ texto, x, y, largura, tamanho, fonte }] }]
export function emColunas(paginas) {
  const principal = [], lateral = [];
  let divisa = null;
  paginas.forEach(({ largura, itens }, n) => {
    const x = itens.length > 5 ? acharDivisa(itens, largura, divisa) : null;
    if (!x) { principal.push(...marcarCheias(emLinhas(itens, n))); return; }
    divisa = x;
    const esq = itens.filter((i) => i.x + i.largura <= x), dir = itens.filter((i) => i.x >= x), cruzam = itens.filter((i) => i.x < x && i.x + i.largura > x);
    const peso = (l) => l.reduce((s, i) => s + i.texto.length, 0);
    const [grande, pequena] = peso(esq) > peso(dir) ? [esq, dir] : [dir, esq];
    const coluna = marcarCheias(emLinhas(grande, n));
    principal.push(...[...coluna, ...emLinhas(cruzam, n)].sort((a, b) => b.y - a.y));
    lateral.push(...marcarCheias(emLinhas(pequena, n)));
  });
  return [principal, lateral];
}

const MAXIMO_MB = 10, MAXIMO_DE_PAGINAS = 15;

export async function lerPdf(arquivo) {
  if (arquivo.size > MAXIMO_MB * 1024 * 1024) throw new Error(`O arquivo passa de ${MAXIMO_MB} MB.`);
  const data = new Uint8Array(await arquivo.arrayBuffer());
  if (!new TextDecoder("latin1").decode(data.slice(0, 1024)).includes("%PDF-")) throw new Error("Esse arquivo não é um PDF.");
  let pdfjs;
  try { pdfjs = await import("./pdfjs/pdf.min.mjs"); } catch { throw new Error("Não deu para carregar o leitor de PDF. Confira a internet e tente de novo."); }
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("./pdfjs/pdf.worker.min.mjs", import.meta.url).href;
  const tarefa = pdfjs.getDocument({ data, isEvalSupported: false, disableFontFace: true, useSystemFonts: false, useWasm: false, verbosity: 0 });
  try {
    const pdf = await tarefa.promise;
    if (pdf.numPages > MAXIMO_DE_PAGINAS) throw new Error(`O PDF tem mais de ${MAXIMO_DE_PAGINAS} páginas.`);
    const paginas = [];
    for (let n = 1; n <= pdf.numPages; n++) {
      const pagina = await pdf.getPage(n);
      const { items } = await pagina.getTextContent();
      paginas.push({ largura: pagina.view[2] - pagina.view[0], itens: items.filter((i) => i.str?.trim()).map((i) => ({
        texto: i.str, x: i.transform[4], y: i.transform[5], largura: i.width, tamanho: Math.hypot(i.transform[2], i.transform[3]) || i.height, fonte: i.fontName })) });
    }
    if (paginas.flatMap((p) => p.itens).reduce((s, i) => s + i.texto.trim().length, 0) < 80) throw new Error("Esse PDF é uma imagem, sem texto para ler. Exporte de novo pelo Word, Google Docs ou LinkedIn.");
    return montar(emColunas(paginas));
  } catch (e) {
    if (e?.name === "PasswordException") throw new Error("Esse PDF tem senha. Salve uma cópia sem senha e tente de novo.");
    if (e?.name === "InvalidPDFException") throw new Error("Esse PDF está danificado. Exporte de novo e tente outra vez.");
    throw e;
  } finally { tarefa.destroy(); }
}
