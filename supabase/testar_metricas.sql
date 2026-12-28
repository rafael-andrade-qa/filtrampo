-- Teste de metricas.sql. Cria uma conta fictícia e desfaz tudo no fim (rollback).
-- O resultado esperado é uma linha com tudo_certo verdadeiro.
begin;

create temp table resultado (caso text, ok boolean) on commit drop;
grant insert on resultado to authenticated;

insert into auth.users (id, aud, role, email) values
  ('00000000-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'fulana.teste@example.com');
insert into public.cadastros (user_id, niveis, termos, modelos, contratos, curriculo) values
  ('00000000-0000-4000-8000-000000000001', '{pleno}', '{QA}', '{remoto}', '{PJ}', '{"nome":"Fulana"}');
insert into public.vagas (id, user_id, chave, titulo, link, canal) values
  ('00000000-0000-4000-8000-0000000000a1', '00000000-0000-4000-8000-000000000001', 'teste', 'QA', 'https://example.com', 'Teste');

select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000001","role":"authenticated"}', true);
set local role authenticated;
do $$ declare
  eu constant uuid := '00000000-0000-4000-8000-000000000001';
  v public.vagas; antes timestamptz;
begin
  select * into v from public.vagas where user_id = eu;
  insert into resultado values ('nova_sem_datas', v.respondida_em is null and v.curriculo_em is null);
  update public.vagas set status = 'enviada', enviada_em = now() where user_id = eu returning * into v;
  select curriculo_em into antes from public.cadastros where user_id = eu;
  insert into resultado values ('envio_guarda_o_curriculo', antes is not null and v.curriculo_em = antes), ('envio_nao_e_resposta', v.respondida_em is null);
  update public.vagas set status = 'em_analise' where user_id = eu returning * into v;
  insert into resultado values ('em_analise_e_resposta', v.respondida_em is not null);
  update public.vagas set status = 'encerrada' where user_id = eu returning * into v;
  insert into resultado values ('encerrada_mantem', v.respondida_em is not null and v.curriculo_em = antes);
  update public.vagas set status = 'enviada' where user_id = eu returning * into v;
  insert into resultado values ('desfazer_tira_a_resposta', v.respondida_em is null);
  update public.vagas set status = 'encerrada' where user_id = eu returning * into v;
  insert into resultado values ('encerrada_sem_resposta', v.respondida_em is null);
  update public.vagas set status = 'aprovada', enviada_em = null where user_id = eu returning * into v;
  insert into resultado values ('desfazer_o_envio_limpa', v.curriculo_em is null);
  update public.cadastros set curriculo_em = '2020-01-01' where user_id = eu;
  update public.cadastros set curriculo = curriculo, cidade = 'Recife' where user_id = eu;
  insert into resultado values ('mudar_a_cidade_nao_muda_a_versao', (select curriculo_em = '2020-01-01' from public.cadastros where user_id = eu));
  update public.cadastros set curriculo = '{"nome":"Fulana de Tal"}' where user_id = eu;
  insert into resultado values ('curriculo_novo_e_outra_versao', (select curriculo_em = now() from public.cadastros where user_id = eu));
end $$;
reset role;

select bool_and(ok) as tudo_certo, count(*) as casos, string_agg(caso, ', ') filter (where not ok) as falhas from resultado;
rollback;
