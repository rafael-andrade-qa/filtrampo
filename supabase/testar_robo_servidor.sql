-- Teste de robo_servidor.sql, com contas fictícias. Desfaz tudo no fim (rollback).
-- 1 = robô, 2 = pessoa ativa, 3 = pausou, 4 = não aceitou a política.
-- O resultado esperado é uma linha com tudo_certo verdadeiro.
begin;

create temp table resultado (caso text, ok boolean) on commit drop;
grant insert on resultado to authenticated;

insert into auth.users (id, aud, role, email)
  select ('00000000-0000-4000-8000-00000000000' || n)::uuid, 'authenticated', 'authenticated', 'pessoa' || n || '.teste@example.com'
  from generate_series(1, 4) n;
insert into public.robos values ('00000000-0000-4000-8000-000000000001');
insert into public.cadastros (user_id, niveis, termos, modelos, contratos, curriculo)
  select ('00000000-0000-4000-8000-00000000000' || n)::uuid, '{pleno}', '{QA}', '{remoto}', '{PJ}', '{"nome":"SEGREDO"}' from generate_series(2, 4) n;
insert into public.aceites (user_id, versao)
  select ('00000000-0000-4000-8000-00000000000' || n)::uuid, '2026-01-01' from generate_series(2, 3) n;
insert into public.robo (user_id, pausado) values ('00000000-0000-4000-8000-000000000003', true);
insert into public.vagas (id, user_id, chave, titulo, link, canal, status, proximo) values
  ('00000000-0000-4000-9000-000000000001', '00000000-0000-4000-8000-000000000002', 'a', 'QA A', 'https://example.com/a', 'Teste', 'nova', null),
  ('00000000-0000-4000-9000-000000000002', '00000000-0000-4000-8000-000000000002', 'b', 'QA B', 'https://example.com/b', 'Teste', 'aprovada', 'SEGREDO'),
  ('00000000-0000-4000-9000-000000000003', '00000000-0000-4000-8000-000000000003', 'c', 'QA C', 'https://example.com/c', 'Teste', 'nova', null);
insert into public.perguntas (user_id, habilidade, anos) values ('00000000-0000-4000-8000-000000000002', 'K6', 2);

set local role authenticated;

select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000002","role":"authenticated"}', true);
do $$ begin
  begin perform public.robo_pessoas(); insert into resultado values ('pessoa_comum_recusada', false);
  exception when insufficient_privilege then insert into resultado values ('pessoa_comum_recusada', true); end;
  begin perform public.robo_vagas('00000000-0000-4000-8000-000000000003'); insert into resultado values ('pessoa_comum_nao_le_outra', false);
  exception when insufficient_privilege then insert into resultado values ('pessoa_comum_nao_le_outra', true); end;
  begin perform public.robo_gravar('00000000-0000-4000-8000-000000000003', '[]', '[]', '{}', '{}'); insert into resultado values ('pessoa_comum_nao_grava', false);
  exception when insufficient_privilege then insert into resultado values ('pessoa_comum_nao_grava', true); end;
  begin insert into public.robos values ('00000000-0000-4000-8000-000000000002'); insert into resultado values ('ninguem_se_promove', false);
  exception when insufficient_privilege then insert into resultado values ('ninguem_se_promove', true); end;
end $$;

select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000001","role":"authenticated"}', true);
do $$
declare
  p jsonb := public.robo_pessoas();
  v jsonb := public.robo_vagas('00000000-0000-4000-8000-000000000002');
begin
  insert into resultado values
    ('atende_so_a_ativa', p @> '[{"pessoa":"00000000-0000-4000-8000-000000000002","respostas":{"K6":2},"grupos":[]}]'
      and p::text !~ '00000000-0000-4000-8000-00000000000[34]'),
    ('sem_curriculo_nem_email', p::text !~ 'SEGREDO|curriculo|@'),
    ('le_vagas_sem_andamento', jsonb_array_length(v) = 2 and v::text !~ 'SEGREDO|proximo'),
    ('paginacao', jsonb_array_length(public.robo_vagas('00000000-0000-4000-8000-000000000002', 1)) = 1),
    ('nao_le_pausada', public.robo_vagas('00000000-0000-4000-8000-000000000003') = '[]'),
    ('nao_grava_pausada', not public.robo_gravar('00000000-0000-4000-8000-000000000003', '[]', '[]', '{}', '{}')),
    ('tabelas_fechadas_ao_robo', not exists (select 1 from public.cadastros) and not exists (select 1 from public.vagas));
  perform public.robo_gravar('00000000-0000-4000-8000-000000000002',
    '[{"chave":"d","titulo":"QA D","link":"https://example.com/d","canal":"Teste","status":"nova","nota":4.5,"avisos":[{"grave":true,"texto":"x"}]},
      {"chave":"a","titulo":"Repetida","link":"https://example.com/a","canal":"Teste","status":"nova"},
      {"chave":"e","titulo":"QA E","link":"https://example.com/e","canal":"Teste","status":"enviada"}]',
    '[{"id":"00000000-0000-4000-9000-000000000001","titulo":"QA A2","link":"https://example.com/a","canal":"Teste","status":"descartada","motivo":"m"},
      {"id":"00000000-0000-4000-9000-000000000002","titulo":"Trocada","link":"https://example.com/b","canal":"Teste","status":"descartada"},
      {"id":"00000000-0000-4000-9000-000000000003","titulo":"Trocada","link":"https://example.com/c","canal":"Teste","status":"descartada"}]',
    '{K6,AWS,AWS}', '{"novas":1}');
end $$;
reset role;

insert into resultado values
  ('gravou_a_nova', exists (select 1 from public.vagas where user_id = '00000000-0000-4000-8000-000000000002' and chave = 'd' and nota = 4.5 and jsonb_array_length(avisos) = 1)),
  ('nao_cria_enviada', not exists (select 1 from public.vagas where chave = 'e' and titulo = 'QA E')),
  ('atualizou_a_pendente', exists (select 1 from public.vagas where id = '00000000-0000-4000-9000-000000000001' and titulo = 'QA A2' and status = 'descartada')),
  ('respeitou_a_decisao', exists (select 1 from public.vagas where id = '00000000-0000-4000-9000-000000000002' and titulo = 'QA B' and status = 'aprovada' and proximo = 'SEGREDO')),
  ('nao_tocou_em_outra_pessoa', exists (select 1 from public.vagas where id = '00000000-0000-4000-9000-000000000003' and titulo = 'QA C')),
  ('perguntas_sem_perder_resposta', (select count(*) = 2 and max(anos) = 2 from public.perguntas where user_id = '00000000-0000-4000-8000-000000000002')),
  ('registrou_a_rodada', exists (select 1 from public.robo where user_id = '00000000-0000-4000-8000-000000000002' and ultima_rodada = now() and not pausado)),
  ('visitante_sem_acesso', not has_function_privilege('anon', 'public.robo_pessoas()', 'execute')
    and not has_function_privilege('authenticated', 'public.robo_atende(uuid)', 'execute'));

select bool_and(ok) as tudo_certo, count(*) as casos, string_agg(caso, ', ') filter (where not ok) as falhas from resultado;

rollback;
