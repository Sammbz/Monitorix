from __future__ import annotations

import logging
import queue
import signal
import threading
import time
from dataclasses import asdict
from typing import Any

from config import load_settings
from services.supabase_client import SupabaseClient
from watchers.file_watcher import FileWatcher
from watchers.process_watcher import ProcessWatcher
from watchers.usb_watcher import USBWatcher

logger = logging.getLogger("pc-agent")
QueuedEvent = tuple[str, str, dict[str, Any]]


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def _event_worker(
    *,
    stop_event: threading.Event,
    event_queue: queue.Queue[QueuedEvent],
    client: SupabaseClient,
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


def main() -> int:
    settings = load_settings()
    _configure_logging(settings.log_level)
    logger.info("Loaded settings.")
    logger.debug("Settings snapshot: %s", asdict(settings))

    client = SupabaseClient(
        supabase_url=settings.supabase_url,
        supabase_key=settings.supabase_key,
        timeout_seconds=settings.supabase_timeout_seconds,
    )
    device_id = client.get_or_create_device_id(settings.device_name, settings.supabase_user_id)
    logger.info("Using device '%s' with id '%s'", settings.device_name, device_id)

    stop_event = threading.Event()
    shutdown_event = threading.Event()
    events_queue: queue.Queue[QueuedEvent] = queue.Queue()

    def enqueue_event(event_type: str, message: str, metadata: dict[str, Any]) -> None:
        events_queue.put((event_type, message, metadata))

    worker_thread = threading.Thread(
        target=_event_worker,
        kwargs={
            "stop_event": stop_event,
            "event_queue": events_queue,
            "client": client,
            "device_id": device_id,
        },
        name="event-sender",
        daemon=True,
    )

    file_watcher = FileWatcher(
        paths=settings.watch_paths,
        recursive=settings.file_watch_recursive,
        cooldown_seconds=settings.file_event_cooldown_seconds,
        callback=enqueue_event,
    )
    usb_watcher = USBWatcher(
        poll_interval_seconds=settings.usb_poll_interval_seconds,
        callback=enqueue_event,
    )
    process_watcher = ProcessWatcher(
        poll_interval_seconds=settings.process_poll_interval_seconds,
        min_visible_seconds=settings.process_min_visible_seconds,
        only_taskbar_apps=settings.process_only_taskbar_apps,
        only_user_installed_apps=settings.process_only_user_installed,
        callback=enqueue_event,
    )

    def request_shutdown(signum: int, _frame: Any) -> None:
        logger.info("Signal received (%s), stopping...", signum)
        shutdown_event.set()

    signal.signal(signal.SIGINT, request_shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, request_shutdown)

    worker_thread.start()
    file_watcher.start()
    usb_watcher.start()
    process_watcher.start()

    enqueue_event(
        "AGENT_STARTED",
        "PC monitoring agent started",
        {
            "watch_paths": [str(path) for path in settings.watch_paths],
            "recursive": settings.file_watch_recursive,
        },
    )

    try:
        while not shutdown_event.is_set():
            time.sleep(0.5)
    except KeyboardInterrupt:
        shutdown_event.set()
    finally:
        file_watcher.stop()
        usb_watcher.stop()
        process_watcher.stop()

        enqueue_event("AGENT_STOPPED", "PC monitoring agent stopped", {})
        events_queue.join()

        stop_event.set()
        worker_thread.join(timeout=10)

    logger.info("Agent stopped cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
