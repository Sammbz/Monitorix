from __future__ import annotations

import ctypes
import json
import logging
import os
import platform
import queue
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import psutil
import requests
from dotenv import load_dotenv
from watchdog.events import FileSystemEvent, FileSystemEventHandler, FileSystemMovedEvent
from watchdog.observers import Observer

logger = logging.getLogger("pc-agent-simple")

_DRIVE_REMOVABLE = 2
EventItem = tuple[str, str, dict[str, Any]]
EventCallback = Callable[[str, str, dict[str, Any]], None]

SYSTEM_PROCESS_NAMES = {
    "applicationframehost.exe",
    "backgroundtaskhost.exe",
    "conhost.exe",
    "ctfmon.exe",
    "dllhost.exe",
    "dwm.exe",
    "lockapp.exe",
    "msedgewebview2.exe",
    "runtimebroker.exe",
    "searchapp.exe",
    "searchhost.exe",
    "securityhealthsystray.exe",
    "shellexperiencehost.exe",
    "startmenuexperiencehost.exe",
    "taskhostw.exe",
    "textinputhost.exe",
    "widgets.exe",
}


@dataclass(frozen=True)
class Config:
    supabase_url: str
    supabase_key: str
    device_name: str
    watch_paths: tuple[Path, ...]
    file_watch_recursive: bool
    file_event_cooldown_seconds: float
    usb_poll_interval_seconds: float
    process_poll_interval_seconds: float
    process_min_visible_seconds: float
    process_only_user_apps: bool
    supabase_timeout_seconds: float
    log_level: str


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _as_float(value: str | None, default: float) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if value:
        return value
    raise ValueError(f"Missing required environment variable: {name}")


def _default_watch_paths() -> tuple[Path, ...]:
    home = Path.home()
    candidates = (home / "Desktop", home / "Documents", home / "Downloads")
    return tuple(path for path in candidates if path.exists())


def _parse_watch_paths(raw: str | None) -> tuple[Path, ...]:
    if not raw:
        return _default_watch_paths()

    seen: list[Path] = []
    for item in [part.strip() for part in raw.split(os.pathsep) if part.strip()]:
        path = Path(item).expanduser()
        if path not in seen:
            seen.append(path)
    return tuple(seen)


def load_config() -> Config:
    base_dir = Path(__file__).resolve().parent
    load_dotenv(base_dir / ".env")
    load_dotenv()

    supabase_url = _required("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip() or os.getenv(
        "SUPABASE_ANON_KEY", ""
    ).strip()
    if not supabase_key:
        raise ValueError(
            "Missing required environment variable: SUPABASE_SERVICE_ROLE_KEY or SUPABASE_ANON_KEY"
        )

    return Config(
        supabase_url=supabase_url,
        supabase_key=supabase_key,
        device_name=os.getenv("DEVICE_NAME", os.getenv("COMPUTERNAME", "PC-Simple-Agent")).strip(),
        watch_paths=_parse_watch_paths(os.getenv("WATCH_PATHS")),
        file_watch_recursive=_as_bool(os.getenv("FILE_WATCH_RECURSIVE"), True),
        file_event_cooldown_seconds=max(
            _as_float(os.getenv("FILE_EVENT_COOLDOWN_SECONDS"), 1.0), 0.0
        ),
        usb_poll_interval_seconds=max(_as_float(os.getenv("USB_POLL_INTERVAL_SECONDS"), 2.0), 0.2),
        process_poll_interval_seconds=max(
            _as_float(os.getenv("PROCESS_POLL_INTERVAL_SECONDS"), 2.0), 0.2
        ),
        process_min_visible_seconds=max(_as_float(os.getenv("PROCESS_MIN_VISIBLE_SECONDS"), 6.0), 0.5),
        process_only_user_apps=_as_bool(os.getenv("PROCESS_ONLY_USER_APPS"), True),
        supabase_timeout_seconds=max(_as_float(os.getenv("SUPABASE_TIMEOUT_SECONDS"), 10.0), 1.0),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


class SupabaseRestClient:
    def __init__(self, supabase_url: str, supabase_key: str, timeout_seconds: float = 10.0) -> None:
        self._base_url = f"{supabase_url.rstrip('/')}/rest/v1"
        self._timeout_seconds = timeout_seconds
        self._session = requests.Session()
        self._session.headers.update(
            {
                "apikey": supabase_key,
                "Authorization": f"Bearer {supabase_key}",
                "Content-Type": "application/json",
            }
        )

    def _request(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        response = self._session.request(
            method=method,
            url=f"{self._base_url}/{table}",
            params=params,
            json=json_body,
            headers=extra_headers or {},
            timeout=self._timeout_seconds,
        )

        if response.status_code >= 400:
            details = response.text.strip() or f"HTTP {response.status_code}"
            raise RuntimeError(f"Supabase request failed for '{table}': {details}")

        if not response.text.strip():
            return None
        return response.json()

    def get_or_create_device_id(self, device_name: str) -> str:
        rows = self._request(
            "GET",
            "devices",
            params={
                "select": "id,name,created_at",
                "name": f"eq.{device_name}",
                "order": "created_at.desc",
                "limit": "1",
            },
        )
        if rows:
            device_id = str(rows[0].get("id", "")).strip()
            if device_id:
                return device_id

        created = self._request(
            "POST",
            "devices",
            json_body={"name": device_name},
            extra_headers={"Prefer": "return=representation"},
        )
        if not created:
            raise RuntimeError("Supabase returned an empty response while creating a device.")

        device_id = str(created[0].get("id", "")).strip()
        if not device_id:
            raise RuntimeError("Supabase did not return a valid device id.")
        return device_id

    def insert_event(
        self,
        *,
        device_id: str,
        event_type: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        payload = {
            "device_id": device_id,
            "event_type": event_type,
            "message": message,
            "metadata": metadata or {},
        }
        self._request("POST", "events", json_body=payload, extra_headers={"Prefer": "return=minimal"})


def event_sender_loop(
    *,
    stop_event: threading.Event,
    event_queue: queue.Queue[EventItem],
    client: SupabaseRestClient,
    device_id: str,
) -> None:
    while not stop_event.is_set() or not event_queue.empty():
        try:
            event_type, message, metadata = event_queue.get(timeout=0.5)
        except queue.Empty:
            continue

        try:
            client.insert_event(
                device_id=device_id,
                event_type=event_type,
                message=message,
                metadata=metadata,
            )
            logger.info("Event sent: %s | %s", event_type, message)
        except Exception:
            logger.exception("Failed to send event: %s", event_type)
        finally:
            event_queue.task_done()


class SimpleFileHandler(FileSystemEventHandler):
    def __init__(self, callback: EventCallback, cooldown_seconds: float) -> None:
        self._callback = callback
        self._cooldown_seconds = cooldown_seconds
        self._last_seen: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def _rate_limited(self, event_type: str, dedupe_key: str) -> bool:
        if self._cooldown_seconds <= 0:
            return False

        key = (event_type, dedupe_key.lower())
        now = time.monotonic()
        with self._lock:
            previous = self._last_seen.get(key, 0.0)
            if now - previous < self._cooldown_seconds:
                return True
            self._last_seen[key] = now
            return False

    def _emit(
        self,
        *,
        event_type: str,
        message: str,
        metadata: dict[str, Any],
        dedupe_key: str,
    ) -> None:
        if self._rate_limited(event_type, dedupe_key):
            return
        self._callback(event_type, message, metadata)

    def on_created(self, event: FileSystemEvent) -> None:
        path = str(Path(event.src_path))
        if event.is_directory:
            self._emit(
                event_type="DIRECTORY_CREATED",
                message="Directory created or copied",
                metadata={
                    "path": path,
                    "is_directory": True,
                    "inferred_operation": "created_or_copied",
                },
                dedupe_key=path,
            )
            return

        self._emit(
            event_type="FILE_CREATED",
            message="File created or copied",
            metadata={
                "path": path,
                "is_directory": False,
                "inferred_operation": "created_or_copied",
            },
            dedupe_key=path,
        )

    def on_deleted(self, event: FileSystemEvent) -> None:
        path = str(Path(event.src_path))
        if event.is_directory:
            self._emit(
                event_type="DIRECTORY_DELETED",
                message="Directory deleted",
                metadata={"path": path, "is_directory": True},
                dedupe_key=path,
            )
            return

        self._emit(
            event_type="FILE_DELETED",
            message="File deleted",
            metadata={"path": path, "is_directory": False},
            dedupe_key=path,
        )

    def on_modified(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return

        path = str(Path(event.src_path))
        self._emit(
            event_type="FILE_MODIFIED",
            message="File modified",
            metadata={"path": path, "is_directory": False},
            dedupe_key=path,
        )

    def on_moved(self, event: FileSystemMovedEvent) -> None:
        src_path = str(Path(event.src_path))
        dest_path = str(Path(event.dest_path))
        if event.is_directory:
            self._emit(
                event_type="DIRECTORY_MOVED",
                message="Directory moved",
                metadata={
                    "src_path": src_path,
                    "dest_path": dest_path,
                    "is_directory": True,
                },
                dedupe_key=f"{src_path}->{dest_path}",
            )
            return

        self._emit(
            event_type="FILE_MOVED",
            message="File moved",
            metadata={
                "src_path": src_path,
                "dest_path": dest_path,
                "is_directory": False,
            },
            dedupe_key=f"{src_path}->{dest_path}",
        )


def windows_removable_drives() -> set[str]:
    if platform.system().lower() != "windows":
        return set()

    kernel32 = ctypes.windll.kernel32
    bitmask = int(kernel32.GetLogicalDrives())
    drives: set[str] = set()

    for index in range(26):
        if not bitmask & (1 << index):
            continue
        letter = chr(ord("A") + index)
        drive = f"{letter}:\\"
        if int(kernel32.GetDriveTypeW(ctypes.c_wchar_p(drive))) == _DRIVE_REMOVABLE:
            drives.add(drive)

    return drives


def windows_usb_pnp_devices() -> dict[str, dict[str, str]]:
    if platform.system().lower() != "windows":
        return {}

    command = [
        "powershell.exe",
        "-NoProfile",
        "-Command",
        (
            "Get-CimInstance Win32_PnPEntity "
            "| Where-Object { $_.PNPDeviceID -like 'USB\\\\*' } "
            "| Select-Object PNPDeviceID,Name,Status "
            "| ConvertTo-Json -Compress"
        ),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=5)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "PowerShell USB query failed")

    payload = result.stdout.strip()
    if not payload:
        return {}

    parsed = json.loads(payload)
    records = parsed if isinstance(parsed, list) else [parsed]
    mapped: dict[str, dict[str, str]] = {}

    for item in records:
        if not isinstance(item, dict):
            continue
        instance_id = str(item.get("PNPDeviceID", "")).strip()
        if not instance_id:
            continue
        mapped[instance_id] = {
            "instance_id": instance_id,
            "name": str(item.get("Name", "")).strip(),
            "status": str(item.get("Status", "")).strip(),
        }

    return mapped


def usb_loop(*, stop_event: threading.Event, interval_seconds: float, callback: EventCallback) -> None:
    known = windows_removable_drives()
    known_devices: dict[str, dict[str, str]] = {}
    pnp_scan_enabled = True

    if platform.system().lower() == "windows":
        try:
            known_devices = windows_usb_pnp_devices()
        except Exception as exc:
            logger.warning("USB device scan disabled: %s", exc)
            pnp_scan_enabled = False

    if known:
        logger.info("Initial removable drives: %s", sorted(known))
    if known_devices:
        logger.info("Initial USB devices: %d", len(known_devices))

    while not stop_event.wait(interval_seconds):
        current = windows_removable_drives()
        current_devices: dict[str, dict[str, str]] = {}
        if pnp_scan_enabled and platform.system().lower() == "windows":
            try:
                current_devices = windows_usb_pnp_devices()
            except Exception as exc:
                logger.warning("USB device scan disabled: %s", exc)
                pnp_scan_enabled = False

        inserted = current - known
        removed = known - current

        for drive in sorted(inserted):
            callback(
                "USB_INSERTED",
                "USB drive inserted",
                {"drive": drive, "platform": platform.system()},
            )
        for drive in sorted(removed):
            callback(
                "USB_REMOVED",
                "USB drive removed",
                {"drive": drive, "platform": platform.system()},
            )

        known = current

        inserted_devices = current_devices.keys() - known_devices.keys()
        removed_devices = known_devices.keys() - current_devices.keys()

        for instance_id in sorted(inserted_devices):
            device = current_devices[instance_id]
            callback(
                "USB_DEVICE_CONNECTED",
                f"USB device connected: {device.get('name') or instance_id}",
                {
                    "instance_id": instance_id,
                    "name": device.get("name", ""),
                    "status": device.get("status", ""),
                    "platform": platform.system(),
                },
            )

        for instance_id in sorted(removed_devices):
            device = known_devices[instance_id]
            callback(
                "USB_DEVICE_DISCONNECTED",
                f"USB device disconnected: {device.get('name') or instance_id}",
                {
                    "instance_id": instance_id,
                    "name": device.get("name", ""),
                    "status": device.get("status", ""),
                    "platform": platform.system(),
                },
            )

        known_devices = current_devices


def is_user_app(name: str, exe_path: str) -> bool:
    normalized_name = name.lower()
    normalized_exe = exe_path.replace("/", "\\").lower()

    if normalized_name in SYSTEM_PROCESS_NAMES:
        return False
    if normalized_exe.startswith("c:\\windows\\"):
        return False
    if "\\windows\\system32\\" in normalized_exe:
        return False
    if "\\windowsapps\\microsoft." in normalized_exe:
        return False
    return True


def scan_processes(*, only_user_apps: bool) -> dict[int, dict[str, str]]:
    items: dict[int, dict[str, str]] = {}
    for proc in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
        try:
            info = proc.info
            pid = int(info.get("pid") or 0)
            name = str(info.get("name") or "").strip()
            exe = str(info.get("exe") or "").strip()
            cmdline = " ".join(str(item) for item in (info.get("cmdline") or []) if item)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, ValueError):
            continue

        if pid <= 0 or not name:
            continue
        if only_user_apps and not is_user_app(name, exe):
            continue

        items[pid] = {"name": name, "exe": exe, "cmdline": cmdline}
    return items


def process_loop(
    *,
    stop_event: threading.Event,
    interval_seconds: float,
    min_visible_seconds: float,
    only_user_apps: bool,
    callback: EventCallback,
) -> None:
    known = scan_processes(only_user_apps=only_user_apps)
    baseline = set(known.keys())
    first_seen = {pid: time.monotonic() for pid in known.keys()}
    opened_emitted: set[int] = set()
    logger.info(
        "Process watcher initialized with %d processes. min_visible_seconds=%s",
        len(known),
        min_visible_seconds,
    )

    while not stop_event.wait(interval_seconds):
        current = scan_processes(only_user_apps=only_user_apps)
        now = time.monotonic()

        for pid in current.keys():
            if pid not in first_seen:
                first_seen[pid] = now

        for pid in sorted(current.keys()):
            if pid in opened_emitted or pid in baseline:
                continue

            visible_for = now - first_seen.get(pid, now)
            if visible_for < min_visible_seconds:
                continue

            process = current[pid]
            app_name = Path(process["exe"]).name if process["exe"] else process["name"]
            callback(
                "APP_OPENED",
                f"Application opened: {app_name}",
                {
                    "pid": pid,
                    "name": process["name"],
                    "exe": process["exe"],
                    "cmdline": process["cmdline"],
                    "platform": platform.system(),
                },
            )
            opened_emitted.add(pid)

        for pid in sorted(set(known.keys()) - set(current.keys())):
            visible_for = max(0.0, now - first_seen.get(pid, now))
            if pid in opened_emitted and visible_for >= min_visible_seconds:
                process = known[pid]
                app_name = Path(process["exe"]).name if process["exe"] else process["name"]
                callback(
                    "APP_CLOSED",
                    f"Application closed: {app_name}",
                    {
                        "pid": pid,
                        "name": process["name"],
                        "exe": process["exe"],
                        "cmdline": process["cmdline"],
                        "platform": platform.system(),
                        "visible_seconds": round(visible_for, 1),
                    },
                )

            first_seen.pop(pid, None)
            opened_emitted.discard(pid)
            baseline.discard(pid)

        known = current


def main() -> int:
    config = load_config()
    configure_logging(config.log_level)
    logger.info("Loaded settings.")

    client = SupabaseRestClient(
        supabase_url=config.supabase_url,
        supabase_key=config.supabase_key,
        timeout_seconds=config.supabase_timeout_seconds,
    )
    device_id = client.get_or_create_device_id(config.device_name)
    logger.info("Using device '%s' with id '%s'", config.device_name, device_id)

    stop_event = threading.Event()
    shutdown_event = threading.Event()
    event_queue: queue.Queue[EventItem] = queue.Queue()

    def enqueue(event_type: str, message: str, metadata: dict[str, Any]) -> None:
        event_queue.put((event_type, message, metadata))

    def request_shutdown(signum: int, _frame: Any) -> None:
        logger.info("Signal received (%s), stopping...", signum)
        shutdown_event.set()

    signal.signal(signal.SIGINT, request_shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, request_shutdown)

    sender_thread = threading.Thread(
        target=event_sender_loop,
        kwargs={
            "stop_event": stop_event,
            "event_queue": event_queue,
            "client": client,
            "device_id": device_id,
        },
        name="event-sender",
        daemon=True,
    )
    sender_thread.start()

    observer: Observer | None = None
    watched_paths: list[str] = []
    handler = SimpleFileHandler(enqueue, cooldown_seconds=config.file_event_cooldown_seconds)
    for path in config.watch_paths:
        if not path.exists():
            logger.warning("Watch path does not exist, skipping: %s", path)
            continue
        if not path.is_dir():
            logger.warning("Watch path is not a directory, skipping: %s", path)
            continue
        if observer is None:
            observer = Observer()
        observer.schedule(handler, str(path), recursive=config.file_watch_recursive)
        watched_paths.append(str(path))
        logger.info("Watching path: %s (recursive=%s)", path, config.file_watch_recursive)

    if observer is not None:
        observer.start()
    else:
        logger.warning("No valid folders to watch. File watcher disabled.")

    usb_thread = threading.Thread(
        target=usb_loop,
        kwargs={
            "stop_event": stop_event,
            "interval_seconds": config.usb_poll_interval_seconds,
            "callback": enqueue,
        },
        name="usb-watcher",
        daemon=True,
    )
    usb_thread.start()

    process_thread = threading.Thread(
        target=process_loop,
        kwargs={
            "stop_event": stop_event,
            "interval_seconds": config.process_poll_interval_seconds,
            "min_visible_seconds": config.process_min_visible_seconds,
            "only_user_apps": config.process_only_user_apps,
            "callback": enqueue,
        },
        name="process-watcher",
        daemon=True,
    )
    process_thread.start()

    enqueue(
        "AGENT_STARTED",
        "PC simple monitoring agent started",
        {"watch_paths": watched_paths, "recursive": config.file_watch_recursive},
    )

    try:
        while not shutdown_event.is_set():
            time.sleep(0.5)
    except KeyboardInterrupt:
        shutdown_event.set()
    finally:
        if observer is not None:
            observer.stop()
            observer.join(timeout=10)

        stop_event.set()
        usb_thread.join(timeout=10)
        process_thread.join(timeout=10)

        enqueue("AGENT_STOPPED", "PC simple monitoring agent stopped", {})
        event_queue.join()
        sender_thread.join(timeout=10)

    logger.info("Agent stopped cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
