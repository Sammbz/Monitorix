# Monitorix PC Agent (Simple)

Version simplifiee d'agent PC pour Monitorix.

## Ce que fait cet agent

- Cree ou reutilise un appareil dans `public.devices`
- Envoie des evenements dans `public.events`
- Detecte:
  - fichiers/dossiers (creation, suppression, modification, deplacement)
  - applications (ouverte, fermee)
  - cle USB (insertion, retrait)

Evenements envoyes:

- `FILE_CREATED`, `FILE_DELETED`, `FILE_MODIFIED`, `FILE_MOVED`
- `DIRECTORY_CREATED`, `DIRECTORY_DELETED`, `DIRECTORY_MOVED`
- `APP_OPENED`, `APP_CLOSED`
- `USB_INSERTED`, `USB_REMOVED`
- `USB_DEVICE_CONNECTED`, `USB_DEVICE_DISCONNECTED`
- `AGENT_STARTED`, `AGENT_STOPPED`

## Prerequis

- Python 3.10+
- Schema Supabase deja cree (voir `scripts/supabase-schema.sql`)

## Installation

```powershell
cd pc-agent-simple
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuration

Variables principales dans `.env`:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` (recommande)
- `DEVICE_NAME`
- `WATCH_PATHS`

## Lancement

```powershell
cd pc-agent-simple
.\.venv\Scripts\python.exe main.py
```

Arret: `Ctrl+C`

## Notes

- Cet agent est volontairement simple: moins de filtres avances que `pc-agent`.
- Sur Windows, la detection USB est basee sur les lecteurs amovibles.
