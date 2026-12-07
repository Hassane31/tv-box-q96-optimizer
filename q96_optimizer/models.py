"""Data models used across Q96 Max Optimizer."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class AdbDeviceEntry:
    """Represents a device entry from `adb devices -l`."""

    serial: str
    state: str
    product: str = ""
    model: str = ""
    device: str = ""
    transport_id: str = ""

    @property
    def is_online(self) -> bool:
        return self.state == "device"


@dataclass(slots=True)
class DeviceInfo:
    """Hardware and OS metadata read from the connected Android TV Box."""

    serial: str
    connected: bool
    state: str
    model: str = "Unknown"
    manufacturer: str = "Unknown"
    device_codename: str = "Unknown"
    board_platform: str = "Unknown"
    sdk_int: int | None = None
    reported_release: str = "Unknown"
    build_display: str = "Unknown"
    physical_resolution: str = "Unknown"
    override_resolution: str = ""
    physical_density: str = ""
    override_density: str = ""
    android_display_version: str = "Unknown"
    default_launcher: str = ""

    @property
    def resolution_summary(self) -> str:
        if self.override_resolution and self.override_resolution != self.physical_resolution:
            return f"{self.override_resolution} (native {self.physical_resolution})"
        return self.physical_resolution


@dataclass(slots=True)
class MemoryStats:
    """Actual memory measurements parsed from `/proc/meminfo`."""

    total_kb: int
    available_kb: int
    used_kb: int
    free_kb: int
    buffers_kb: int
    cached_kb: int
    swap_total_kb: int = 0
    swap_free_kb: int = 0
    used_fallback_calc: bool = False
    captured_at: datetime = field(default_factory=datetime.now)

    @property
    def usage_percent(self) -> float:
        if self.total_kb <= 0:
            return 0.0
        return round((self.used_kb / self.total_kb) * 100.0, 1)

    @property
    def swap_used_kb(self) -> int:
        return max(0, self.swap_total_kb - self.swap_free_kb)


@dataclass(slots=True)
class AppInfo:
    """Installed third-party application metadata."""

    package_name: str
    apk_path: str = ""
    is_running: bool = False
    is_default_launcher: bool = False
    is_input_method: bool = False


@dataclass(slots=True)
class AnimationSettings:
    """Global Android animation scale settings."""

    window_scale: float | None = None
    transition_scale: float | None = None
    animator_scale: float | None = None

    @property
    def all_disabled(self) -> bool:
        return (
            self.window_scale == 0.0
            and self.transition_scale == 0.0
            and self.animator_scale == 0.0
        )


@dataclass(slots=True)
class CleanupResult:
    """Result of the safe cleanup operation."""

    before_available_kb: int
    after_available_kb: int
    storage_before_avail: str
    storage_after_avail: str
    trimmed_caches: bool
    killed_background: bool
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class CommandLogEntry:
    """Audit record for an executed ADB command."""

    timestamp: str
    command: list[str]
    returncode: int
    duration_ms: int
    stdout_preview: str
    stderr_preview: str
    success: bool
