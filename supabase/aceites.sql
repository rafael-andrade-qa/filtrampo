-- Rode uma vez no SQL Editor do Supabase, depois de cadastro.sql.
-- Guarda quem aceitou qual versão da política e quando. A data é sempre a do banco.
begin;

create table public.aceites (
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  versao text not null check (versao ~ '^\d{4}-\d{2}-\d{2}$'),
  aceito_em timestamptz not null default now(),
  primary key (user_id, versao)
);
alter table public.aceites enable row level security;
create policy "ler o proprio" on public.aceites for select to authenticated using (user_id = (select auth.uid()));
create policy "registrar o proprio" on public.aceites for insert to authenticated with check (user_id = (select auth.uid()));

-- O app só informa a versão: não escolhe a data, não altera e não apaga.
revoke all on public.aceites from public, anon, authenticated;
grant select, insert (versao) on public.aceites to authenticated;

-- Na criação da conta ainda não há login, então o aceite vem junto do pedido e é gravado aqui.
create function public.registrar_aceite() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  versao text := new.raw_user_meta_data ->> 'politica';
begin
  if versao ~ '^\d{4}-\d{2}-\d{2}$' then
    insert into public.aceites (user_id, versao) values (new.id, versao);
  end if;
  return new;
end $$;
revoke all on function public.registrar_aceite() from public, anon, authenticated;
create trigger registrar_aceite after insert on auth.users
  for each row execute function public.registrar_aceite();

commit;
