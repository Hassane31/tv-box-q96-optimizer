"""Subprocess-based ADB client with strict safety guarantees and command audit logging."""

from __future__ import annotations

import logging
import shutil
import subprocess
import threading
import time
from collections import deque
from datetime import datetime

from .config import ADB_COMMAND_TIMEOUT_SEC, MAX_COMMAND_LOG_ENTRIES
from .models import AdbDeviceEntry, CommandLogEntry
from .validators import validate_adb_serial, validate_wifi_target

logger = logging.getLogger(__name__)


class AdbError(RuntimeError):
    """Base error for ADB execution failures."""


class AdbNotFoundError(AdbError):
    """Raised when the `adb` binary is not installed or not on PATH."""


class AdbDisconnectedError(AdbError):
    """Raised when no online target device is reachable."""


class AdbClient:
    """Thread-safe wrapper around the `adb` CLI using argument lists only (`shell=False`)."""

    def __init__(self, adb_path: str | None = None) -> None:
        self._adb_path = adb_path or shutil.which("adb")
        self._log_lock = threading.Lock()
        self._command_log: deque[CommandLogEntry] = deque(maxlen=MAX_COMMAND_LOG_ENTRIES)
        self._listeners: list[callable] = []

    @property
    def adb_available(self) -> bool:
        if not self._adb_path:
            self._adb_path = shutil.which("adb")
        return bool(self._adb_path)

    def ensure_adb(self) -> str:
        if not self.adb_available or not self._adb_path:
            raise AdbNotFoundError(
                "ADB binary not found on PATH. Install `android-sdk-platform-tools` or `adb`."
            )
        return self._adb_path

    def add_log_listener(self, callback: callable) -> None:
        with self._log_lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def get_command_log(self) -> list[CommandLogEntry]:
        with self._log_lock:
            return list(self._command_log)

    def _record_log(self, entry: CommandLogEntry) -> None:
        with self._log_lock:
            self._command_log.append(entry)
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(entry)
            except Exception:
                logger.debug("Command log listener error", exc_info=True)

    def run(
        self,
        args: list[str],
        *,
        serial: str | None = None,
        timeout: int = ADB_COMMAND_TIMEOUT_SEC,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        """Execute `adb [ -s <serial> ] <args...>` safely without shell=True."""
        adb_bin = self.ensure_adb()
        cmd: list[str] = [adb_bin]
        if serial is not None:
            cmd.extend(["-s", validate_adb_serial(serial)])
        cmd.extend(args)

        start = time.monotonic()
        timestamp = datetime.now().strftime("%H:%M:%S")

        try:
            completed = subprocess.run(
                cmd,
                shell=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            duration_ms = int((time.monotonic() - start) * 1000)
            entry = CommandLogEntry(
                timestamp=timestamp,
                command=cmd,
                returncode=-1,
                duration_ms=duration_ms,
                stdout_preview="",
                stderr_preview=f"Timed out after {timeout}s",
                success=False,
            )
            self._record_log(entry)
            logger.warning("ADB timeout (%ss): %s", timeout, " ".join(cmd))
            raise AdbError(f"ADB command timed out after {timeout}s: {' '.join(args)}") from exc
        except OSError as exc:
            duration_ms = int((time.monotonic() - start) * 1000)
            entry = CommandLogEntry(
                timestamp=timestamp,
                command=cmd,
                returncode=-1,
                duration_ms=duration_ms,
                stdout_preview="",
                stderr_preview=str(exc),
                success=False,
            )
            self._record_log(entry)
            logger.error("ADB OS error running %s: %s", " ".join(cmd), exc)
            raise AdbError(f"Failed to launch ADB: {exc}") from exc

        duration_ms = int((time.monotonic() - start) * 1000)
        stdout_clean = completed.stdout.strip()
        stderr_clean = completed.stderr.strip()
        combined_lower = f"{stdout_clean}\n{stderr_clean}".lower()

        is_disconnected_msg = any(
            marker in combined_lower
            for marker in (
                "device offline",
                "device not found",
                "no devices/emulators found",
                "cannot connect to daemon",
                "closed",
            )
        )

        entry = CommandLogEntry(
            timestamp=timestamp,
            command=cmd,
            returncode=completed.returncode,
            duration_ms=duration_ms,
            stdout_preview=stdout_clean[:240].replace("\n", " | "),
            stderr_preview=stderr_clean[:240].replace("\n", " | "),
            success=(completed.returncode == 0 and not is_disconnected_msg),
        )
        self._record_log(entry)
        logger.info(
            "ADB [%s ms] rc=%s cmd=%s",
            duration_ms,
            completed.returncode,
            " ".join(cmd),
        )

        if check and (completed.returncode != 0 or is_disconnected_msg):
            detail = stderr_clean or stdout_clean or f"Exit code {completed.returncode}"
            if is_disconnected_msg or completed.returncode != 0 and "not found" in detail.lower():
                raise AdbDisconnectedError(detail)
            raise AdbError(detail)

        return completed

    def run_shell(
        self,
        serial: str,
        shell_args: list[str],
        *,
        timeout: int = ADB_COMMAND_TIMEOUT_SEC,
        check: bool = True,
    ) -> str:
        """Run an `adb -s <serial> shell <arg1> <arg2> ...` command and return stdout."""
        res = self.run(["shell", *shell_args], serial=serial, timeout=timeout, check=check)
        return res.stdout

    def list_devices(self) -> list[AdbDeviceEntry]:
        """Parse `adb devices -l` into structured AdbDeviceEntry objects."""
        res = self.run(["devices", "-l"], check=True)
        devices: list[AdbDeviceEntry] = []
        for raw_line in res.stdout.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("List of devices") or line.startswith("*"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            serial, state = parts[0], parts[1]
            meta: dict[str, str] = {}
            for token in parts[2:]:
                if ":" in token:
                    k, v = token.split(":", 1)
                    meta[k] = v
            devices.append(
                AdbDeviceEntry(
                    serial=serial,
                    state=state,
                    product=meta.get("product", ""),
                    model=meta.get("model", ""),
                    device=meta.get("device", ""),
                    transport_id=meta.get("transport_id", ""),
                )
            )
        return devices

    def connect_wifi(self, target: str, timeout: int = 8) -> tuple[bool, str]:
        """Connect to a wireless ADB target (`IP` or `IP:PORT`)."""
        normalized = validate_wifi_target(target)
        res = self.run(["connect", normalized], timeout=timeout, check=False)
        output = (res.stdout or res.stderr).strip()
        lower = output.lower()
        ok = res.returncode == 0 and (
            "connected to" in lower or "already connected to" in lower
        )
        return ok, output or f"Exit code {res.returncode}"

    def disconnect_wifi(self, target: str) -> tuple[bool, str]:
        """Disconnect a wireless ADB target."""
        normalized = validate_wifi_target(target)
        res = self.run(["disconnect", normalized], check=False)
        output = (res.stdout or res.stderr).strip()
        return res.returncode == 0, output
