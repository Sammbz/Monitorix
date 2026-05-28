import { useMemo } from 'react';
import { ActivityIndicator, RefreshControl, ScrollView, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ThemedText } from '@/components/themed-text';
import { getMonitoringPalette, type MonitoringTone } from '@/constants/monitoring-ui';
import { useMonitoringDevices } from '@/hooks/use-monitoring-devices';
import { useMonitoringEvents } from '@/hooks/use-monitoring-events';
import { useColorScheme } from '@/hooks/use-color-scheme';
import {
  buildEventContextLine,
  getEventPresentation,
  type MonitoringEvent,
} from '@/types/monitoring';

function toTimestamp(value: string): number {
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? 0 : parsed;
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return 'unknown date';
  }

  return date.toLocaleString('en-US', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatRelativeTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return 'unknown time';
  }

  const deltaSeconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (deltaSeconds < 45) {
    return 'just now';
  }
  if (deltaSeconds < 3600) {
    return `${Math.floor(deltaSeconds / 60)} min ago`;
  }
  if (deltaSeconds < 86400) {
    return `${Math.floor(deltaSeconds / 3600)} h ago`;
  }
  return `${Math.floor(deltaSeconds / 86400)} d ago`;
}

function buildLatestEventByDevice(events: MonitoringEvent[]): Map<string, MonitoringEvent> {
  const map = new Map<string, MonitoringEvent>();

  for (const event of events) {
    if (!map.has(event.device_id)) {
      map.set(event.device_id, event);
    }
  }

  return map;
}

function shortenId(id: string): string {
  if (id.length <= 10) {
    return id;
  }
  return `${id.slice(0, 6)}...${id.slice(-4)}`;
}

function activeWithinMinutes(event: MonitoringEvent | undefined, minutes: number): boolean {
  if (!event) {
    return false;
  }
  const timestamp = toTimestamp(event.created_at);
  if (timestamp === 0) {
    return false;
  }
  return Date.now() - timestamp <= minutes * 60 * 1000;
}

function statusMeta(
  configError: string | null,
  error: string | null,
  isLoading: boolean
): { tone: MonitoringTone; label: string; detail: string } {
  if (configError) {
    return {
      tone: 'danger',
      label: 'Configuration incomplete',
      detail: 'The connection to Supabase needs to be fixed.',
    };
  }
  if (error) {
    return {
      tone: 'warning',
      label: 'Connection unstable',
      detail: 'Some data may arrive with delay.',
    };
  }
  if (isLoading) {
    return {
      tone: 'info',
      label: 'Sync in progress',
      detail: 'Live data is loading.',
    };
  }
  return {
    tone: 'success',
    label: 'Monitoring active',
    detail: 'The system is running and sending activity updates.',
  };
}

export default function DevicesScreen() {
  const scheme = useColorScheme();
  const palette = getMonitoringPalette(scheme);
  const insets = useSafeAreaInsets();
  const devicesState = useMonitoringDevices();
  const eventsState = useMonitoringEvents(250);

  const latestEventByDevice = useMemo(
    () => buildLatestEventByDevice(eventsState.events),
    [eventsState.events]
  );

  const eventsLast24h = useMemo(() => {
    const dayAgo = Date.now() - 24 * 60 * 60 * 1000;
    return eventsState.events.filter((event) => toTimestamp(event.created_at) >= dayAgo).length;
  }, [eventsState.events]);

  const activeDevicesCount = useMemo(
    () =>
      devicesState.devices.filter((device) =>
        activeWithinMinutes(latestEventByDevice.get(device.id), 15)
      ).length,
    [devicesState.devices, latestEventByDevice]
  );

  const configError = devicesState.configError ?? eventsState.configError;
  const error = devicesState.error ?? eventsState.error;
  const isLoading = devicesState.isLoading || eventsState.isLoading;
  const isRefreshing = devicesState.isRefreshing || eventsState.isRefreshing;
  const headerStatus = statusMeta(configError, error, isLoading);

  const onRefresh = async () => {
    await Promise.all([devicesState.refresh(), eventsState.refresh()]);
  };

  return (
    <View style={[styles.screen, { backgroundColor: palette.pageBackground }]}>
      <ScrollView
        contentContainerStyle={[
          styles.content,
          {
            paddingTop: insets.top + 10,
            paddingBottom: Math.max(34, insets.bottom + 18),
          },
        ]}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            tintColor={palette.title}
            refreshing={isRefreshing}
            onRefresh={() => {
              void onRefresh();
            }}
          />
        }>
        <View
          style={[
            styles.heroCard,
            {
              borderColor: palette.border,
              shadowColor: palette.shadow,
              backgroundColor: palette.heroStart,
            },
          ]}>
          <View style={[styles.heroGlow, { backgroundColor: palette.heroEnd }]} />
          <View style={styles.statusRow}>
            <View
              style={[
                styles.statusDot,
                { backgroundColor: palette.tone[headerStatus.tone].text },
              ]}
            />
            <ThemedText style={[styles.statusText, { color: palette.heroText }]}>
              {headerStatus.label}
            </ThemedText>
          </View>
          <ThemedText style={[styles.heroTitle, { color: palette.heroText }]}>
            Monitorix Dashboard
          </ThemedText>
          <ThemedText style={[styles.heroSubtitle, { color: palette.heroText }]}>
            {headerStatus.detail}
          </ThemedText>
        </View>

        <View style={styles.kpiGrid}>
          <View style={[styles.kpiCard, { backgroundColor: palette.cardBackground, borderColor: palette.border }]}>
            <ThemedText style={[styles.kpiLabel, { color: palette.textMuted }]}>Tracked devices</ThemedText>
            <ThemedText style={[styles.kpiValue, { color: palette.title }]}>
              {devicesState.devices.length}
            </ThemedText>
          </View>
          <View style={[styles.kpiCard, { backgroundColor: palette.cardBackground, borderColor: palette.border }]}>
            <ThemedText style={[styles.kpiLabel, { color: palette.textMuted }]}>Active (15 min)</ThemedText>
            <ThemedText style={[styles.kpiValue, { color: palette.title }]}>{activeDevicesCount}</ThemedText>
          </View>
          <View style={[styles.kpiCard, { backgroundColor: palette.cardBackground, borderColor: palette.border }]}>
            <ThemedText style={[styles.kpiLabel, { color: palette.textMuted }]}>Events 24h</ThemedText>
            <ThemedText style={[styles.kpiValue, { color: palette.title }]}>{eventsLast24h}</ThemedText>
          </View>
        </View>

        {configError ? (
          <View
            style={[
              styles.alertCard,
              {
                backgroundColor: palette.tone.danger.background,
                borderColor: palette.tone.danger.border,
              },
            ]}>
            <ThemedText style={[styles.alertTitle, { color: palette.tone.danger.text }]}>
              Configuration needs attention
            </ThemedText>
            <ThemedText style={[styles.alertText, { color: palette.tone.danger.text }]}>
              {configError}
            </ThemedText>
          </View>
        ) : null}

        {!configError && error ? (
          <View
            style={[
              styles.alertCard,
              {
                backgroundColor: palette.tone.warning.background,
                borderColor: palette.tone.warning.border,
              },
            ]}>
            <ThemedText style={[styles.alertTitle, { color: palette.tone.warning.text }]}>
              Connection temporarily unstable
            </ThemedText>
            <ThemedText style={[styles.alertText, { color: palette.tone.warning.text }]}>
              {error}
            </ThemedText>
          </View>
        ) : null}

        {isLoading ? (
          <View style={[styles.loadingCard, { backgroundColor: palette.cardBackground, borderColor: palette.border }]}>
            <ActivityIndicator color={palette.title} />
            <ThemedText style={[styles.loadingText, { color: palette.text }]}>
              Loading devices...
            </ThemedText>
          </View>
        ) : null}

        {!isLoading && !configError && devicesState.devices.length === 0 ? (
          <View style={[styles.emptyCard, { backgroundColor: palette.cardBackground, borderColor: palette.border }]}>
            <ThemedText style={[styles.emptyTitle, { color: palette.title }]}>
              No devices detected
            </ThemedText>
            <ThemedText style={[styles.emptyText, { color: palette.textMuted }]}>
              Start the PC agent to see activity appear here.
            </ThemedText>
          </View>
        ) : null}

        {devicesState.devices.map((device) => {
          const latestEvent = latestEventByDevice.get(device.id);
          const presentation = latestEvent ? getEventPresentation(latestEvent.event_type) : null;
          const context = latestEvent
            ? buildEventContextLine(latestEvent.event_type, latestEvent.metadata)
            : null;
          const tone = presentation?.tone ?? 'neutral';

          return (
            <View
              key={device.id}
              style={[
                styles.deviceCard,
                {
                  backgroundColor: palette.cardBackground,
                  borderColor: palette.border,
                  shadowColor: palette.shadow,
                },
              ]}>
              <View style={styles.deviceHeader}>
                <ThemedText style={[styles.deviceName, { color: palette.title }]}>
                  {device.name || 'Unnamed device'}
                </ThemedText>
                <View
                  style={[
                    styles.statePill,
                    {
                      backgroundColor: palette.tone[tone].background,
                      borderColor: palette.tone[tone].border,
                    },
                  ]}>
                  <ThemedText style={[styles.statePillText, { color: palette.tone[tone].text }]}>
                    {presentation ? presentation.label : 'Pending'}
                  </ThemedText>
                </View>
              </View>

              <ThemedText style={[styles.deviceMeta, { color: palette.textMuted }]}>
                ID: {shortenId(device.id)} - Added on {formatDateTime(device.created_at)}
              </ThemedText>

              {latestEvent ? (
                <View style={[styles.latestCard, { backgroundColor: palette.cardAltBackground, borderColor: palette.border }]}>
                  <ThemedText style={[styles.latestTitle, { color: palette.title }]}>
                    {presentation?.summary}
                  </ThemedText>
                  {context ? (
                    <ThemedText style={[styles.latestContext, { color: palette.text }]}>
                      {context}
                    </ThemedText>
                  ) : null}
                  <ThemedText style={[styles.latestTime, { color: palette.textMuted }]}>
                    {formatRelativeTime(latestEvent.created_at)} - {formatDateTime(latestEvent.created_at)}
                  </ThemedText>
                </View>
              ) : (
                <View style={[styles.latestCard, { backgroundColor: palette.cardAltBackground, borderColor: palette.border }]}>
                  <ThemedText style={[styles.latestTitle, { color: palette.textMuted }]}>
                    No activity received yet for this device.
                  </ThemedText>
                </View>
              )}
            </View>
          );
        })}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
  },
  content: {
    gap: 14,
    padding: 16,
    paddingBottom: 34,
  },
  heroGlow: {
    position: 'absolute',
    width: 240,
    height: 240,
    borderRadius: 999,
    right: -70,
    top: -70,
    opacity: 0.24,
  },
  heroCard: {
    borderWidth: 1,
    borderRadius: 20,
    paddingVertical: 18,
    paddingHorizontal: 16,
    gap: 8,
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.2,
    shadowRadius: 18,
    elevation: 4,
    overflow: 'hidden',
  },
  statusRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  statusDot: {
    width: 10,
    height: 10,
    borderRadius: 999,
  },
  statusText: {
    fontSize: 12,
    lineHeight: 16,
    fontWeight: '700',
    textTransform: 'uppercase',
    letterSpacing: 0.6,
  },
  heroTitle: {
    fontSize: 24,
    lineHeight: 28,
    fontWeight: '800',
  },
  heroSubtitle: {
    fontSize: 14,
    lineHeight: 20,
    opacity: 0.95,
  },
  kpiGrid: {
    flexDirection: 'row',
    gap: 10,
  },
  kpiCard: {
    flex: 1,
    borderWidth: 1,
    borderRadius: 14,
    paddingVertical: 12,
    paddingHorizontal: 10,
    minHeight: 88,
    justifyContent: 'space-between',
  },
  kpiLabel: {
    fontSize: 12,
    lineHeight: 16,
    fontWeight: '600',
  },
  kpiValue: {
    fontSize: 28,
    lineHeight: 30,
    fontWeight: '800',
  },
  alertCard: {
    borderWidth: 1,
    borderRadius: 14,
    paddingVertical: 12,
    paddingHorizontal: 12,
    gap: 4,
  },
  alertTitle: {
    fontSize: 14,
    lineHeight: 18,
    fontWeight: '700',
  },
  alertText: {
    fontSize: 13,
    lineHeight: 18,
  },
  loadingCard: {
    borderWidth: 1,
    borderRadius: 14,
    paddingVertical: 14,
    paddingHorizontal: 12,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  loadingText: {
    fontSize: 14,
    lineHeight: 18,
  },
  emptyCard: {
    borderWidth: 1,
    borderRadius: 14,
    paddingVertical: 16,
    paddingHorizontal: 12,
    gap: 4,
  },
  emptyTitle: {
    fontSize: 16,
    lineHeight: 22,
    fontWeight: '700',
  },
  emptyText: {
    fontSize: 14,
    lineHeight: 19,
  },
  deviceCard: {
    borderWidth: 1,
    borderRadius: 16,
    paddingVertical: 12,
    paddingHorizontal: 12,
    gap: 8,
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.15,
    shadowRadius: 12,
    elevation: 2,
  },
  deviceHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    gap: 8,
  },
  deviceName: {
    fontSize: 18,
    lineHeight: 22,
    fontWeight: '800',
    flex: 1,
  },
  statePill: {
    borderWidth: 1,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  statePillText: {
    fontSize: 11,
    lineHeight: 14,
    fontWeight: '700',
    textTransform: 'uppercase',
  },
  deviceMeta: {
    fontSize: 12,
    lineHeight: 16,
  },
  latestCard: {
    borderWidth: 1,
    borderRadius: 12,
    paddingVertical: 10,
    paddingHorizontal: 10,
    gap: 3,
  },
  latestTitle: {
    fontSize: 14,
    lineHeight: 19,
    fontWeight: '700',
  },
  latestContext: {
    fontSize: 13,
    lineHeight: 18,
  },
  latestTime: {
    fontSize: 12,
    lineHeight: 16,
  },
});
