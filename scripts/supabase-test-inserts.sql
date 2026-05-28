-- Monitorix MVP test data
-- Run this in Supabase SQL Editor.

-- 1) Create a test device and keep its id.
with new_device as (
  insert into public.devices (name, user_id)
  values ('PC-Samuel', null)
  returning id
)
insert into public.events (device_id, event_type, message, metadata)
select
  id,
  'USB_INSERTED',
  'USB key inserted',
  jsonb_build_object('port', 'USB-3', 'label', 'KINGSTON')
from new_device;

-- 2) Add extra events for a valid device automatically.
-- It uses the latest device; if none exists, it creates one first.
with target_device as (
  select id
  from public.devices
  order by created_at desc
  limit 1
),
created_if_missing as (
  insert into public.devices (name, user_id)
  select 'PC-Samuel', null
  where not exists (select 1 from target_device)
  returning id
),
device_for_events as (
  select id from target_device
  union all
  select id from created_if_missing
  limit 1
)
insert into public.events (device_id, event_type, message, metadata)
select
  id,
  'FILE_DELETED',
  'File deleted',
  jsonb_build_object('path', 'C:/Users/Samuel/Desktop/test.txt')
from device_for_events
union all
select
  id,
  'FILE_MODIFIED',
  'File modified',
  jsonb_build_object('path', 'C:/Users/Samuel/Documents/report.docx')
from device_for_events;

-- 3) Quick checks
select id, name, created_at from public.devices order by created_at desc limit 20;
select id, device_id, event_type, message, created_at from public.events order by created_at desc limit 50;
