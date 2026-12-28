-- Rode uma vez no SQL Editor do Supabase, depois de aceites.sql e areas.sql. Só é preciso para o robô no servidor.
-- O robô entra com um login próprio, que não lê nem altera nenhuma tabela: só chama as três funções abaixo.
-- Assim o servidor nunca guarda a chave secreta, que abriria os dados de todos.
-- Para autorizar um login: insert into public.robos select id from auth.users where email = '...';
begin;

create table public.robos (
  user_id uuid primary key references auth.users on delete cascade
);
alter table public.robos enable row level security;
revoke all on public.robos from public, anon, authenticated;

create function public.exigir_robo() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not exists (select 1 from public.robos where user_id = auth.uid()) then
    raise exception 'Só o robô pode fazer isso.' using errcode = '42501';
  end if;
end $$;

-- Só atende quem tem cadastro, aceitou a política e não pausou.
create function public.robo_atende(pessoa uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.cadastros where user_id = pessoa)
    and exists (select 1 from public.aceites where user_id = pessoa)
    and not exists (select 1 from public.robo where user_id = pessoa and pausado);
$$;

-- As regras de cada pessoa, campo a campo: sem e-mail e sem currículo. Coluna nova não vaza sozinha.
create function public.robo_pessoas() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.exigir_robo();
  return (select coalesce(jsonb_agg(jsonb_build_object(
      'pessoa', c.user_id,
      'cadastro', jsonb_build_object('cargo', c.cargo, 'niveis', c.niveis, 'termos', c.termos, 'modelos', c.modelos, 'cidade', c.cidade,
        'contratos', c.contratos, 'pisos', c.pisos, 'ingles', c.ingles, 'bloqueio', c.bloqueio,
        'habilidades', c.habilidades, 'nota_minima', c.nota_minima, 'onde', c.onde),
      'grupos', coalesce((select a.grupos from public.vagas_afirmativas a where a.user_id = c.user_id), '{}'),
      'respostas', coalesce((select jsonb_object_agg(p.habilidade, p.anos) from public.perguntas p
        where p.user_id = c.user_id and p.anos is not null), '{}'))), '[]')
    from public.cadastros c where public.robo_atende(c.user_id));
end $$;

-- Vagas já gravadas da pessoa, 500 por vez. Próximo passo, compromisso e datas de envio ficam de fora.
create function public.robo_vagas(pessoa uuid, pular integer default 0) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.exigir_robo();
  if not public.robo_atende(pessoa) then return '[]'; end if;
  return (select coalesce(jsonb_agg(to_jsonb(x)), '[]') from (
    select id, chave, titulo, empresa, link, canal, local, nivel, contrato, salario_max, nota, preliminar, motivo,
      requisitos, avisos, descricao, status, publicada_em, criada_em, modalidade, internacional
    from public.vagas where user_id = pessoa order by criada_em desc, id limit 500 offset pular) x);
end $$;

-- Grava uma rodada inteira ou nada. Nunca mexe em vaga que a pessoa já decidiu.
create function public.robo_gravar(pessoa uuid, novas jsonb, mudancas jsonb, faltam text[], novo_resumo jsonb) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  perform public.exigir_robo();
  if not public.robo_atende(pessoa) then return false; end if;
  insert into public.vagas (user_id, chave, titulo, empresa, link, canal, local, nivel, contrato, salario_max, nota,
      preliminar, motivo, requisitos, avisos, descricao, status, publicada_em, modalidade, internacional)
    select pessoa, n.chave, n.titulo, n.empresa, n.link, n.canal, n.local, n.nivel, n.contrato, n.salario_max, n.nota,
      coalesce(n.preliminar, false), n.motivo, coalesce(n.requisitos, '[]'), coalesce(n.avisos, '[]'), n.descricao, n.status, n.publicada_em, n.modalidade, coalesce(n.internacional, false)
    from jsonb_populate_recordset(null::public.vagas, novas) n where n.status in ('nova', 'descartada')
    on conflict (user_id, chave) do nothing;
  update public.vagas v set titulo = m.titulo, empresa = m.empresa, link = m.link, canal = m.canal, local = m.local,
      nivel = m.nivel, contrato = m.contrato, salario_max = m.salario_max, nota = m.nota, preliminar = coalesce(m.preliminar, false),
      motivo = m.motivo, requisitos = coalesce(m.requisitos, '[]'), avisos = coalesce(m.avisos, '[]'), descricao = m.descricao,
      status = m.status, publicada_em = m.publicada_em, modalidade = m.modalidade, internacional = coalesce(m.internacional, false)
    from jsonb_populate_recordset(null::public.vagas, mudancas) m
    where v.id = m.id and v.user_id = pessoa and v.status in ('nova', 'descartada') and m.status in ('nova', 'descartada');
  insert into public.perguntas (user_id, habilidade) select distinct pessoa, f from unnest(faltam) f
    on conflict (user_id, habilidade) do nothing;
  insert into public.robo (user_id, ultima_rodada, resumo) values (pessoa, now(), novo_resumo)
    on conflict (user_id) do update set ultima_rodada = excluded.ultima_rodada, resumo = excluded.resumo;
  return true;
end $$;

revoke all on function public.exigir_robo(), public.robo_atende(uuid), public.robo_pessoas(), public.robo_vagas(uuid, integer),
  public.robo_gravar(uuid, jsonb, jsonb, text[], jsonb) from public, anon, authenticated;
grant execute on function public.robo_pessoas(), public.robo_vagas(uuid, integer),
  public.robo_gravar(uuid, jsonb, jsonb, text[], jsonb) to authenticated;

commit;
