from __future__ import annotations

import ctypes
import logging
import platform
import threading
import time
from pathlib import Path
from typing import Any, Callable

import psutil

ProcessEventCallback = Callable[[str, str, dict[str, Any]], None]
logger = logging.getLogger(__name__)

_GW_OWNER = 4
_GWL_EXSTYLE = -20
_WS_EX_TOOLWINDOW = 0x00000080
_WS_EX_APPWINDOW = 0x00040000
_DWMWA_CLOAKED = 14
_GA_ROOTOWNER = 3


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]

SYSTEM_APP_NAMES = {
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


def _is_cloaked_window(hwnd: int) -> bool:
    try:
        cloaked = ctypes.c_int(0)
        result = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            ctypes.c_void_p(hwnd),
            _DWMWA_CLOAKED,
            ctypes.byref(cloaked),
            ctypes.sizeof(cloaked),
        )
        if result != 0:
            return False
        return bool(cloaked.value)
    except Exception:
        return False


def _is_alt_tab_window(hwnd: int) -> bool:
    user32 = ctypes.windll.user32
    root = int(user32.GetAncestor(hwnd, _GA_ROOTOWNER))
    if root == 0:
        root = hwnd

    walk = root
    while True:
        candidate = int(user32.GetLastActivePopup(walk))
        if candidate == 0 or candidate == walk:
            break
        if user32.IsWindowVisible(candidate):
            break
        walk = candidate

    return walk == hwnd


def _window_is_large_enough(hwnd: int) -> bool:
    rect = _RECT()
    if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return False

    width = max(0, rect.right - rect.left)
    height = max(0, rect.bottom - rect.top)
    return width >= 220 and height >= 120


def _windows_visible_window_titles_by_pid(*, only_taskbar_apps: bool) -> dict[int, str]:
    user32 = ctypes.windll.user32
    visible_windows: dict[int, str] = {}

    enum_proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True

        if _is_cloaked_window(hwnd):
            return True

        ex_style = int(user32.GetWindowLongW(hwnd, _GWL_EXSTYLE))
        if ex_style & _WS_EX_TOOLWINDOW:
            return True

        owner_hwnd = int(user32.GetWindow(hwnd, _GW_OWNER))
        has_appwindow_style = bool(ex_style & _WS_EX_APPWINDOW)

        if only_taskbar_apps and owner_hwnd != 0 and not has_appwindow_style:
            return True

        if only_taskbar_apps and not _is_alt_tab_window(hwnd):
            return True

        length = int(user32.GetWindowTextLengthW(hwnd))
        if length <= 0:
            return True

        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, len(buffer))
        title = buffer.value.strip()
        if not title:
            return True

        if only_taskbar_apps and not _window_is_large_enough(hwnd):
            return True

        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value <= 0:
            return True

        if int(pid.value) not in visible_windows:
            visible_windows[int(pid.value)] = title

        return True

    enum_callback = enum_proc_type(callback)
    user32.EnumWindows(enum_callback, 0)
    return visible_windows


class ProcessWatcher:
    def __init__(
        self,
        *,
        poll_interval_seconds: float,
        min_visible_seconds: float,
        only_taskbar_apps: bool,
        only_user_installed_apps: bool,
        callback: ProcessEventCallback,
    ) -> None:
        self._poll_interval_seconds = poll_interval_seconds
        self._min_visible_seconds = max(0.5, min_visible_seconds)
        self._only_taskbar_apps = only_taskbar_apps
        self._only_user_installed_apps = only_user_installed_apps
        self._callback = callback
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, name="process-watcher", daemon=True)
        self._known: dict[int, dict[str, str]] = {}
        self._first_seen_monotonic: dict[int, float] = {}
        self._opened_emitted: set[int] = set()

    @staticmethod
    def _normalize(value: Any) -> str:
        return str(value).strip() if value is not None else ""

    @staticmethod
    def _is_user_installed_app(name: str, exe_path: str) -> bool:
        normalized_name = name.lower()
        normalized_path = exe_path.replace("/", "\\").lower()

        if normalized_name in SYSTEM_APP_NAMES:
            return False

        if normalized_path.startswith("c:\\windows\\"):
            return False

        if "\\windowsapps\\microsoft." in normalized_path:
            return False

        if "\\windows\\system32\\" in normalized_path:
            return False

        return True

    def _scan_windows_visible_apps(self) -> dict[int, dict[str, str]]:
        visible_windows = _windows_visible_window_titles_by_pid(
            only_taskbar_apps=self._only_taskbar_apps
        )
        items: dict[int, dict[str, str]] = {}

        for pid, window_title in visible_windows.items():
            try:
                proc = psutil.Process(pid)
                info = proc.as_dict(attrs=["pid", "name", "exe", "cmdline"])
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

            try:
                name = self._normalize(info.get("name"))
                exe = self._normalize(info.get("exe"))
                cmdline_list = info.get("cmdline") or []
                cmdline = " ".join(str(item) for item in cmdline_list if item)
            except ValueError:
                continue

            if not name:
                continue

            if self._only_user_installed_apps and not self._is_user_installed_app(name, exe):
                continue

            items[pid] = {
                "name": name,
                "exe": exe,
                "cmdline": cmdline,
                "window_title": window_title,
            }

        return items

    def _scan_non_windows_processes(self) -> dict[int, dict[str, str]]:
        items: dict[int, dict[str, str]] = {}
        for proc in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
            try:
                info = proc.info
                pid = int(info.get("pid"))
                name = self._normalize(info.get("name"))
                exe = self._normalize(info.get("exe"))
                cmdline_list = info.get("cmdline") or []
                cmdline = " ".join(str(item) for item in cmdline_list if item)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, ValueError):
                continue

            if not name:
                continue

            if self._only_user_installed_apps and not self._is_user_installed_app(name, exe):
                continue

            items[pid] = {"name": name, "exe": exe, "cmdline": cmdline, "window_title": ""}

        return items

    def _scan(self) -> dict[int, dict[str, str]]:
        if platform.system().lower() == "windows":
            return self._scan_windows_visible_apps()
        return self._scan_non_windows_processes()

    def _run(self) -> None:
        self._known = self._scan()
        baseline_time = time.monotonic()
        baseline_pids = set(self._known.keys())
        self._first_seen_monotonic = {pid: baseline_time for pid in self._known.keys()}
        logger.info(
            "Process watcher initialized with %d visible applications. min_visible_seconds=%s",
            len(self._known),
            self._min_visible_seconds,
        )

        while not self._stop_event.wait(self._poll_interval_seconds):
            current = self._scan()
            now = time.monotonic()

            for pid in current.keys():
                if pid not in self._first_seen_monotonic:
                    self._first_seen_monotonic[pid] = now

            for pid in sorted(current.keys()):
                if pid in self._opened_emitted:
                    continue

                first_seen = self._first_seen_monotonic.get(pid, now)
                if now - first_seen < self._min_visible_seconds:
                    continue

                if pid in baseline_pids:
                    continue

                process = current[pid]
                exe_name = Path(process["exe"]).name if process["exe"] else process["name"]
                self._callback(
                    "APP_OPENED",
                    f"Application opened: {exe_name}",
                    {
                        "pid": pid,
                        "name": process["name"],
                        "exe": process["exe"],
                        "cmdline": process["cmdline"],
                        "window_title": process.get("window_title", ""),
                        "platform": platform.system(),
                    },
                )

                self._opened_emitted.add(pid)

            for pid in sorted(self._known.keys() - current.keys()):
                first_seen = self._first_seen_monotonic.get(pid, now)
                visible_duration = max(0.0, now - first_seen)

                if pid not in self._opened_emitted or visible_duration < self._min_visible_seconds:
                    self._first_seen_monotonic.pop(pid, None)
                    self._opened_emitted.discard(pid)
                    baseline_pids.discard(pid)
                    continue

                process = self._known[pid]
                exe_name = Path(process["exe"]).name if process["exe"] else process["name"]
                self._callback(
                    "APP_CLOSED",
                    f"Application closed: {exe_name}",
                    {
                        "pid": pid,
                        "name": process["name"],
                        "exe": process["exe"],
                        "cmdline": process["cmdline"],
                        "window_title": process.get("window_title", ""),
                        "platform": platform.system(),
                        "visible_seconds": round(visible_duration, 1),
                    },
                )
                self._first_seen_monotonic.pop(pid, None)
                self._opened_emitted.discard(pid)
                baseline_pids.discard(pid)

            for pid in list(self._first_seen_monotonic.keys()):
                if pid not in current and pid not in self._known:
                    self._first_seen_monotonic.pop(pid, None)
                    self._opened_emitted.discard(pid)
                    baseline_pids.discard(pid)

            self._known = current

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._thread.join(timeout=10)
