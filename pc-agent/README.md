# Monitorix PC Agent

Windows-oriented Python agent that watches local activity and pushes events to Supabase.

## Features

- Application events: `APP_OPENED`, `APP_CLOSED` (visible apps only)
- File events: `FILE_CREATED`, `FILE_DELETED`, `FILE_MODIFIED`, `FILE_MOVED`
- Directory events: `DIRECTORY_CREATED`, `DIRECTORY_DELETED`, `DIRECTORY_MOVED`
- USB drive events: `USB_INSERTED`, `USB_REMOVED` (Windows)
- USB device events: `USB_DEVICE_CONNECTED`, `USB_DEVICE_DISCONNECTED` (Windows, CIM-based)
- Automatic device registration in `public.devices`
- Event inserts into `public.events`

Note: file copy operations are usually reported by the OS as create events.
`FILE_CREATED` and `DIRECTORY_CREATED` include `inferred_operation=created_or_copied`.

By default, application tracking excludes Windows/system apps and keeps user-installed visible apps.
You can control this with `PROCESS_ONLY_USER_INSTALLED` in `.env`.
You can also restrict to apps that appear in the Windows taskbar with `PROCESS_ONLY_TASKBAR_APPS=true`.
To ignore apps that open/close automatically, use `PROCESS_MIN_VISIBLE_SECONDS` (default: 6).

## Prerequisites

- Python 3.10+
- Supabase schema already created:
  - `scripts/supabase-schema.sql`
  - `scripts/supabase-realtime-fix.sql`

## Setup

1. Create environment file:

```powershell
cd pc-agent
Copy-Item .env.example .env
```

2. Fill `.env`:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` (recommended)
- `DEVICE_NAME`
- `WATCH_PATHS`

3. Install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
python main.py
```

Stop with `Ctrl+C`.
