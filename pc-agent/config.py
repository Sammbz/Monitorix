from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_key: str
    supabase_user_id: str | None
    device_name: str
    watch_paths: tuple[Path, ...]
    file_watch_recursive: bool
    usb_poll_interval_seconds: float
    process_poll_interval_seconds: float
    process_min_visible_seconds: float
    process_only_taskbar_apps: bool
    process_only_user_installed: bool
    file_event_cooldown_seconds: float
    supabase_timeout_seconds: float
    log_level: str


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    return normalized in {"1", "true", "yes", "y", "on"}


def _as_float(value: str | None, default: float) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _default_watch_paths() -> tuple[Path, ...]:
    home = Path.home()
    candidates = (home / "Desktop", home / "Documents", home / "Downloads")
    return tuple(path for path in candidates if path.exists())


def _parse_watch_paths(raw: str | None) -> tuple[Path, ...]:
    if not raw:
        return _default_watch_paths()

    items = [part.strip() for part in raw.split(os.pathsep) if part.strip()]
    dedup: list[Path] = []

    for item in items:
        path = Path(item).expanduser()
        if path not in dedup:
            dedup.append(path)

    return tuple(dedup)


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if value:
        return value
    raise ValueError(f"Missing required environment variable: {name}")


def load_settings() -> Settings:
    supabase_url = _required("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip() or os.getenv(
        "SUPABASE_ANON_KEY", ""
    ).strip()

    if not supabase_key:
        raise ValueError(
            "Missing required environment variable: SUPABASE_SERVICE_ROLE_KEY or SUPABASE_ANON_KEY"
        )

    return Settings(
        supabase_url=supabase_url,
        supabase_key=supabase_key,
        supabase_user_id=os.getenv("SUPABASE_USER_ID", "").strip() or None,
        device_name=os.getenv("DEVICE_NAME", os.getenv("COMPUTERNAME", "PC-Agent")).strip(),
        watch_paths=_parse_watch_paths(os.getenv("WATCH_PATHS")),
        file_watch_recursive=_as_bool(os.getenv("FILE_WATCH_RECURSIVE"), True),
        usb_poll_interval_seconds=max(_as_float(os.getenv("USB_POLL_INTERVAL_SECONDS"), 2.0), 0.2),
        process_poll_interval_seconds=max(
            _as_float(os.getenv("PROCESS_POLL_INTERVAL_SECONDS"), 1.5), 0.3
        ),
        process_min_visible_seconds=max(
            _as_float(os.getenv("PROCESS_MIN_VISIBLE_SECONDS"), 6.0), 0.5
        ),
        process_only_taskbar_apps=_as_bool(os.getenv("PROCESS_ONLY_TASKBAR_APPS"), True),
        process_only_user_installed=_as_bool(os.getenv("PROCESS_ONLY_USER_INSTALLED"), True),
        file_event_cooldown_seconds=max(
            _as_float(os.getenv("FILE_EVENT_COOLDOWN_SECONDS"), 1.0), 0.0
        ),
        supabase_timeout_seconds=max(_as_float(os.getenv("SUPABASE_TIMEOUT_SECONDS"), 10.0), 1.0),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
