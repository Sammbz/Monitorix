import { useCallback, useEffect, useState } from 'react';

import { fetchEvents, subscribeToEventInserts } from '@/services/monitoring-service';
import { getSupabaseConfigError } from '@/services/supabase';
import type { MonitoringEvent } from '@/types/monitoring';

type UseMonitoringEventsResult = {
  events: MonitoringEvent[];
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

function sortEvents(events: MonitoringEvent[]): MonitoringEvent[] {
  return [...events].sort((a, b) => toTimestamp(b.created_at) - toTimestamp(a.created_at));
}

function insertEvent(
  current: MonitoringEvent[],
  incoming: MonitoringEvent,
  limit: number
): MonitoringEvent[] {
  const next = [incoming, ...current.filter((event) => event.id !== incoming.id)];
  return sortEvents(next).slice(0, limit);
}

function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) {
    return error.message;
  }

  return 'Unknown error while loading events.';
}

function clearRealtimeError(current: string | null): string | null {
  return current && current.startsWith('Realtime channel error') ? null : current;
}

export function useMonitoringEvents(limit = 100): UseMonitoringEventsResult {
  const configError = getSupabaseConfigError();
  const [events, setEvents] = useState<MonitoringEvent[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadEvents = useCallback(async () => {
    if (configError) {
      setIsLoading(false);
      setError(configError);
      return;
    }

    try {
      setError(null);
      const nextEvents = await fetchEvents(limit);
      setEvents(sortEvents(nextEvents));
    } catch (loadError) {
      setError(errorMessage(loadError));
    } finally {
      setIsLoading(false);
    }
  }, [configError, limit]);

  const refresh = useCallback(async () => {
    setIsRefreshing(true);
    await loadEvents();
    setIsRefreshing(false);
  }, [loadEvents]);

  useEffect(() => {
    void loadEvents();
  }, [loadEvents]);

  useEffect(() => {
    if (configError) {
      return;
    }

    const interval = setInterval(() => {
      void loadEvents();
    }, AUTO_REFRESH_INTERVAL_MS);

    return () => {
      clearInterval(interval);
    };
  }, [configError, loadEvents]);

  useEffect(() => {
    if (configError) {
      return;
    }

    return subscribeToEventInserts(
      (incoming) => {
        setEvents((current) => insertEvent(current, incoming, limit));
      },
      (subscriptionError) => {
        setError(subscriptionError);
      },
      () => {
        setError((current) => clearRealtimeError(current));
      }
    );
  }, [configError, limit]);

  return {
    events,
    isLoading,
    isRefreshing,
    error,
    configError,
    refresh,
  };
}
