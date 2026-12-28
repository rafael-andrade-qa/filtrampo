-- Teste de candidaturas.sql. Cria duas contas fictícias e desfaz tudo no fim (rollback).
-- O resultado esperado é uma linha com tudo_certo verdadeiro.
begin;

create temp table resultado (caso text, ok boolean) on commit drop;
grant insert on resultado to authenticated;

insert into auth.users (id, aud, role, email) values
  ('00000000-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'fulana.teste@example.com'),
  ('00000000-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'beltrano.teste@example.com');
insert into public.vagas (id, user_id, chave, titulo, link, canal) values
  ('00000000-0000-4000-8000-0000000000a1', '00000000-0000-4000-8000-000000000001', 'teste', 'QA', 'https://example.com', 'Teste'),
  ('00000000-0000-4000-8000-0000000000a2', '00000000-0000-4000-8000-000000000002', 'teste', 'QA', 'https://example.com', 'Teste'),
  ('00000000-0000-4000-8000-0000000000a3', '00000000-0000-4000-8000-000000000001', 'teste2', 'QA', 'https://example.com', 'Teste');
insert into public.candidaturas (vaga_id, user_id) values ('00000000-0000-4000-8000-0000000000a1', '00000000-0000-4000-8000-000000000001');

select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000002","role":"authenticated"}', true);
set local role authenticated;
do $$ begin
  insert into resultado values ('nao_ve_as_dos_outros', not exists (select 1 from public.candidaturas));
  update public.candidaturas set situacao = 'erro' where vaga_id = '00000000-0000-4000-8000-0000000000a1';
  insert into public.candidaturas (vaga_id) values ('00000000-0000-4000-8000-0000000000a2');
  insert into resultado values ('pede_a_propria', (select count(*) = 1 from public.candidaturas where situacao = 'pedida'));
  begin
    insert into public.candidaturas (vaga_id) values ('00000000-0000-4000-8000-0000000000a3');
    insert into resultado values ('vaga_de_outra_pessoa_recusada', false);
  exception when others then insert into resultado values ('vaga_de_outra_pessoa_recusada', true);
  end;
  begin
    update public.candidaturas set situacao = 'inventada' where vaga_id = '00000000-0000-4000-8000-0000000000a2';
    insert into resultado values ('situacao_invalida_recusada', false);
  exception when check_violation then insert into resultado values ('situacao_invalida_recusada', true);
  end;
end $$;
reset role;

insert into resultado values
  ('nao_altera_as_dos_outros', exists (select 1 from public.candidaturas where vaga_id = '00000000-0000-4000-8000-0000000000a1' and situacao = 'pedida')),
  ('visitante_sem_acesso', not has_table_privilege('anon', 'public.candidaturas', 'select'));
delete from auth.users where id = '00000000-0000-4000-8000-000000000001';
insert into resultado values
  ('some_com_a_conta', not exists (select 1 from public.candidaturas where user_id = '00000000-0000-4000-8000-000000000001'));

select bool_and(ok) as tudo_certo, count(*) as casos, string_agg(caso, ', ') filter (where not ok) as falhas from resultado;
rollback;
