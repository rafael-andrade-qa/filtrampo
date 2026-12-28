-- Teste de respostas.sql. Cria duas contas fictícias e desfaz tudo no fim (rollback).
-- O resultado esperado é uma linha com tudo_certo verdadeiro.
begin;

create temp table resultado (caso text, ok boolean) on commit drop;
grant insert on resultado to authenticated;

insert into auth.users (id, aud, role, email) values
  ('00000000-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'fulana.teste@example.com'),
  ('00000000-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'beltrano.teste@example.com');
insert into public.respostas (user_id, chave, pergunta, resposta) values ('00000000-0000-4000-8000-000000000001', 'dado:telefone', 'Telefone', '1');

select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000002","role":"authenticated"}', true);
set local role authenticated;
do $$ begin
  insert into resultado values ('nao_ve_as_dos_outros', not exists (select 1 from public.respostas));
  update public.respostas set resposta = '2';
  insert into public.respostas (chave, pergunta) values ('dado:telefone', 'Telefone');
  insert into public.respostas (chave, pergunta, resposta) values ('dado:telefone', 'Telefone', '3')
    on conflict (user_id, chave) do update set resposta = excluded.resposta;
  insert into resultado values ('uma_por_pergunta', (select count(*) = 1 and min(resposta) = '3' from public.respostas));
  begin
    update public.respostas set user_id = '00000000-0000-4000-8000-000000000001', chave = 'x';
    insert into resultado values ('trocar_de_dono_recusado', false);
  exception when others then insert into resultado values ('trocar_de_dono_recusado', true);
  end;
end $$;
reset role;

insert into resultado values
  ('nao_altera_as_dos_outros', exists (select 1 from public.respostas where user_id = '00000000-0000-4000-8000-000000000001' and resposta = '1')),
  ('visitante_sem_acesso', not has_table_privilege('anon', 'public.respostas', 'select'));
delete from auth.users where id = '00000000-0000-4000-8000-000000000001';
insert into resultado values
  ('some_com_a_conta', not exists (select 1 from public.respostas where user_id = '00000000-0000-4000-8000-000000000001'));

select bool_and(ok) as tudo_certo, count(*) as casos, string_agg(caso, ', ') filter (where not ok) as falhas from resultado;
rollback;
