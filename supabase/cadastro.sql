-- Rode uma vez no SQL Editor do Supabase, depois de esquema.sql.
-- O cadastro de cada pessoa. Só ela lê ou altera o próprio (RLS).
begin;

create table public.cadastros (
  user_id uuid primary key default auth.uid() references auth.users on delete cascade,
  cargo text not null default 'QA / Testes de software',
  niveis text[] not null check (cardinality(niveis) > 0 and niveis <@ array['estagio','junior','pleno','senior']),
  termos text[] not null check (cardinality(termos) between 1 and 60),
  modelos text[] not null check (cardinality(modelos) > 0 and modelos <@ array['remoto','hibrido','presencial']),
  cidade text check (char_length(cidade) <= 80),
  contratos text[] not null check (cardinality(contratos) > 0 and contratos <@ array['PJ','CLT']),
  pisos jsonb not null default '{}' check (jsonb_typeof(pisos) = 'object'),
  ingles text not null default 'nao' check (ingles in ('nao','le','conversa')),
  bloqueio jsonb not null default '[]' check (jsonb_typeof(bloqueio) = 'array'),
  habilidades jsonb not null default '[]' check (jsonb_typeof(habilidades) = 'array'),
  curriculo jsonb,
  nota_minima numeric not null default 3 check (nota_minima between 0 and 5),
  atualizado_em timestamptz not null default now(),
  check (modelos = array['remoto'] or coalesce(cidade, '') <> '')
);

-- Dado sensível: fica separado, só existe com autorização e some ao apagar a linha.
create table public.vagas_afirmativas (
  user_id uuid primary key default auth.uid() references auth.users on delete cascade,
  grupos text[] not null check (cardinality(grupos) > 0 and grupos <@ array['negras','indigenas','pcd','mulheres','lgbt','50mais']),
  autorizado_em timestamptz not null
);

alter table public.cadastros enable row level security;
alter table public.vagas_afirmativas enable row level security;

create policy "dono" on public.cadastros for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "dono" on public.vagas_afirmativas for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

revoke all on public.cadastros, public.vagas_afirmativas from anon;
grant select, insert, update, delete on public.cadastros, public.vagas_afirmativas to authenticated;

commit;
