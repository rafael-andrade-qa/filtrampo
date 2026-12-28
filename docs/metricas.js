// As contas da tela de Métricas. Só entram vagas enviadas; as datas vêm do banco (supabase/metricas.sql).
export const respondeu = (v) => Boolean(v.respondida_em || v.entrevista_em || ["em_analise", "entrevista", "proposta"].includes(v.status));

const FAIXAS = [[4.5, "4,5 ou mais"], [4, "4 a 4,4"], [3, "3 a 3,9"], [0, "Menos de 3"]];
const faixa = (nota) => nota == null ? "Sem nota" : FAIXAS.find(([minimo]) => nota >= minimo)[1];
const ORDEM = [...FAIXAS.map(([, nome]) => nome), "Sem nota"];
const dia = (iso) => iso ? new Date(iso).toLocaleDateString("sv") : ""; // AAAA-MM-DD, no fuso da pessoa
const versao = (d) => d ? d.slice(2).split("-").reverse().join("/") : "Sem registro"; // a versão é o dia em que o currículo mudou

export const VISOES = {
  site: ["Site", (v) => v.canal, (a, b) => b.envios - a.envios || a.chave.localeCompare(b.chave)],
  nota: ["Nota", (v) => faixa(v.nota), (a, b) => ORDEM.indexOf(a.chave) - ORDEM.indexOf(b.chave)],
  curriculo: ["Currículo", (v) => dia(v.curriculo_em), (a, b) => b.chave.localeCompare(a.chave), versao],
};

// Envios, respostas e entrevistas de cada grupo da visão escolhida.
export function contar(vagas, visao) {
  const [, chaveDe, ordem, nome = (c) => c] = VISOES[visao], grupos = new Map();
  for (const v of vagas) if (v.enviada_em) {
    const chave = chaveDe(v);
    if (!grupos.has(chave)) grupos.set(chave, { chave, nome: nome(chave), envios: 0, respostas: 0, entrevistas: 0 });
    const g = grupos.get(chave);
    g.envios++; g.respostas += respondeu(v); g.entrevistas += Boolean(v.entrevista_em);
  }
  return [...grupos.values()].sort(ordem);
}
