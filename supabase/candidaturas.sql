-- Rode uma vez no SQL Editor do Supabase, depois de esquema.sql.
-- O pedido de candidatura feito no app e em que ponto ele está. O computador da busca atende e atualiza.
-- Uma linha por vaga, que só a própria pessoa lê ou altera (RLS). O que falta é só a quantidade: as perguntas não vêm para cá.
begin;

create table public.candidaturas (
  vaga_id uuid primary key references public.vagas on delete cascade,
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  situacao text not null default 'pedida' check (situacao in ('pedida','preenchendo','abrir','conferir','muse','enviada','parou','erro')),
  faltam integer not null default 0 check (faltam >= 0),
  recado text check (char_length(recado) <= 300),
  pedida_em timestamptz not null default now()
);
create index on public.candidaturas (user_id, situacao);
alter table public.candidaturas enable row level security;
create policy "dono" on public.candidaturas for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()) and exists (select 1 from public.vagas v where v.id = vaga_id and v.user_id = (select auth.uid())));
revoke all on public.candidaturas from public, anon, authenticated;
grant select, insert, update, delete on public.candidaturas to authenticated;

commit;
