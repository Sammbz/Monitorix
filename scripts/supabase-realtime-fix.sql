-- Fix common causes of "Realtime channel error (CHANNEL_ERROR)"
-- Run this in Supabase SQL Editor.
-- If tables do not exist yet, run scripts/supabase-schema.sql first.

-- 1) Make sure tables are published to Realtime.
do $$
begin
  if to_regclass('public.devices') is not null
     and not exists (
    select 1
    from pg_publication_tables
    where pubname = 'supabase_realtime'
      and schemaname = 'public'
      and tablename = 'devices'
  ) then
    execute 'alter publication supabase_realtime add table public.devices';
  end if;

  if to_regclass('public.events') is not null
     and not exists (
    select 1
    from pg_publication_tables
    where pubname = 'supabase_realtime'
      and schemaname = 'public'
      and tablename = 'events'
  ) then
    execute 'alter publication supabase_realtime add table public.events';
  end if;
end $$;

-- 2) Read permissions for mobile clients (anon + authenticated).
grant usage on schema public to anon, authenticated;
do $$
begin
  if to_regclass('public.devices') is not null then
    execute 'grant select on table public.devices to anon, authenticated';
  end if;

  if to_regclass('public.events') is not null then
    execute 'grant select on table public.events to anon, authenticated';
  end if;
end $$;

-- 3) RLS policies for SELECT (anon + authenticated).
do $$
begin
  if to_regclass('public.devices') is not null then
    execute 'alter table public.devices enable row level security';
  end if;

  if to_regclass('public.events') is not null then
    execute 'alter table public.events enable row level security';
  end if;
end $$;

do $$
begin
  if to_regclass('public.devices') is not null
     and not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'devices'
      and policyname = 'anon_read_devices'
  ) then
    execute 'create policy anon_read_devices on public.devices for select to anon using (true)';
  end if;

  if to_regclass('public.devices') is not null
     and not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'devices'
      and policyname = 'authenticated_read_devices'
  ) then
    execute 'create policy authenticated_read_devices on public.devices for select to authenticated using (true)';
  end if;

  if to_regclass('public.events') is not null
     and not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'events'
      and policyname = 'anon_read_events'
  ) then
    execute 'create policy anon_read_events on public.events for select to anon using (true)';
  end if;

  if to_regclass('public.events') is not null
     and not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'events'
      and policyname = 'authenticated_read_events'
  ) then
    execute 'create policy authenticated_read_events on public.events for select to authenticated using (true)';
  end if;
end $$;

-- 4) Verify setup.
select schemaname, tablename
from pg_publication_tables
where pubname = 'supabase_realtime'
  and schemaname = 'public'
  and tablename in ('devices', 'events')
order by tablename;

select tablename, policyname, permissive, roles, cmd
from pg_policies
where schemaname = 'public'
  and tablename in ('devices', 'events')
order by tablename, policyname;

select grantee, table_name, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name in ('devices', 'events')
  and grantee in ('anon', 'authenticated')
  and privilege_type = 'SELECT'
order by table_name, grantee;
