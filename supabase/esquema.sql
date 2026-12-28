-- Rode uma vez no SQL Editor do Supabase.
-- Cada linha pertence a um usuário, e só ele lê ou altera (RLS).

create table public.vagas (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  chave text not null,
  titulo text not null,
  empresa text,
  link text not null check (link like 'https://%'),
  canal text not null,
  local text,
  nivel text,
  contrato text,
  salario_max numeric,
  nota numeric,
  preliminar boolean not null default false,
  motivo text,
  requisitos jsonb not null default '[]',
  avisos jsonb not null default '[]',
  descricao text,
  status text not null default 'nova' check (status in
    ('nova','aprovada','pulada','enviada','em_analise','entrevista','proposta','encerrada','descartada')),
  proximo text,
  compromisso_em timestamptz,
  enviada_em timestamptz,
  entrevista_em timestamptz, -- quando chegou à fase de entrevista; alimenta a métrica por canal
  publicada_em timestamptz,
  criada_em timestamptz not null default now(),
  unique (user_id, chave)
);
create index on public.vagas (user_id, status);

create table public.perguntas (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  habilidade text not null,
  anos integer check (anos between 0 and 50),
  unique (user_id, habilidade)
);

create table public.robo (
  user_id uuid primary key default auth.uid() references auth.users on delete cascade,
  pausado boolean not null default false,
  ultima_rodada timestamptz,
  resumo jsonb
);

alter table public.vagas enable row level security;
alter table public.perguntas enable row level security;
alter table public.robo enable row level security;

create policy "dono" on public.vagas for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "dono" on public.perguntas for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "dono" on public.robo for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

revoke all on public.vagas, public.perguntas, public.robo from anon;
grant select, insert, update, delete on public.vagas, public.perguntas, public.robo to authenticated;
