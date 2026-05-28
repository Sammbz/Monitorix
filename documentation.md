# 📡 PC Monitoring Mobile App --- Documentation

## 🧠 Overview

This project is a real-time monitoring system that allows a mobile
application to receive activity events occurring on a computer.

The system detects events such as:

- USB insertion\
- File deletion\
- File creation/modification

These events are sent to Supabase and displayed in real time on the
mobile app.

---

## 🏗️ System Architecture

    PC Agent (Python)
            │
            │ HTTPS
            ▼
    Supabase (Database + Realtime)
            │
            │ WebSocket
            ▼
    Mobile App (Expo React Native)

### Flow

1.  The PC agent detects a system event\
2.  The agent sends the event to Supabase\
3.  Supabase stores the event\
4.  The mobile app receives the event in real time

---

## 🖥️ PC Agent

### Responsibilities

- Monitor system activity\
- Detect events\
- Send events to Supabase

### Folder Structure

    pc-agent/
     ├── main.py
     ├── watchers/
     │    ├── usb_watcher.py
     │    └── file_watcher.py
     ├── services/
     │    └── supabase_client.py
     └── config.py

---

### Event Format

All events must follow this structure:

```json
{
  "device_id": "PC-Samuel",
  "event_type": "FILE_DELETED",
  "message": "File deleted",
  "metadata": {
    "path": "C:/Users/..."
  }
}
```

---

## ☁️ Supabase Backend

### Tables

#### devices

column type

---

id uuid
name text
user_id uuid
created_at timestamptz

---

#### events

column type

---

id uuid
device_id uuid
event_type text
message text
metadata jsonb
created_at timestamptz

---

### Realtime

Supabase Realtime listens to:

- INSERT on events table

The mobile app subscribes to these changes.

---

## 📱 Mobile Application

Built with:

- Expo\
- React Native\
- Supabase JS

---

### Responsibilities

- Authenticate user (future)\
- Display devices\
- Show event history\
- Receive realtime updates

---

### Suggested Structure

    mobile-app/
     └── src/
          ├── screens/
          ├── components/
          ├── services/
          ├── hooks/
          └── navigation/

---

## 🔐 Security Notes

⚠️ Important for production:

- Enable Row Level Security (RLS)\
- Never expose service_role key\
- Each device should be linked to a user\
- Add authentication before production

For MVP:

- anon key is acceptable\
- Basic device_id is sufficient

---

## 🚀 MVP Scope

The MVP includes:

- File deletion detection\
- USB detection\
- Event upload to Supabase\
- Realtime mobile display

Not included yet:

- Push notifications\
- Multi-user support\
- Advanced security\
- Background persistence

---

## 🧩 Future Improvements

Planned enhancements:

- Push notifications\
- Device management\
- User authentication\
- Advanced analytics\
- Windows service mode for agent\
- macOS support

---

## ⚖️ Legal & Privacy

This software monitors computer activity.

Before production use:

- Obtain user consent\
- Inform monitored users\
- Respect local privacy laws\
- Avoid unauthorized surveillance

---

## 👨‍💻 Author

Samuel --- PC Monitoring System Project

---

## 📌 Status

Current phase: **MVP Development**
