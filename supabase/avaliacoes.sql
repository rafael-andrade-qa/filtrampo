-- Rode uma vez no SQL Editor do Supabase, depois de cadastro.sql.
-- A nota do currículo e as melhorias sugeridas pela IA. O app faz o pedido e guarda as respostas;
-- o computador da busca analisa e grava o resultado. Uma linha por pessoa, que só ela lê ou altera (RLS).
begin;

create table public.avaliacoes (
  user_id uuid primary key default auth.uid() references auth.users on delete cascade,
  situacao text not null default 'nenhuma' check (situacao in ('nenhuma','pedida','fazendo','pronta','erro')),
  pedida_em timestamptz,
  pronta_em timestamptz,
  erro text check (char_length(erro) <= 300),
  curriculo jsonb,
  resultado jsonb,
  respostas jsonb not null default '[]' check (jsonb_typeof(respostas) = 'array' and octet_length(respostas::text) <= 40000)
);
alter table public.avaliacoes enable row level security;
create policy "dono" on public.avaliacoes for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
revoke all on public.avaliacoes from public, anon, authenticated;
grant select, insert, update, delete on public.avaliacoes to authenticated;

commit;
