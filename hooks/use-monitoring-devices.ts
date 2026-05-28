import { useCallback, useEffect, useState } from 'react';

import { fetchDevices, subscribeToDeviceChanges } from '@/services/monitoring-service';
import { getSupabaseConfigError } from '@/services/supabase';
import type { DeviceRecord } from '@/types/monitoring';

type UseMonitoringDevicesResult = {
  devices: DeviceRecord[];
  isLoading: boolean;
  isRefreshing: boolean;
  error: string | null;
  configError: string | null;
  refresh: () => Promise<void>;
};

const AUTO_REFRESH_INTERVAL_MS = 15000;

function toTimestamp(value: string): number {
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? 0 : parsed;
}

function sortDevices(devices: DeviceRecord[]): DeviceRecord[] {
  return [...devices].sort((a, b) => toTimestamp(b.created_at) - toTimestamp(a.created_at));
}

function upsertDevice(current: DeviceRecord[], incoming: DeviceRecord): DeviceRecord[] {
  const index = current.findIndex((device) => device.id === incoming.id);

  if (index === -1) {
    return sortDevices([incoming, ...current]);
  }

  const next = [...current];
  next[index] = incoming;
  return sortDevices(next);
}

function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) {
    return error.message;
  }

  return 'Unknown error while loading devices.';
}

function clearRealtimeError(current: string | null): string | null {
  return current && current.startsWith('Realtime channel error') ? null : current;
}

export function useMonitoringDevices(): UseMonitoringDevicesResult {
  const configError = getSupabaseConfigError();
  const [devices, setDevices] = useState<DeviceRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDevices = useCallback(async () => {
    if (configError) {
      setIsLoading(false);
      setError(configError);
      return;
    }

    try {
      setError(null);
      const nextDevices = await fetchDevices();
      setDevices(sortDevices(nextDevices));
    } catch (loadError) {
      setError(errorMessage(loadError));
    } finally {
      setIsLoading(false);
    }
  }, [configError]);

  const refresh = useCallback(async () => {
    setIsRefreshing(true);
    await loadDevices();
    setIsRefreshing(false);
  }, [loadDevices]);

  useEffect(() => {
    void loadDevices();
  }, [loadDevices]);

  useEffect(() => {
    if (configError) {
      return;
    }

    const interval = setInterval(() => {
      void loadDevices();
    }, AUTO_REFRESH_INTERVAL_MS);

    return () => {
      clearInterval(interval);
    };
  }, [configError, loadDevices]);

  useEffect(() => {
    if (configError) {
      return;
    }

    return subscribeToDeviceChanges(
      (incoming) => {
        setDevices((current) => upsertDevice(current, incoming));
      },
      (subscriptionError) => {
        setError(subscriptionError);
      },
      () => {
        setError((current) => clearRealtimeError(current));
      }
    );
  }, [configError]);

  return {
    devices,
    isLoading,
    isRefreshing,
    error,
    configError,
    refresh,
  };
}
