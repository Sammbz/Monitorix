from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable

from watchdog.events import FileSystemEvent, FileSystemEventHandler, FileSystemMovedEvent
from watchdog.observers import Observer

FileEventCallback = Callable[[str, str, dict[str, Any]], None]
logger = logging.getLogger(__name__)


class _Handler(FileSystemEventHandler):
    def __init__(self, callback: FileEventCallback, cooldown_seconds: float) -> None:
        self._callback = callback
        self._cooldown_seconds = cooldown_seconds
        self._lock = threading.Lock()
        self._last_seen: dict[tuple[str, str], float] = {}

    def _is_rate_limited(self, event_type: str, path: str) -> bool:
        if self._cooldown_seconds <= 0:
            return False

        key = (event_type, path.lower())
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
        if self._is_rate_limited(event_type, dedupe_key):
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
        path = str(Path(event.src_path))
        if event.is_directory:
            return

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


class FileWatcher:
    def __init__(
        self,
        *,
        paths: tuple[Path, ...],
        recursive: bool,
        cooldown_seconds: float,
        callback: FileEventCallback,
    ) -> None:
        self._paths = paths
        self._recursive = recursive
        self._observer = Observer()
        self._handler = _Handler(callback, cooldown_seconds)
        self._is_started = False

    def start(self) -> None:
        watched_count = 0
        for path in self._paths:
            if not path.exists():
                logger.warning("File watcher path does not exist, skipping: %s", path)
                continue
            if not path.is_dir():
                logger.warning("File watcher path is not a directory, skipping: %s", path)
                continue

            self._observer.schedule(self._handler, str(path), recursive=self._recursive)
            watched_count += 1
            logger.info("Watching path: %s (recursive=%s)", path, self._recursive)

        if watched_count == 0:
            logger.warning("No valid folders to watch. File watcher started without schedules.")

        self._observer.start()
        self._is_started = True

    def stop(self) -> None:
        if not self._is_started:
            return

        self._observer.stop()
        self._observer.join(timeout=10)
        self._is_started = False
