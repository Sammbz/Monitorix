import { useMemo, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, RefreshControl, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ThemedText } from '@/components/themed-text';
import { getMonitoringPalette } from '@/constants/monitoring-ui';
import { useMonitoringDevices } from '@/hooks/use-monitoring-devices';
import { useMonitoringEvents } from '@/hooks/use-monitoring-events';
import { useColorScheme } from '@/hooks/use-color-scheme';
import {
  buildEventContextLine,
  getEventPresentation,
  type EventGroup,
  type MonitoringEvent,
} from '@/types/monitoring';

type EventFilter = 'all' | 'important' | EventGroup;

const FILTERS: Array<{ key: EventFilter; label: string }> = [
  { key: 'all', label: 'All' },
  { key: 'important', label: 'Important' },
  { key: 'files', label: 'Files' },
  { key: 'folders', label: 'Folders' },
  { key: 'apps', label: 'Apps' },
  { key: 'usb', label: 'USB' },
];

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

function shortDeviceName(input: string): string {
  if (!input) {
    return 'Unknown device';
  }
  if (input.length <= 24) {
    return input;
  }
  return `${input.slice(0, 20)}...`;
}

export default function EventsScreen() {
  const scheme = useColorScheme();
  const palette = getMonitoringPalette(scheme);
  const insets = useSafeAreaInsets();
  const devicesState = useMonitoringDevices();
  const eventsState = useMonitoringEvents(350);
  const [activeFilter, setActiveFilter] = useState<EventFilter>('all');

  const deviceNameById = useMemo(
    () => new Map(devicesState.devices.map((device) => [device.id, device.name || device.id])),
    [devicesState.devices]
  );

  const filteredEvents = useMemo(() => {
    if (activeFilter === 'all') {
      return eventsState.events;
    }

    if (activeFilter === 'important') {
      return eventsState.events.filter((event) => {
        const tone = getEventPresentation(event.event_type).tone;
        return tone === 'danger' || tone === 'warning';
      });
    }

    return eventsState.events.filter(
      (event) => getEventPresentation(event.event_type).group === activeFilter
    );
  }, [activeFilter, eventsState.events]);

  const todayCount = useMemo(() => {
    const dayAgo = Date.now() - 24 * 60 * 60 * 1000;
    return eventsState.events.filter((event) => toTimestamp(event.created_at) >= dayAgo).length;
  }, [eventsState.events]);

  const configError = devicesState.configError ?? eventsState.configError;
  const error = devicesState.error ?? eventsState.error;
  const isLoading = eventsState.isLoading || devicesState.isLoading;
  const isRefreshing = eventsState.isRefreshing || devicesState.isRefreshing;

  const onRefresh = async () => {
    await Promise.all([devicesState.refresh(), eventsState.refresh()]);
  };

  const renderEvent = ({ item }: { item: MonitoringEvent }) => {
    const presentation = getEventPresentation(item.event_type);
    const context = buildEventContextLine(item.event_type, item.metadata);
    const deviceName = shortDeviceName(deviceNameById.get(item.device_id) ?? item.device_id);
    const tone = palette.tone[presentation.tone];

    return (
      <View style={[styles.eventCard, { backgroundColor: palette.cardBackground, borderColor: tone.border }]}>
        <View style={styles.eventTopRow}>
          <View style={[styles.badge, { backgroundColor: tone.background, borderColor: tone.border }]}>
            <ThemedText style={[styles.badgeText, { color: tone.text }]}>{presentation.label}</ThemedText>
          </View>
          <ThemedText style={[styles.eventTime, { color: palette.textMuted }]}>
            {formatRelativeTime(item.created_at)}
          </ThemedText>
        </View>

        <ThemedText style={[styles.eventSummary, { color: palette.title }]}>{presentation.summary}</ThemedText>

        {context ? <ThemedText style={[styles.eventContext, { color: palette.text }]}>{context}</ThemedText> : null}

        <View style={styles.eventFooter}>
          <ThemedText style={[styles.eventMeta, { color: palette.textMuted }]}>
            Device: {deviceName}
          </ThemedText>
          <ThemedText style={[styles.eventMeta, { color: palette.textMuted }]}>
            {formatDateTime(item.created_at)}
          </ThemedText>
        </View>
      </View>
    );
  };

  return (
    <View style={[styles.screen, { backgroundColor: palette.pageBackground }]}>
      <FlatList
        data={filteredEvents}
        keyExtractor={(item) => item.id}
        renderItem={renderEvent}
        showsVerticalScrollIndicator={false}
        contentContainerStyle={[
          styles.content,
          {
            paddingTop: insets.top + 10,
            paddingBottom: Math.max(30, insets.bottom + 14),
          },
        ]}
        refreshControl={
          <RefreshControl
            tintColor={palette.title}
            refreshing={isRefreshing}
            onRefresh={() => {
              void onRefresh();
            }}
          />
        }
        ListHeaderComponent={
          <View style={styles.headerBlock}>
            <View style={[styles.headerCard, { backgroundColor: palette.heroStart, borderColor: palette.border }]}>
              <View style={[styles.headerGlow, { backgroundColor: palette.heroEnd }]} />
              <ThemedText style={[styles.headerTitle, { color: palette.heroText }]}>
                Live activity
              </ThemedText>
              <ThemedText style={[styles.headerSubtitle, { color: palette.heroText }]}>
                Review recent actions at a glance: apps, USB, files, and folders.
              </ThemedText>
              <ThemedText style={[styles.headerKpi, { color: palette.heroText }]}>
                {todayCount} events in 24h
              </ThemedText>
            </View>

            <View style={styles.filterRow}>
              {FILTERS.map((filter) => {
                const selected = filter.key === activeFilter;
                return (
                  <Pressable
                    key={filter.key}
                    onPress={() => setActiveFilter(filter.key)}
                    style={[
                      styles.filterPill,
                      {
                        backgroundColor: selected ? palette.heroEnd : palette.cardBackground,
                        borderColor: selected ? palette.heroEnd : palette.border,
                      },
                    ]}>
                    <ThemedText
                      style={[
                        styles.filterPillText,
                        { color: selected ? palette.heroText : palette.textMuted },
                      ]}>
                      {filter.label}
                    </ThemedText>
                  </Pressable>
                );
              })}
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
                  Feed temporarily unstable
                </ThemedText>
                <ThemedText style={[styles.alertText, { color: palette.tone.warning.text }]}>
                  {error}
                </ThemedText>
              </View>
            ) : null}

            {isLoading ? (
              <View
                style={[
                  styles.loadingCard,
                  { backgroundColor: palette.cardBackground, borderColor: palette.border },
                ]}>
                <ActivityIndicator color={palette.title} />
                <ThemedText style={[styles.loadingText, { color: palette.text }]}>
                  Loading activity feed...
                </ThemedText>
              </View>
            ) : null}
          </View>
        }
        ListEmptyComponent={
          !isLoading && !configError ? (
            <View style={[styles.emptyCard, { backgroundColor: palette.cardBackground, borderColor: palette.border }]}>
              <ThemedText style={[styles.emptyTitle, { color: palette.title }]}>
                No events for this filter
              </ThemedText>
              <ThemedText style={[styles.emptyText, { color: palette.textMuted }]}>
                Try another filter or wait for the next PC activity.
              </ThemedText>
            </View>
          ) : null
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
  },
  content: {
    gap: 12,
    paddingHorizontal: 16,
    paddingTop: 16,
    paddingBottom: 30,
  },
  headerBlock: {
    gap: 10,
  },
  headerCard: {
    borderWidth: 1,
    borderRadius: 18,
    paddingVertical: 16,
    paddingHorizontal: 14,
    gap: 7,
    overflow: 'hidden',
  },
  headerGlow: {
    position: 'absolute',
    width: 220,
    height: 220,
    borderRadius: 999,
    right: -70,
    top: -70,
    opacity: 0.24,
  },
  headerTitle: {
    fontSize: 24,
    lineHeight: 28,
    fontWeight: '800',
  },
  headerSubtitle: {
    fontSize: 14,
    lineHeight: 20,
    opacity: 0.95,
  },
  headerKpi: {
    fontSize: 13,
    lineHeight: 18,
    fontWeight: '700',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  filterRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  filterPill: {
    borderWidth: 1,
    borderRadius: 999,
    paddingHorizontal: 11,
    paddingVertical: 7,
  },
  filterPillText: {
    fontSize: 12,
    lineHeight: 16,
    fontWeight: '700',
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
  eventCard: {
    borderWidth: 1,
    borderRadius: 14,
    paddingVertical: 12,
    paddingHorizontal: 12,
    gap: 7,
  },
  eventTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 8,
  },
  badge: {
    borderWidth: 1,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 5,
    maxWidth: '75%',
  },
  badgeText: {
    fontSize: 11,
    lineHeight: 14,
    fontWeight: '700',
    textTransform: 'uppercase',
  },
  eventTime: {
    fontSize: 12,
    lineHeight: 16,
    fontWeight: '600',
  },
  eventSummary: {
    fontSize: 16,
    lineHeight: 21,
    fontWeight: '700',
  },
  eventContext: {
    fontSize: 14,
    lineHeight: 19,
  },
  eventFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 10,
    flexWrap: 'wrap',
  },
  eventMeta: {
    fontSize: 12,
    lineHeight: 16,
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
});
