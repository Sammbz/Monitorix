export type JsonValue =
  | string
  | number
  | boolean
  | null
  | { [key: string]: JsonValue | undefined }
  | JsonValue[];

export type DeviceRecord = {
  id: string;
  name: string;
  user_id?: string | null;
  created_at: string;
};

export type MonitoringEvent = {
  id: string;
  device_id: string;
  event_type: string;
  message: string;
  metadata: JsonValue | null;
  created_at: string;
};

export type EventGroup = 'files' | 'folders' | 'apps' | 'usb' | 'system' | 'other';

export type EventTone = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

export type EventPresentation = {
  label: string;
  summary: string;
  group: EventGroup;
  tone: EventTone;
};

const EVENT_MAP: Record<string, EventPresentation> = {
  APP_OPENED: {
    label: 'App opened',
    summary: 'An application was just launched.',
    group: 'apps',
    tone: 'info',
  },
  APP_CLOSED: {
    label: 'App closed',
    summary: 'An application was just closed.',
    group: 'apps',
    tone: 'neutral',
  },
  FILE_CREATED: {
    label: 'File created',
    summary: 'A new file was detected.',
    group: 'files',
    tone: 'success',
  },
  FILE_DELETED: {
    label: 'File deleted',
    summary: 'A file was deleted.',
    group: 'files',
    tone: 'danger',
  },
  FILE_MODIFIED: {
    label: 'File modified',
    summary: 'A file was modified.',
    group: 'files',
    tone: 'info',
  },
  FILE_MOVED: {
    label: 'File moved',
    summary: 'A file changed location.',
    group: 'files',
    tone: 'warning',
  },
  DIRECTORY_CREATED: {
    label: 'Folder created',
    summary: 'A new folder was detected.',
    group: 'folders',
    tone: 'success',
  },
  DIRECTORY_DELETED: {
    label: 'Folder deleted',
    summary: 'A folder was deleted.',
    group: 'folders',
    tone: 'danger',
  },
  DIRECTORY_MOVED: {
    label: 'Folder moved',
    summary: 'A folder changed location.',
    group: 'folders',
    tone: 'warning',
  },
  USB_INSERTED: {
    label: 'USB drive inserted',
    summary: 'A USB drive was inserted.',
    group: 'usb',
    tone: 'success',
  },
  USB_REMOVED: {
    label: 'USB drive removed',
    summary: 'A USB drive was removed.',
    group: 'usb',
    tone: 'warning',
  },
  USB_DEVICE_CONNECTED: {
    label: 'USB device connected',
    summary: 'A USB device was connected.',
    group: 'usb',
    tone: 'success',
  },
  USB_DEVICE_DISCONNECTED: {
    label: 'USB device disconnected',
    summary: 'A USB device was disconnected.',
    group: 'usb',
    tone: 'warning',
  },
  AGENT_STARTED: {
    label: 'Monitoring started',
    summary: 'The monitoring agent was started.',
    group: 'system',
    tone: 'info',
  },
  AGENT_STOPPED: {
    label: 'Monitoring stopped',
    summary: 'The monitoring agent was stopped.',
    group: 'system',
    tone: 'neutral',
  },
};

export function eventTypeToLabel(eventType: string): string {
  if (!eventType) {
    return 'UNKNOWN';
  }

  return eventType
    .toUpperCase()
    .split('_')
    .filter(Boolean)
    .map((segment) => segment[0] + segment.slice(1).toLowerCase())
    .join(' ');
}

export function getEventPresentation(eventType: string): EventPresentation {
  const normalized = (eventType || '').trim().toUpperCase();
  const mapped = EVENT_MAP[normalized];
  if (mapped) {
    return mapped;
  }

  return {
    label: eventTypeToLabel(normalized || 'UNKNOWN'),
    summary: 'New activity detected.',
    group: 'other',
    tone: 'neutral',
  };
}

export function eventTypeColor(eventType: string): string {
  const tone = getEventPresentation(eventType).tone;

  if (tone === 'danger') {
    return '#C62828';
  }
  if (tone === 'warning') {
    return '#EF6C00';
  }
  if (tone === 'success') {
    return '#2E7D32';
  }
  if (tone === 'info') {
    return '#1565C0';
  }
  return '#546E7A';
}

function metadataRecord(metadata: JsonValue | null): Record<string, JsonValue | undefined> | null {
  if (!metadata || typeof metadata !== 'object' || Array.isArray(metadata)) {
    return null;
  }
  return metadata;
}

function readMetadataString(
  metadata: Record<string, JsonValue | undefined>,
  key: string
): string | null {
  const raw = metadata[key];
  if (typeof raw !== 'string') {
    return null;
  }
  const value = raw.trim();
  return value ? value : null;
}

function basename(input: string): string {
  const normalized = input.replace(/\\/g, '/');
  const parts = normalized.split('/').filter(Boolean);
  return parts.length > 0 ? parts[parts.length - 1] : input;
}

export function buildEventContextLine(eventType: string, metadata: JsonValue | null): string | null {
  const record = metadataRecord(metadata);
  if (!record) {
    return null;
  }

  const normalized = eventType.toUpperCase();
  const path = readMetadataString(record, 'path');
  const srcPath = readMetadataString(record, 'src_path');
  const destPath = readMetadataString(record, 'dest_path');
  const drive = readMetadataString(record, 'drive');
  const name = readMetadataString(record, 'name');
  const exe = readMetadataString(record, 'exe');

  if (srcPath && destPath) {
    return `From ${basename(srcPath)} to ${basename(destPath)}`;
  }

  if (path && normalized.includes('DIRECTORY')) {
    return `Folder: ${basename(path)}`;
  }

  if (path && normalized.includes('FILE')) {
    return `File: ${basename(path)}`;
  }

  if (drive) {
    return `Drive: ${drive}`;
  }

  if (name && normalized.includes('USB')) {
    return `Device: ${name}`;
  }

  if (name && normalized.includes('APP')) {
    return `App: ${name}`;
  }

  if (exe && normalized.includes('APP')) {
    return `App: ${basename(exe)}`;
  }

  const watchPaths = record.watch_paths;
  if (Array.isArray(watchPaths)) {
    const first = watchPaths.find((item) => typeof item === 'string') as string | undefined;
    if (first) {
      return `Watched folder: ${basename(first)}`;
    }
  }

  return null;
}
