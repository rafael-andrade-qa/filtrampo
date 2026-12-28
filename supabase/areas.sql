-- Rode uma vez no SQL Editor do Supabase, depois de cadastro.sql.
-- Vagas de fora do Brasil que aceitam quem mora aqui, e o modelo de trabalho para o filtro da lista.
begin;
alter table public.cadastros add column onde text not null default 'brasil' check (onde in ('brasil','fora'));
alter table public.vagas add column modalidade text check (modalidade in ('remoto','hibrido','presencial')),
  add column internacional boolean not null default false;
commit;
