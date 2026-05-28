import type { RealtimeChannel } from '@supabase/supabase-js';

import { getSupabaseClient } from '@/services/supabase';
import type { DeviceRecord, JsonValue, MonitoringEvent } from '@/types/monitoring';

type ErrorCallback = (message: string) => void;
type SubscribedCallback = () => void;

function readString(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function readJsonValue(value: unknown): JsonValue | null {
  if (
    value === null ||
    typeof value === 'string' ||
    typeof value === 'number' ||
    typeof value === 'boolean' ||
    Array.isArray(value) ||
    (typeof value === 'object' && value !== null)
  ) {
    return value as JsonValue;
  }

  return null;
}

function parseDeviceRecord(row: Record<string, unknown>): DeviceRecord {
  return {
    id: readString(row.id),
    name: readString(row.name),
    user_id: readString(row.user_id) || null,
    created_at: readString(row.created_at),
  };
}

function parseMonitoringEvent(row: Record<string, unknown>): MonitoringEvent {
  return {
    id: readString(row.id),
    device_id: readString(row.device_id),
    event_type: readString(row.event_type),
    message: readString(row.message),
    metadata: readJsonValue(row.metadata),
    created_at: readString(row.created_at),
  };
}

function formatSubscriptionError(status: string, error: unknown): string {
  const detail =
    error && typeof error === 'object' && 'message' in error
      ? String((error as { message?: unknown }).message ?? '')
      : '';

  return detail ? `Realtime channel error (${status}): ${detail}.` : `Realtime channel error (${status}).`;
}

function subscribeChannel(
  channel: RealtimeChannel,
  onError?: ErrorCallback,
  onSubscribed?: SubscribedCallback
): () => void {
  channel.subscribe((status, error) => {
    if (status === 'SUBSCRIBED') {
      onSubscribed?.();
      return;
    }

    if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT') {
      onError?.(formatSubscriptionError(status, error));
    }
  });

  return () => {
    void getSupabaseClient().removeChannel(channel);
  };
}

function channelName(base: string): string {
  return `${base}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export async function fetchDevices(): Promise<DeviceRecord[]> {
  const { data, error } = await getSupabaseClient()
    .from('devices')
    .select('id,name,user_id,created_at')
    .order('created_at', { ascending: false });

  if (error) {
    throw error;
  }

  return (data ?? [])
    .map((row) => parseDeviceRecord(row as Record<string, unknown>))
    .filter((device) => device.id.length > 0);
}

export async function fetchEvents(limit = 100): Promise<MonitoringEvent[]> {
  const { data, error } = await getSupabaseClient()
    .from('events')
    .select('id,device_id,event_type,message,metadata,created_at')
    .order('created_at', { ascending: false })
    .limit(limit);

  if (error) {
    throw error;
  }

  return (data ?? [])
    .map((row) => parseMonitoringEvent(row as Record<string, unknown>))
    .filter((event) => event.id.length > 0);
}

export function subscribeToDeviceChanges(
  onUpsert: (device: DeviceRecord) => void,
  onError?: ErrorCallback,
  onSubscribed?: SubscribedCallback
): () => void {
  const channel = getSupabaseClient()
    .channel(channelName('devices-feed'))
    .on(
      'postgres_changes',
      {
        event: 'INSERT',
        schema: 'public',
        table: 'devices',
      },
      (payload) => {
        const device = parseDeviceRecord((payload.new ?? {}) as Record<string, unknown>);
        if (device.id) {
          onUpsert(device);
        }
      }
    )
    .on(
      'postgres_changes',
      {
        event: 'UPDATE',
        schema: 'public',
        table: 'devices',
      },
      (payload) => {
        const device = parseDeviceRecord((payload.new ?? {}) as Record<string, unknown>);
        if (device.id) {
          onUpsert(device);
        }
      }
    );

  return subscribeChannel(channel, onError, onSubscribed);
}

export function subscribeToEventInserts(
  onInsert: (event: MonitoringEvent) => void,
  onError?: ErrorCallback,
  onSubscribed?: SubscribedCallback
): () => void {
  const channel = getSupabaseClient()
    .channel(channelName('events-feed'))
    .on(
      'postgres_changes',
      {
        event: 'INSERT',
        schema: 'public',
        table: 'events',
      },
      (payload) => {
        const event = parseMonitoringEvent((payload.new ?? {}) as Record<string, unknown>);
        if (event.id) {
          onInsert(event);
        }
      }
    );

  return subscribeChannel(channel, onError, onSubscribed);
}
