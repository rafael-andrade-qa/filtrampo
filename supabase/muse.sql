-- Rode uma vez no SQL Editor do Supabase, se candidaturas.sql já foi rodado antes.
-- Acrescenta a situação "muse": o pedido espera o Muse atender no computador da pessoa.
begin;

alter table public.candidaturas drop constraint if exists candidaturas_situacao_check;
alter table public.candidaturas add constraint candidaturas_situacao_check
  check (situacao in ('pedida','preenchendo','abrir','conferir','muse','enviada','parou','erro'));

commit;
