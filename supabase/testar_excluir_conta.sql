-- Teste de excluir_conta(). Cria duas contas fictícias e desfaz tudo no fim (rollback).
-- O resultado esperado é uma linha com todas as colunas verdadeiras.
begin;

insert into auth.users (id, aud, role, email) values
  ('00000000-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'fulana.teste@example.com'),
  ('00000000-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'beltrano.teste@example.com');
insert into public.vagas (user_id, chave, titulo, link, canal)
  select id, 'teste', 'QA', 'https://example.com', 'Teste' from auth.users where email like '%.teste@example.com';
insert into public.perguntas (user_id, habilidade) values ('00000000-0000-4000-8000-000000000001', 'Teste');
insert into public.robo (user_id) values ('00000000-0000-4000-8000-000000000001');
insert into public.cadastros (user_id, niveis, termos, modelos, contratos)
  values ('00000000-0000-4000-8000-000000000001', '{pleno}', '{QA}', '{remoto}', '{PJ}');
insert into public.vagas_afirmativas (user_id, grupos, autorizado_em)
  values ('00000000-0000-4000-8000-000000000001', '{pcd}', now());

create temp table resultado (caso text, ok boolean) on commit drop;
create temp table antes on commit drop as select count(*) n from auth.users;

create function pg_temp.entrar(senha_ha interval) returns void language sql as $$
  select set_config('request.jwt.claims', json_build_object('sub', '00000000-0000-4000-8000-000000000001', 'role', 'authenticated',
    'amr', json_build_array(json_build_object('method', 'password', 'timestamp', extract(epoch from now() - senha_ha)::bigint)))::text, true);
$$;

do $$ begin
  perform pg_temp.entrar('1 hour');
  begin
    perform public.excluir_conta();
    insert into resultado values ('senha_antiga_recusada', false);
  exception when insufficient_privilege then insert into resultado values ('senha_antiga_recusada', true);
  end;
  perform set_config('request.jwt.claims', '', true);
  begin
    perform public.excluir_conta();
    insert into resultado values ('sem_login_recusado', false);
  exception when insufficient_privilege then insert into resultado values ('sem_login_recusado', true);
  end;
  perform pg_temp.entrar('10 seconds');
  perform public.excluir_conta();
end $$;

insert into resultado values
  ('conta_apagada', not exists (select 1 from auth.users where id = '00000000-0000-4000-8000-000000000001')),
  ('so_uma_conta_apagada', (select count(*) from auth.users) = (select n - 1 from antes)),
  ('dados_apagados', not exists (
    select user_id from public.vagas where user_id = '00000000-0000-4000-8000-000000000001'
    union all select user_id from public.perguntas where user_id = '00000000-0000-4000-8000-000000000001'
    union all select user_id from public.robo where user_id = '00000000-0000-4000-8000-000000000001'
    union all select user_id from public.cadastros where user_id = '00000000-0000-4000-8000-000000000001'
    union all select user_id from public.vagas_afirmativas where user_id = '00000000-0000-4000-8000-000000000001')),
  ('outra_pessoa_intacta', exists (select 1 from public.vagas where user_id = '00000000-0000-4000-8000-000000000002')),
  ('visitante_sem_acesso', not has_function_privilege('anon', 'public.excluir_conta()', 'execute'));

select bool_and(ok) as tudo_certo, string_agg(caso || '=' || ok, ', ') as detalhes from resultado;

rollback;
