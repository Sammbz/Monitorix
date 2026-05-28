-- Monitorix base schema (MVP)
-- Run this first in Supabase SQL Editor.

create extension if not exists pgcrypto;

create table if not exists public.devices (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  user_id uuid null,
  created_at timestamptz not null default now()
);

create table if not exists public.events (
  id uuid primary key default gen_random_uuid(),
  device_id uuid not null references public.devices(id) on delete cascade,
  event_type text not null,
  message text not null,
  metadata jsonb null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_events_device_id on public.events(device_id);
create index if not exists idx_events_created_at on public.events(created_at desc);
create index if not exists idx_devices_created_at on public.devices(created_at desc);
