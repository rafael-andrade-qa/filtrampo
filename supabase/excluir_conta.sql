-- Rode uma vez no SQL Editor do Supabase, depois de cadastro.sql.
-- Apaga a conta de quem chama. As tabelas do app apontam para auth.users com "on delete cascade",
-- então vagas, respostas, cadastro, vagas afirmativas e robô somem junto.
create or replace function public.excluir_conta() returns void
language plpgsql security definer set search_path = '' as $$
declare
  senha_em timestamptz;
begin
  if auth.uid() is null then
    raise exception 'Entre na conta para excluir.' using errcode = '42501';
  end if;
  -- Um celular esquecido aberto não basta: a senha tem de ter sido digitada há pouco.
  select max(to_timestamp((a ->> 'timestamp')::bigint)) into senha_em
    from jsonb_array_elements(coalesce(auth.jwt() -> 'amr', '[]'::jsonb)) a
    where a ->> 'method' = 'password';
  if senha_em is null or senha_em < now() - interval '5 minutes' then
    raise exception 'Digite a senha de novo para excluir.' using errcode = '42501';
  end if;
  delete from auth.users where id = auth.uid();
end $$;

revoke all on function public.excluir_conta() from public, anon;
grant execute on function public.excluir_conta() to authenticated;
