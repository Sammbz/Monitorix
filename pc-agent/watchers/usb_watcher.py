from __future__ import annotations

import ctypes
import json
import logging
import platform
import subprocess
import threading
from typing import Any, Callable

UsbEventCallback = Callable[[str, str, dict[str, Any]], None]
logger = logging.getLogger(__name__)

_DRIVE_REMOVABLE = 2


def _windows_removable_drives() -> set[str]:
    kernel32 = ctypes.windll.kernel32
    bitmask = int(kernel32.GetLogicalDrives())
    drives: set[str] = set()

    for index in range(26):
        if not bitmask & (1 << index):
            continue

        letter = chr(ord("A") + index)
        drive = f"{letter}:\\"
        drive_type = int(kernel32.GetDriveTypeW(ctypes.c_wchar_p(drive)))
        if drive_type == _DRIVE_REMOVABLE:
            drives.add(drive)

    return drives


def _windows_usb_pnp_devices() -> dict[str, dict[str, str]]:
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
    result = subprocess.run(command, capture_output=True, text=True, timeout=4)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "PowerShell query failed")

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


class USBWatcher:
    def __init__(self, *, poll_interval_seconds: float, callback: UsbEventCallback) -> None:
        self._poll_interval_seconds = poll_interval_seconds
        self._callback = callback
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, name="usb-watcher", daemon=True)
        self._known: set[str] = set()
        self._known_devices: dict[str, dict[str, str]] = {}
        self._pnp_scan_enabled = True

    def _scan(self) -> set[str]:
        if platform.system().lower() == "windows":
            return _windows_removable_drives()
        return set()

    def _scan_usb_devices(self) -> dict[str, dict[str, str]]:
        if platform.system().lower() != "windows" or not self._pnp_scan_enabled:
            return {}

        try:
            return _windows_usb_pnp_devices()
        except Exception as exc:
            self._pnp_scan_enabled = False
            logger.warning("USB device scan disabled: %s", exc)
            return {}

    def _run(self) -> None:
        self._known = self._scan()
        self._known_devices = self._scan_usb_devices()
        if self._known:
            logger.info("Initial removable drives: %s", sorted(self._known))
        if self._known_devices:
            logger.info("Initial USB devices: %d", len(self._known_devices))

        while not self._stop_event.wait(self._poll_interval_seconds):
            current = self._scan()
            current_devices = self._scan_usb_devices()
            inserted = current - self._known
            removed = self._known - current

            for drive in sorted(inserted):
                self._callback(
                    "USB_INSERTED",
                    "USB drive inserted",
                    {"drive": drive, "platform": platform.system()},
                )

            for drive in sorted(removed):
                self._callback(
                    "USB_REMOVED",
                    "USB drive removed",
                    {"drive": drive, "platform": platform.system()},
                )

            self._known = current

            inserted_devices = current_devices.keys() - self._known_devices.keys()
            removed_devices = self._known_devices.keys() - current_devices.keys()

            for instance_id in sorted(inserted_devices):
                device = current_devices[instance_id]
                self._callback(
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
                device = self._known_devices[instance_id]
                self._callback(
                    "USB_DEVICE_DISCONNECTED",
                    f"USB device disconnected: {device.get('name') or instance_id}",
                    {
                        "instance_id": instance_id,
                        "name": device.get("name", ""),
                        "status": device.get("status", ""),
                        "platform": platform.system(),
                    },
                )

            self._known_devices = current_devices

    def start(self) -> None:
        if platform.system().lower() != "windows":
            logger.warning("USB watcher is currently implemented for Windows only.")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._thread.join(timeout=10)
