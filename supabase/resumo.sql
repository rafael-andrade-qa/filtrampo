-- Rode uma vez no SQL Editor do Supabase, depois de candidaturas.sql.
-- O resumo de cada candidatura: perguntas, respostas e o que mudou no currículo. Quem grava é o computador da busca.
-- As regras de acesso são as da tabela: cada pessoa só vê e muda o que é dela. Some junto com a vaga ou com a conta.
begin;
alter table public.candidaturas add column resumo jsonb
  check (resumo is null or (jsonb_typeof(resumo) = 'object' and octet_length(resumo::text) <= 400000));
commit;
