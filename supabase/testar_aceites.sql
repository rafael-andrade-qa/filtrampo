-- Teste de aceites.sql. Cria duas contas fictícias e desfaz tudo no fim (rollback).
-- O resultado esperado é uma linha com tudo_certo verdadeiro.
begin;

create temp table resultado (caso text, ok boolean) on commit drop;
grant insert on resultado to authenticated;

insert into auth.users (id, aud, role, email, raw_user_meta_data) values
  ('00000000-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'fulana.teste@example.com', '{"politica":"2026-01-01"}'),
  ('00000000-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'beltrano.teste@example.com', '{"politica":"qualquer coisa"}');
insert into resultado values
  ('aceite_na_criacao', exists (select 1 from public.aceites where user_id = '00000000-0000-4000-8000-000000000001' and versao = '2026-01-01' and aceito_em = now())),
  ('versao_invalida_ignorada', not exists (select 1 from public.aceites where user_id = '00000000-0000-4000-8000-000000000002'));

select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000002","role":"authenticated"}', true);
set local role authenticated;
do $$ begin
  insert into resultado values ('nao_ve_o_dos_outros', not exists (select 1 from public.aceites));
  insert into public.aceites (versao) values ('2026-02-02') on conflict (user_id, versao) do nothing;
  insert into public.aceites (versao) values ('2026-02-02') on conflict (user_id, versao) do nothing;
  insert into resultado values ('registra_o_proprio', (select count(*) = 1 from public.aceites));
  begin
    insert into public.aceites (versao, aceito_em) values ('2026-03-03', '2020-01-01');
    insert into resultado values ('data_falsa_recusada', false);
  exception when insufficient_privilege then insert into resultado values ('data_falsa_recusada', true);
  end;
  begin
    delete from public.aceites;
    insert into resultado values ('apagar_recusado', false);
  exception when insufficient_privilege then insert into resultado values ('apagar_recusado', true);
  end;
end $$;
reset role;

delete from auth.users where id = '00000000-0000-4000-8000-000000000001';
insert into resultado values
  ('some_com_a_conta', not exists (select 1 from public.aceites where user_id = '00000000-0000-4000-8000-000000000001')),
  ('visitante_sem_acesso', not has_table_privilege('anon', 'public.aceites', 'select'));

select bool_and(ok) as tudo_certo, count(*) as casos, string_agg(caso, ', ') filter (where not ok) as falhas from resultado;

rollback;
