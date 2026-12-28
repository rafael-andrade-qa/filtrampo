-- Teste de avaliacoes.sql. Cria duas contas fictícias e desfaz tudo no fim (rollback).
-- O resultado esperado é uma linha com tudo_certo verdadeiro.
begin;

create temp table resultado (caso text, ok boolean) on commit drop;
grant insert on resultado to authenticated;

insert into auth.users (id, aud, role, email) values
  ('00000000-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'fulana.teste@example.com'),
  ('00000000-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'beltrano.teste@example.com');
insert into public.avaliacoes (user_id, situacao) values ('00000000-0000-4000-8000-000000000001', 'pronta');

select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000002","role":"authenticated"}', true);
set local role authenticated;
do $$ begin
  insert into resultado values ('nao_ve_a_dos_outros', not exists (select 1 from public.avaliacoes));
  update public.avaliacoes set situacao = 'erro';
  insert into public.avaliacoes (situacao, pedida_em) values ('pedida', now());
  insert into resultado values ('pede_a_propria', (select count(*) = 1 from public.avaliacoes where situacao = 'pedida'));
  begin
    update public.avaliacoes set user_id = '00000000-0000-4000-8000-000000000001';
    insert into resultado values ('trocar_de_dono_recusado', false);
  exception when others then insert into resultado values ('trocar_de_dono_recusado', true);
  end;
  begin
    update public.avaliacoes set situacao = 'inventada';
    insert into resultado values ('situacao_invalida_recusada', false);
  exception when check_violation then insert into resultado values ('situacao_invalida_recusada', true);
  end;
end $$;
reset role;

insert into resultado values
  ('nao_altera_a_dos_outros', exists (select 1 from public.avaliacoes where user_id = '00000000-0000-4000-8000-000000000001' and situacao = 'pronta')),
  ('visitante_sem_acesso', not has_table_privilege('anon', 'public.avaliacoes', 'select'));
delete from auth.users where id = '00000000-0000-4000-8000-000000000001';
insert into resultado values
  ('some_com_a_conta', not exists (select 1 from public.avaliacoes where user_id = '00000000-0000-4000-8000-000000000001'));

select bool_and(ok) as tudo_certo, count(*) as casos, string_agg(caso, ', ') filter (where not ok) as falhas from resultado;
rollback;
