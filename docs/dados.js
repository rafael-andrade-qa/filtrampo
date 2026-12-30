// Acesso aos dados: Supabase quando configurado, exemplos quando não.
import { SUPABASE_URL, SUPABASE_CHAVE_PUBLICA } from "./config.js";

const CHAVE_SESSAO = "vagas-qa-sessao";
// A data de docs/privacidade.html. Ao mudar, o app pede o aceite de novo a todos.
const POLITICA = "2027-01-04";
// O que o cadastro e o currículo já respondem, para não perguntar de novo. As regras são as de ja_informado, em robo/candidatura.py.
const INGLES_DO_CADASTRO = { nao: "Não falo", le: "Intermediário", conversa: "Intermediário" };
export function jaInformado({ pisos, ingles, cidade, niveis, contato, formacao, competencias } = {}) {
  const contatos = (contato ?? []).map((c) => c.trim()), sabido = {};
  const anotar = (chave, valor) => { if (valor) sabido[`dado:${chave}`] = valor; };
  anotar("telefone", contatos.find((c) => /^\+?[\d\s().-]{10,20}$/.test(c)));
  anotar("cidade", [cidade?.trim() ?? "", ...contatos].find((c) => /^[^\d,/]{3,40}[,/-]\s*[A-Z]{2}$/.test(c)));
  const github = contatos.find((c) => /github\.com\//i.test(c));
  anotar("github", github && (/^http/i.test(github) ? github : `https://${github}`));
  const texto = [...(formacao ?? []), ...(competencias ?? [])].join("\n").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const nivel = texto.match(/\bingles[^a-z0-9\n]{1,4}(?:nivel )?(basico|intermediario|avancado|fluente)\b/)?.[1];
  anotar("ingles", { basico: "Básico", intermediario: "Intermediário", avancado: "Avançado", fluente: "Fluente" }[nivel] ?? INGLES_DO_CADASTRO[ingles]);
  for (const contrato of ["PJ", "CLT"]) {
    const valores = Object.fromEntries((niveis ?? []).map((n) => [n, pisos?.[n]?.[contrato]]).filter(([, v]) => v >= 1000 && v <= 99999));
    if (Object.keys(valores).length) anotar(`pretensao_${contrato.toLowerCase()}`, valores);
  }
  return sabido;
}
// Respostas prontas que todo formulário pede. As outras só viram pendência quando uma vaga pergunta.
export const ESSENCIAIS = ["dado:telefone", "dado:cidade"];
export const faltamRespostas = (linhas, sabido) => linhas.filter((l) => !l.resposta && !l.dispensada && !sabido[l.chave]).length
  + ESSENCIAIS.filter((c) => !sabido[c] && !linhas.some((l) => l.chave === c)).length;
// A pergunta do Muse sobre uma vaga só: "vaga:<id>:<pergunta>". O começo é o mesmo de robo/fila.py. Não é resposta pronta.
const eDuvida = (l) => l.chave.startsWith("vaga:");
export const duvidasDe = (lista, id) => lista.filter((l) => l.chave.startsWith(`vaga:${id}:`) && !l.resposta && !l.dispensada);
export const grave = (v) => v.avisos.find((a) => a.grave);
// Vaga que já pode vir marcada para aprovar: nota alta, anúncio lido e nenhum alerta grave.
const NOTA_ALTA = 4;
export const confiavel = (v) => v.status === "nova" && !v.preliminar && v.nota >= NOTA_ALTA && !grave(v);

export class PrecisaEntrar extends Error {}
const buscar = (endereco, opcoes) => fetch(endereco, opcoes).catch(() => { throw new Error("Sem conexão. Tente de novo."); });

class Supabase {
  exemplo = false;
  constructor() {
    try { this.sessao = JSON.parse(localStorage.getItem(CHAVE_SESSAO)); } catch { this.sessao = null; }
  }
  #guardar(s) {
    this.sessao = s && { token: s.access_token, renovar: s.refresh_token, vence: Date.now() + (s.expires_in - 60) * 1000 };
    try { s ? localStorage.setItem(CHAVE_SESSAO, JSON.stringify(this.sessao)) : localStorage.removeItem(CHAVE_SESSAO); } catch { /* sem armazenamento: vale só nesta aba */ }
  }
  async #autenticar(tipo, corpo) {
    const r = await buscar(`${SUPABASE_URL}/auth/v1/token?grant_type=${tipo}`, {
      method: "POST", headers: { apikey: SUPABASE_CHAVE_PUBLICA, "Content-Type": "application/json" }, body: JSON.stringify(corpo),
    });
    if (r.status === 429) throw new Error("Muitas tentativas. Espere alguns minutos.");
    if (r.status >= 400 && r.status < 500) {
      if (tipo === "refresh_token") this.#guardar(null); // senha errada não encerra uma sessão aberta
      const { error_code: codigo } = await r.json().catch(() => ({}));
      if (codigo === "email_not_confirmed") throw new PrecisaEntrar("Confirme seu e-mail pelo link que enviamos.");
      throw new PrecisaEntrar("E-mail ou senha não conferem.");
    }
    if (!r.ok) throw new Error("O serviço não respondeu. Tente de novo.");
    this.#guardar(await r.json());
  }
  entrar(email, senha) { return this.#autenticar("password", { email, password: senha }); }
  sair() { this.#guardar(null); }
  get entrou() { return Boolean(this.sessao); }
  get email() {
    try { return JSON.parse(atob(this.sessao.token.split(".")[1].replaceAll("-", "+").replaceAll("_", "/"))).email ?? ""; } catch { return ""; }
  }
  // Quem abre ou fecha o cadastro é a configuração do Supabase, não o app.
  async cadastroAberto() {
    try {
      const r = await fetch(`${SUPABASE_URL}/auth/v1/settings`, { headers: { apikey: SUPABASE_CHAVE_PUBLICA } });
      return r.ok && (await r.json()).disable_signup === false;
    } catch { return false; }
  }
  // Devolve true se a pessoa já entrou, ou false se falta confirmar o e-mail. O aceite é gravado pelo banco (supabase/aceites.sql).
  async criarConta(email, senha) {
    const r = await buscar(`${SUPABASE_URL}/auth/v1/signup?redirect_to=${encodeURIComponent(new URL("./", location.href).href)}`, {
      method: "POST", headers: { apikey: SUPABASE_CHAVE_PUBLICA, "Content-Type": "application/json" }, body: JSON.stringify({ email, password: senha, data: { politica: POLITICA } }),
    });
    const s = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error({ signup_disabled: "O cadastro está fechado no momento.", weak_password: "Senha fraca. Use uma mais longa.", email_address_invalid: "Este e-mail não é válido.",
      user_already_exists: "Não deu para criar. Se você já tem conta, entre com sua senha." }[s.error_code] ?? (r.status === 429 ? "Muitas tentativas. Espere alguns minutos." : "Não deu para criar a conta. Tente de novo."));
    if (!s.access_token) return false;
    this.#guardar(s);
    return true;
  }
  async situacao() {
    const [aceites, cadastros] = await Promise.all([this.#pedir("GET", `aceites?select=versao&versao=eq.${POLITICA}`), this.#pedir("GET", "cadastros?select=nome:curriculo-%3E%3Enome")]);
    return { aceitou: aceites.length > 0, temCadastro: cadastros.length > 0, temCurriculo: Boolean(cadastros[0]?.nome) };
  }
  aceitar() { return this.#pedir("POST", "aceites?on_conflict=user_id,versao", [{ versao: POLITICA }], "resolution=ignore-duplicates,return=minimal"); }
  // O banco só aceita se a senha foi digitada há pouco (supabase/excluir_conta.sql).
  async excluirConta(senha) {
    await this.#token();
    try { await this.#autenticar("password", { email: this.email, password: senha }); } catch (e) {
      throw e instanceof PrecisaEntrar ? new Error("A senha não confere. Nada foi apagado.") : e;
    }
    await this.#pedir("POST", "rpc/excluir_conta", {});
    this.#guardar(null);
  }
  async cadastro() {
    const [linhas, grupos] = await Promise.all([this.#pedir("GET", "cadastros?select=*"), this.#pedir("GET", "vagas_afirmativas?select=grupos")]);
    return { linha: linhas[0] ?? null, grupos: grupos[0]?.grupos ?? [] };
  }
  // Recebe só o que mudou; no primeiro cadastro, recebe tudo.
  // Sem grupos, a resposta sensível é apagada do banco, não só esvaziada.
  async salvarCadastro({ grupos, ...campos }, primeiro) {
    const agora = new Date().toISOString(), juntar = "resolution=merge-duplicates,return=minimal";
    if (grupos?.length) await this.#pedir("POST", "vagas_afirmativas?on_conflict=user_id", [{ grupos, autorizado_em: agora }], juntar);
    else if (grupos) await this.#pedir("DELETE", "vagas_afirmativas?user_id=not.is.null");
    if (primeiro) await this.#pedir("POST", "cadastros?on_conflict=user_id", [{ ...campos, atualizado_em: agora }], juntar);
    else if (Object.keys(campos).length) await this.#pedir("PATCH", "cadastros?user_id=not.is.null", { ...campos, atualizado_em: agora });
  }
  async #token() {
    if (!this.sessao) throw new PrecisaEntrar();
    if (Date.now() > this.sessao.vence) {
      this.renovando ??= this.#autenticar("refresh_token", { refresh_token: this.sessao.renovar }).finally(() => { this.renovando = null; });
      await this.renovando;
    }
    return this.sessao.token;
  }
  async #pedir(metodo, caminho, corpo, prefer = "return=minimal") {
    const envio = corpo && JSON.stringify(corpo);
    const r = await buscar(`${SUPABASE_URL}/rest/v1/${caminho}`, {
      method: metodo,
      headers: { apikey: SUPABASE_CHAVE_PUBLICA, Authorization: `Bearer ${await this.#token()}`, "Content-Type": "application/json", Prefer: prefer },
      body: envio,
      // termina de gravar mesmo se a pessoa fechar a página; o navegador limita isso a 64 KB
      keepalive: Boolean(envio) && envio.length < 20000,
    });
    if (r.status === 401) { this.#guardar(null); throw new PrecisaEntrar(); }
    if (!r.ok) throw new Error(`Não deu para concluir. Tente de novo (erro ${r.status}).`);
    const texto = await r.text();
    return texto ? JSON.parse(texto) : null;
  }
  async carregar() {
    const [vagas, perguntas, robo, [nota], prontas, candidaturas, [cadastro]] = await Promise.all([
      this.#pedir("GET", "vagas?select=*&status=neq.pulada&order=criada_em.desc&limit=1000"),
      this.#pedir("GET", "perguntas?select=*&anos=is.null&order=habilidade"),
      this.#pedir("GET", "robo?select=*"),
      this.#pedir("GET", "avaliacoes?select=perguntas:resultado-%3Eperguntas,respostas"),
      this.#respostas(),
      this.candidaturas(),
      this.#pedir("GET", "cadastros?select=pisos,ingles,cidade,niveis,contato:curriculo-%3Econtato,formacao:curriculo-%3Eformacao,competencias:curriculo-%3Ecompetencias"),
    ]);
    const faltaNaNota = (nota?.perguntas ?? []).some((p) => !nota.respostas.some((x) => x.pergunta === p.pergunta));
    // vaga encerrada e vaga afirmativa de grupo que a pessoa não marcou não aparecem em lugar nenhum
    const oculta = (v) => v.status === "descartada" && /^Vaga (exclusiva|afirmativa|encerrada)\b/.test(v.motivo ?? "");
    return { vagas: vagas.filter((v) => !oculta(v)), perguntas, falta: faltaNaNota || faltamRespostas(prontas.filter((l) => !eDuvida(l)), jaInformado(cadastro)) > 0, candidaturas, duvidas: prontas.filter(eDuvida), robo: robo[0] ?? { pausado: false } };
  }
  mudar(ids, campos) { return this.#pedir("PATCH", `vagas?id=in.(${ids.map(encodeURIComponent).join(",")})`, campos); }
  // O computador da busca atende o pedido, preenche e conta em que ponto está (robo/__main__.py, atender_candidatura).
  candidaturas() { return this.#pedir("GET", "candidaturas?select=vaga_id,situacao,faltam,recado,pedida_em"); }
  // O que foi respondido e o que mudou no currículo. Só é lido quando a pessoa abre.
  async resumo(id) { return (await this.#pedir("GET", `candidaturas?select=resumo&vaga_id=eq.${encodeURIComponent(id)}`))[0]?.resumo ?? null; }
  pedirCandidatura(id) {
    return this.#pedir("POST", "candidaturas?on_conflict=vaga_id", [{ vaga_id: id, situacao: "pedida", faltam: 0, recado: null, pedida_em: new Date().toISOString() }], "resolution=merge-duplicates,return=minimal");
  }
  cancelarCandidatura(id) { return this.#pedir("DELETE", `candidaturas?vaga_id=eq.${encodeURIComponent(id)}&situacao=in.(pedida,muse)`); }
  perguntas() { return this.#pedir("GET", "perguntas?select=id,habilidade,anos&order=habilidade"); }
  responder(id, anos) { return this.#pedir("PATCH", `perguntas?id=eq.${encodeURIComponent(id)}`, { anos }); }
  async respostasProntas() { return (await this.#respostas()).filter((l) => !eDuvida(l)); }
  // Sem resposta, quem decide é o Muse.
  async responderDuvidas(linhas) {
    await Promise.all(linhas.map(({ chave, resposta }) => this.#pedir("PATCH", `respostas?chave=eq.${encodeURIComponent(chave)}`, { resposta, dispensada: !resposta })));
  }
  #respostas() { return this.#pedir("GET", "respostas?select=chave,pergunta,tipo,opcoes,resposta,dispensada&order=criada_em"); }
  guardarRespostaPronta(linha) { return this.#pedir("POST", "respostas?on_conflict=user_id,chave", [linha], "resolution=merge-duplicates,return=minimal"); }
  // A análise roda no computador da busca (robo/avaliador.py); aqui só entram o pedido e as respostas.
  async avaliacao() { return (await this.#pedir("GET", "avaliacoes?select=*"))[0] ?? { situacao: "nenhuma", respostas: [] }; }
  #avaliacao(campos) { return this.#pedir("POST", "avaliacoes?on_conflict=user_id", [campos], "resolution=merge-duplicates,return=minimal"); }
  pedirAvaliacao(quando) { return this.#avaliacao({ situacao: "pedida", pedida_em: quando, erro: null }); }
  guardarRespostas(respostas) { return this.#avaliacao({ respostas }); }
  pausar(pausado) { return this.#pedir("POST", "robo?on_conflict=user_id", [{ pausado }], "resolution=merge-duplicates,return=minimal"); }
}

class Exemplo {
  exemplo = true;
  entrou = false;
  constructor() {
    const h = (n) => new Date(Date.now() + n * 3600e3).toISOString();
    const amanha = new Date(); amanha.setDate(amanha.getDate() + 1); amanha.setHours(14, 0, 0, 0);
    const req = (nome, situacao, prova, desejavel = false) => ({ nome, situacao, prova, desejavel });
    const v = (id, titulo, empresa, contrato, canal, status, resto = {}) => ({
      id: String(id), titulo, empresa, contrato, canal, status, link: "https://example.com/vaga", nota: 4.2, motivo: "", local: "Remoto",
      requisitos: [], avisos: [], publicada_em: h(-5), criada_em: h(-2), ...resto });
    const anuncio = `Somos apaixonados por transformar vidas.\nResponsabilidades\nPlanejar e executar testes manuais e automatizados;\nCriar testes de API e acompanhar as entregas;\nRegistrar falhas e validar as correções com o time.\nRequisitos\nExperiência com testes de API;\nVivência com Cypress ou Playwright;\nProatividade e dinamismo.\nDiferenciais\nConhecimento em AWS.\nBenefícios\nPlano de saúde;\nVale-refeição;\nHorário: segunda a sexta, das 9h às 18h`;
    this.d = {
      candidaturas: [{ vaga_id: "6", situacao: "muse", faltam: 2, recado: "O Muse tem 2 perguntas. Responda aqui, e ele continua.", pedida_em: h(-1) },
        { vaga_id: "8", situacao: "enviada", faltam: 0, recado: "Enviada pelo Muse.", pedida_em: h(-31) }],
      resumos: { 8: { site: "example.com", faltam: [], respostas: [
        { pergunta: "Telefone", resposta: "+55 81 90000-0000", de: "perfil" },
        { pergunta: "Aceita contratação CLT?", resposta: "Sim", de: "perfil" },
        { pergunta: "Você é uma pessoa com deficiência (PcD)?", resposta: "Não", de: "voce" },
        { pergunta: "Conte sobre um projeto em que você melhorou a qualidade.", resposta: "Na Empresa A, automatizei os testes de API da área de pagamentos e passei a rodá-los a cada entrega.", de: "muse" },
        { pergunta: "Li e aceito a política de privacidade", resposta: "Aceito", de: "muse" }],
        curriculo: { antes: 78, depois: 86, mudancas: [{ antes: "Fiz testes de API.", depois: "Testes de API de pagamentos, com contrato e regressão." }] } } },
      duvidas: [{ chave: "vaga:6:tem cnpj ativo", pergunta: "Tem CNPJ ativo?", tipo: "escolha", opcoes: ["Sim", "Não"], resposta: null, dispensada: false },
        { chave: "vaga:6:por que quer trabalhar aqui", pergunta: "Por que quer trabalhar aqui?", tipo: "longo", opcoes: ["Gosto de produtos usados todos os dias."], resposta: null, dispensada: false }],
      robo: { pausado: false, ultima_rodada: h(-0.6), resumo: { lidas: 64, novas: 5, descartadas: 11 } },
      perguntas: [{ id: "p1", habilidade: "Cypress" }, { id: "p2", habilidade: "K6" }],
      vagas: [
        v(1, "QA Sênior", "Empresa A", "PJ", "Gupy", "nova", { nota: 4.7, motivo: "Você comprova Testes de API, Testes de contrato, CI/CD; falta AWS",
          requisitos: [req("Testes de API", "atende", "Empresa atual, desde 2025"), req("Testes de contrato", "atende", "Empresa anterior, 2022 a 2024"), req("CI/CD", "atende", "Empresa anterior, 2022 a 2024"), req("Cypress", "parcial", "Só na lista de ferramentas"), req("AWS", "falta", "Não consta no currículo", true)],
          avisos: [{ grave: false, texto: "Salário não informado." }], descricao: anuncio }),
        v(2, "QA Automação Pleno", "Empresa B", "PJ", "Site da empresa", "nova", { nota: 4.5, salario_max: 9500, motivo: "Você comprova Testes E2E, Automação de testes" }),
        v(3, "Analista de Testes Sr.", "Empresa C", "CLT", "Gupy", "nova", { nota: 4.2, motivo: "Você comprova Performance, Acessibilidade" }),
        v(4, "QA Pleno", "Consultoria E", null, "Site da empresa", "nova", { nota: 3.9, motivo: "Você comprova Testes manuais", avisos: [{ grave: true, texto: "O texto cita uma empresa bloqueada. Pode ser para ela." }] }),
        v(5, "QA Engineer Sênior", "Empresa F", null, "LinkedIn", "nova", { nota: 3.6, preliminar: true, motivo: "Abra para conferir os detalhes", avisos: [{ grave: false, texto: "Descrição curta demais. A nota é preliminar." }] }),
        v(6, "Analista de QA Pleno", "Empresa G", "PJ", "LinkedIn", "aprovada", { nota: 4.1 }),
        v(7, "QA Sênior", "Empresa D", "PJ", "Site da empresa", "entrevista", { compromisso_em: amanha.toISOString(), proximo: "Conversa com a líder de QA", enviada_em: h(-200), entrevista_em: h(-20) }),
        v(8, "QA Pleno", "Empresa H", "CLT", "Gupy", "enviada", { enviada_em: h(-30), descricao: anuncio }),
        v(9, "QA Automação Sr.", "Empresa I", "PJ", "Site da empresa", "enviada", { enviada_em: h(-50) }),
        v(10, "Analista de Testes", "Empresa J", "PJ", "LinkedIn", "em_analise", { enviada_em: h(-90), proximo: "Teste técnico" }),
        v(11, "QA Pleno", "Empresa K", "CLT", "Gupy", "descartada", { nota: null, motivo: "Exige inglês" }),
        v(12, "QA Sênior", "Empresa L", "PJ", "Site da empresa", "descartada", { nota: null, motivo: "Salário abaixo do mínimo (R$ 7.000)" }),
      ],
    };
  }
  async cadastroAberto() { return false; }
  async situacao() { return { aceitou: true, temCadastro: true, temCurriculo: true }; }
  async carregar() { const d = structuredClone(this.d); return { ...d, perguntas: d.perguntas.filter((p) => p.anos == null) }; }
  async mudar(ids, campos) { this.d.vagas.forEach((v) => ids.includes(v.id) && Object.assign(v, campos)); }
  async candidaturas() { return structuredClone(this.d.candidaturas); }
  async resumo(id) { return structuredClone(this.d.resumos[id] ?? null); }
  async pedirCandidatura(id) { await this.cancelarCandidatura(id); this.d.candidaturas.push({ vaga_id: id, situacao: "pedida", faltam: 0, recado: null, pedida_em: new Date().toISOString() }); }
  async cancelarCandidatura(id) { this.d.candidaturas = this.d.candidaturas.filter((c) => c.vaga_id !== id); }
  async responderDuvidas(linhas) { for (const { chave, resposta } of linhas) Object.assign(this.d.duvidas.find((d) => d.chave === chave), { resposta, dispensada: !resposta }); }
  async responder(id, anos) { this.d.perguntas.find((p) => p.id === id).anos = anos; }
  async pausar(pausado) { this.d.robo.pausado = pausado; }
}

export const dados = SUPABASE_URL && SUPABASE_CHAVE_PUBLICA ? new Supabase() : new Exemplo();
