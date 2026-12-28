// Acesso aos dados: Supabase quando configurado, exemplos quando não.
import { SUPABASE_URL, SUPABASE_CHAVE_PUBLICA } from "./config.js";

const CHAVE_SESSAO = "vagas-qa-sessao";
export class PrecisaEntrar extends Error {}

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
    const r = await fetch(`${SUPABASE_URL}/auth/v1/token?grant_type=${tipo}`, {
      method: "POST", headers: { apikey: SUPABASE_CHAVE_PUBLICA, "Content-Type": "application/json" }, body: JSON.stringify(corpo),
    });
    if (r.status === 429) throw new Error("Muitas tentativas. Espere alguns minutos.");
    if (r.status >= 400 && r.status < 500) {
      if (tipo === "refresh_token") this.#guardar(null); // senha errada não encerra uma sessão aberta
      throw new PrecisaEntrar("E-mail ou senha não conferem.");
    }
    if (!r.ok) throw new Error("O banco não respondeu. Tente de novo.");
    this.#guardar(await r.json());
  }
  entrar(email, senha) { return this.#autenticar("password", { email, password: senha }); }
  sair() { this.#guardar(null); }
  get entrou() { return Boolean(this.sessao); }
  get email() {
    try { return JSON.parse(atob(this.sessao.token.split(".")[1].replaceAll("-", "+").replaceAll("_", "/"))).email ?? ""; } catch { return ""; }
  }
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
  // Sem grupos, a resposta sensível é apagada do banco, não só esvaziada.
  async salvarCadastro(linha, grupos) {
    const agora = new Date().toISOString(), juntar = "resolution=merge-duplicates,return=minimal";
    if (grupos.length) await this.#pedir("POST", "vagas_afirmativas?on_conflict=user_id", [{ grupos, autorizado_em: agora }], juntar);
    else await this.#pedir("DELETE", "vagas_afirmativas?user_id=not.is.null");
    await this.#pedir("POST", "cadastros?on_conflict=user_id", [{ ...linha, atualizado_em: agora }], juntar);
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
    const r = await fetch(`${SUPABASE_URL}/rest/v1/${caminho}`, {
      method: metodo,
      headers: { apikey: SUPABASE_CHAVE_PUBLICA, Authorization: `Bearer ${await this.#token()}`, "Content-Type": "application/json", Prefer: prefer },
      body: corpo && JSON.stringify(corpo),
    });
    if (r.status === 401) { this.#guardar(null); throw new PrecisaEntrar(); }
    if (!r.ok) throw new Error(`O banco recusou a operação (${r.status}).`);
    const texto = await r.text();
    return texto ? JSON.parse(texto) : null;
  }
  async carregar() {
    const [vagas, perguntas, robo] = await Promise.all([
      this.#pedir("GET", "vagas?select=*&status=neq.pulada&order=criada_em.desc&limit=1000"),
      this.#pedir("GET", "perguntas?select=*&anos=is.null&order=habilidade"),
      this.#pedir("GET", "robo?select=*"),
    ]);
    return { vagas, perguntas, robo: robo[0] ?? { pausado: false } };
  }
  mudar(ids, campos) { return this.#pedir("PATCH", `vagas?id=in.(${ids.map(encodeURIComponent).join(",")})`, campos); }
  responder(id, anos) { return this.#pedir("PATCH", `perguntas?id=eq.${encodeURIComponent(id)}`, { anos }); }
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
    this.d = {
      robo: { pausado: false, ultima_rodada: h(-0.6), resumo: { lidas: 64, novas: 5, descartadas: 11 } },
      perguntas: [{ id: "p1", habilidade: "Cypress" }, { id: "p2", habilidade: "K6" }],
      vagas: [
        v(1, "QA Sênior", "Empresa A", "PJ", "Gupy", "nova", { nota: 4.7, motivo: "Você comprova Testes de API, Testes de contrato, CI/CD; falta AWS",
          requisitos: [req("Testes de API", "atende", "Empresa atual, desde 2025"), req("Testes de contrato", "atende", "Empresa anterior, 2022 a 2024"), req("CI/CD", "atende", "Empresa anterior, 2022 a 2024"), req("Cypress", "parcial", "Só na lista de ferramentas"), req("AWS", "falta", "Não consta no currículo", true)],
          avisos: [{ grave: false, texto: "Salário não informado." }] }),
        v(2, "QA Automação Pleno", "Empresa B", "PJ", "Site da empresa", "nova", { nota: 4.5, salario_max: 9500, motivo: "Você comprova Testes E2E, Automação de testes" }),
        v(3, "Analista de Testes Sr.", "Empresa C", "CLT", "Gupy", "nova", { nota: 4.2, motivo: "Você comprova Performance, Acessibilidade" }),
        v(4, "QA Pleno", "Consultoria E", null, "Site da empresa", "nova", { nota: 3.9, motivo: "Você comprova Testes manuais", avisos: [{ grave: true, texto: "O texto cita uma empresa bloqueada. Pode ser para ela." }] }),
        v(5, "QA Engineer Sênior", "Empresa F", null, "LinkedIn", "nova", { nota: 3.6, preliminar: true, motivo: "Abra para conferir os detalhes", avisos: [{ grave: false, texto: "Descrição curta demais. A nota é preliminar." }] }),
        v(6, "Analista de QA Pleno", "Empresa G", "PJ", "LinkedIn", "aprovada", { nota: 4.1 }),
        v(7, "QA Sênior", "Empresa D", "PJ", "Site da empresa", "entrevista", { compromisso_em: amanha.toISOString(), proximo: "Conversa com a líder de QA", enviada_em: h(-200), entrevista_em: h(-20) }),
        v(8, "QA Pleno", "Empresa H", "CLT", "Gupy", "enviada", { enviada_em: h(-30) }),
        v(9, "QA Automação Sr.", "Empresa I", "PJ", "Site da empresa", "enviada", { enviada_em: h(-50) }),
        v(10, "Analista de Testes", "Empresa J", "PJ", "LinkedIn", "em_analise", { enviada_em: h(-90), proximo: "Teste técnico" }),
        v(11, "QA Pleno", "Empresa K", "CLT", "Gupy", "descartada", { nota: null, motivo: "Exige inglês" }),
        v(12, "QA Sênior", "Empresa L", "PJ", "Site da empresa", "descartada", { nota: null, motivo: "Salário abaixo do mínimo (R$ 7.000)" }),
      ],
    };
  }
  async carregar() { return structuredClone(this.d); }
  async mudar(ids, campos) { this.d.vagas.forEach((v) => ids.includes(v.id) && Object.assign(v, campos)); }
  async responder(id) { this.d.perguntas = this.d.perguntas.filter((p) => p.id !== id); }
  async pausar(pausado) { this.d.robo.pausado = pausado; }
}

export const dados = SUPABASE_URL && SUPABASE_CHAVE_PUBLICA ? new Supabase() : new Exemplo();
