-- Royal League · instalación en Supabase (pegar en SQL Editor y pulsar Run)
create table if not exists public.rl_leagues(
  code text primary key,
  owner uuid not null default auth.uid() references auth.users(id) on delete cascade,
  data jsonb not null,
  updated_at timestamptz not null default now()
);
create table if not exists public.rl_submissions(
  id uuid primary key default gen_random_uuid(),
  code text not null references public.rl_leagues(code) on update cascade on delete cascade,
  kind text not null check (kind in ('team','card')),
  payload jsonb not null check (octet_length(payload::text) < 20000),
  created_at timestamptz not null default now()
);
alter table public.rl_leagues enable row level security;
alter table public.rl_submissions enable row level security;
drop policy if exists "rl owner all" on public.rl_leagues;
create policy "rl owner all" on public.rl_leagues for all to authenticated
  using (owner = auth.uid()) with check (owner = auth.uid());
drop policy if exists "rl owner reads subs" on public.rl_submissions;
create policy "rl owner reads subs" on public.rl_submissions for select to authenticated
  using (exists (select 1 from public.rl_leagues l where l.code = rl_submissions.code and l.owner = auth.uid()));
drop policy if exists "rl owner deletes subs" on public.rl_submissions;
create policy "rl owner deletes subs" on public.rl_submissions for delete to authenticated
  using (exists (select 1 from public.rl_leagues l where l.code = rl_submissions.code and l.owner = auth.uid()));
drop policy if exists "rl class submits" on public.rl_submissions;
create policy "rl class submits" on public.rl_submissions for insert to anon, authenticated
  with check (kind in ('team','card'));
-- El alumnado solo lee la liga de su código, sin los datos privados (chica/chico)
create or replace function public.rl_get_league(p_code text) returns jsonb
  language sql security definer set search_path = public stable
  as $$ select data - 'priv' from public.rl_leagues where code = upper(p_code) $$;
revoke all on function public.rl_get_league(text) from public;
grant execute on function public.rl_get_league(text) to anon, authenticated;
