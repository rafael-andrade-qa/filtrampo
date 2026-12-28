-- Rode uma vez no SQL Editor do Supabase, depois de cadastro.sql.
-- Respostas que o bot reaproveita nas candidaturas. A pessoa escreve no app; o computador da busca acrescenta
-- as perguntas que os formulários fizeram. A chave é a pergunta sem acento e pontuação, ou "dado:telefone" e afins.
begin;

create table public.respostas (
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  chave text not null check (char_length(chave) between 1 and 400),
  pergunta text not null check (char_length(pergunta) between 1 and 400),
  tipo text not null default 'texto' check (tipo in ('texto','longo','numero','escolha')),
  opcoes jsonb not null default '[]' check (jsonb_typeof(opcoes) = 'array' and octet_length(opcoes::text) <= 12000),
  resposta text check (char_length(resposta) between 1 and 1500),
  dispensada boolean not null default false,
  criada_em timestamptz not null default now(),
  primary key (user_id, chave)
);
alter table public.respostas enable row level security;
create policy "dono" on public.respostas for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
revoke all on public.respostas from public, anon, authenticated;
grant select, insert, update, delete on public.respostas to authenticated;

commit;
