-- Rode uma vez no SQL Editor do Supabase, depois de cadastro.sql.
-- Datas para a tela de Métricas: quando a empresa respondeu e de quando era o currículo usado em cada envio.
-- O próprio banco preenche, para valer igual no app e no computador da busca.
begin;

alter table public.cadastros add column curriculo_em timestamptz;
update public.cadastros set curriculo_em = atualizado_em where curriculo is not null;
alter table public.vagas add column respondida_em timestamptz, add column curriculo_em timestamptz;
update public.vagas set respondida_em = coalesce(entrevista_em, now())
  where status in ('em_analise','entrevista','proposta') or entrevista_em is not null;

create function public.datar_curriculo() returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'INSERT' or new.curriculo is distinct from old.curriculo then
    new.curriculo_em := case when new.curriculo is not null then now() end;
  end if;
  return new;
end $$;
create trigger datar_curriculo before insert or update on public.cadastros for each row execute function public.datar_curriculo();

create function public.datar_vaga() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.enviada_em is null then
    new.curriculo_em := null;
  elsif tg_op = 'INSERT' or old.enviada_em is null then
    new.curriculo_em := (select c.curriculo_em from public.cadastros c where c.user_id = new.user_id);
  end if;
  -- "Encerrada" não diz se houve resposta: vale o que já estava marcado.
  if new.status in ('em_analise','entrevista','proposta') then
    new.respondida_em := coalesce(new.respondida_em, now());
  elsif new.status <> 'encerrada' then
    new.respondida_em := null;
  end if;
  return new;
end $$;
create trigger datar_vaga before insert or update on public.vagas for each row execute function public.datar_vaga();

revoke all on function public.datar_curriculo(), public.datar_vaga() from public, anon, authenticated;

commit;
