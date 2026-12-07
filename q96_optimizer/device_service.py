"""Android 7 compatible device inspection, RAM monitoring, app management, and optimization service."""

from __future__ import annotations

import logging
import re

from .adb_client import AdbClient, AdbDisconnectedError, AdbError
from .config import ANDROID_SDK_MAP, ANIMATION_KEYS
from .models import (
    AdbDeviceEntry,
    AnimationSettings,
    AppInfo,
    CleanupResult,
    DeviceInfo,
    MemoryStats,
)
from .validators import is_critical_system_package, validate_package_name

logger = logging.getLogger(__name__)

_MEMINFO_LINE_RE = re.compile(r"^([A-Za-z0-9_()]+):\s+(\d+)\s+kB$")
_GETPROP_LINE_RE = re.compile(r"^\[([^\]]+)\]:\s*\[(.*)\]$")
_WM_SIZE_RE = re.compile(r"(Physical|Override)\s+size:\s*(\d+x\d+)", re.IGNORECASE)
_WM_DENSITY_RE = re.compile(r"(Physical|Override)\s+density:\s*(\d+)", re.IGNORECASE)


class DeviceService:
    """High-level ADB operations tailored for Q96 Max (Android 7 Nougat)."""

    def __init__(self, adb: AdbClient) -> None:
        self.adb = adb

    def select_primary_device(self) -> AdbDeviceEntry | None:
        """Return the best matching connected device (preferring Q96 / online device)."""
        devices = self.adb.list_devices()
        if not devices:
            return None
        online = [d for d in devices if d.is_online]
        if online:
            for dev in online:
                if "q96" in f"{dev.model} {dev.product}".lower():
                    return dev
            return online[0]
        return devices[0]

    def check_connection(self, serial: str | None) -> tuple[bool, str, AdbDeviceEntry | None]:
        """Verify ADB connection state for `serial` (or discover primary device)."""
        devices = self.adb.list_devices()
        if serial:
            for dev in devices:
                if dev.serial == serial:
                    return dev.is_online, dev.state, dev
            return False, "disconnected", None
        primary = devices[0] if devices else None
        if primary and primary.is_online:
            return True, primary.state, primary
        if primary:
            return False, primary.state, primary
        return False, "no device", None

    def get_device_info(self, serial: str) -> DeviceInfo:
        """Read hardware, Android version, resolution, and launcher info without modifying the device."""
        connected, state, _ = self.check_connection(serial)
        if not connected:
            raise AdbDisconnectedError(f"Device {serial} is not online (state: {state})")

        props_out = self.adb.run_shell(serial, ["getprop"], check=False)
        props: dict[str, str] = {}
        for line in props_out.splitlines():
            m = _GETPROP_LINE_RE.match(line.strip())
            if m:
                props[m.group(1)] = m.group(2).strip()

        def prop(name: str) -> str:
            if name in props:
                return props[name]
            if not props:
                return self.adb.run_shell(serial, ["getprop", name], check=False).strip()
            return ""

        sdk_raw = prop("ro.build.version.sdk")
        sdk_int = int(sdk_raw) if sdk_raw.isdigit() else None
        reported_release = prop("ro.build.version.release") or "Unknown"
        model = prop("ro.product.model") or "Unknown"
        manufacturer = prop("ro.product.manufacturer") or "Unknown"
        codename = prop("ro.product.device") or "Unknown"
        platform = prop("ro.board.platform") or "Unknown"
        display_id = prop("ro.build.display.id") or "Unknown"

        if sdk_int is not None and sdk_int in ANDROID_SDK_MAP:
            mapped = ANDROID_SDK_MAP[sdk_int]
            if reported_release != "Unknown" and not mapped.startswith(reported_release.split(".")[0]):
                android_display = f"Android {mapped} (API {sdk_int}; reported '{reported_release}')"
            else:
                android_display = f"Android {mapped} (API {sdk_int})"
        elif reported_release != "Unknown":
            android_display = f"Android {reported_release}" + (
                f" (API {sdk_int})" if sdk_int is not None else ""
            )
        else:
            android_display = "Unknown"

        wm_size_out = self.adb.run_shell(serial, ["wm", "size"], check=False)
        wm_density_out = self.adb.run_shell(serial, ["wm", "density"], check=False)

        phys_res = "Unknown"
        over_res = ""
        for kind, val in _WM_SIZE_RE.findall(wm_size_out):
            if kind.lower() == "physical":
                phys_res = val
            elif kind.lower() == "override":
                over_res = val

        phys_den = ""
        over_den = ""
        for kind, val in _WM_DENSITY_RE.findall(wm_density_out):
            if kind.lower() == "physical":
                phys_den = f"{val} dpi"
            elif kind.lower() == "override":
                over_den = f"{val} dpi"

        default_launcher = self._get_default_launcher(serial)

        return DeviceInfo(
            serial=serial,
            connected=True,
            state=state,
            model=model,
            manufacturer=manufacturer,
            device_codename=codename,
            board_platform=platform,
            sdk_int=sdk_int,
            reported_release=reported_release,
            build_display=display_id,
            physical_resolution=phys_res,
            override_resolution=over_res,
            physical_density=phys_den,
            override_density=over_den,
            android_display_version=android_display,
            default_launcher=default_launcher,
        )

    def get_memory_stats(self, serial: str) -> MemoryStats:
        """Read actual RAM statistics from `/proc/meminfo` with Android 7 fallback."""
        raw = self.adb.run_shell(serial, ["cat", "/proc/meminfo"])
        values: dict[str, int] = {}
        for line in raw.splitlines():
            match = _MEMINFO_LINE_RE.match(line.strip())
            if match:
                values[match.group(1)] = int(match.group(2))

        total_kb = values.get("MemTotal", 0)
        if total_kb <= 0:
            raise AdbError("Unable to parse MemTotal from /proc/meminfo")

        free_kb = values.get("MemFree", 0)
        buffers_kb = values.get("Buffers", 0)
        cached_kb = values.get("Cached", 0)
        swap_total_kb = values.get("SwapTotal", 0)
        swap_free_kb = values.get("SwapFree", 0)

        used_fallback = "MemAvailable" not in values
        if not used_fallback:
            available_kb = values["MemAvailable"]
        else:
            # Older Android 7 kernels without MemAvailable expose MemFree + Buffers + Cached
            available_kb = free_kb + buffers_kb + cached_kb

        available_kb = max(0, min(available_kb, total_kb))
        used_kb = max(0, total_kb - available_kb)

        return MemoryStats(
            total_kb=total_kb,
            available_kb=available_kb,
            used_kb=used_kb,
            free_kb=free_kb,
            buffers_kb=buffers_kb,
            cached_kb=cached_kb,
            swap_total_kb=swap_total_kb,
            swap_free_kb=swap_free_kb,
            used_fallback_calc=used_fallback,
        )

    def _get_default_launcher(self, serial: str) -> str:
        out = self.adb.run_shell(
            serial,
            [
                "cmd",
                "package",
                "resolve-activity",
                "--brief",
                "-a",
                "android.intent.action.MAIN",
                "-c",
                "android.intent.category.HOME",
            ],
            check=False,
        )
        for line in reversed(out.splitlines()):
            line = line.strip()
            if "/" in line and not line.startswith("priority="):
                return line.split("/", 1)[0].strip()
        return ""

    def _get_default_input_method_pkg(self, serial: str) -> str:
        out = self.adb.run_shell(
            serial, ["settings", "get", "secure", "default_input_method"], check=False
        ).strip()
        if "/" in out:
            return out.split("/", 1)[0].strip()
        return ""

    def _get_running_process_names(self, serial: str) -> set[str]:
        """Return currently running process names using Android 7 compatible `ps`."""
        out = self.adb.run_shell(serial, ["ps"], check=False)
        if not out.strip():
            out = self.adb.run_shell(serial, ["ps", "-A"], check=False)
        running: set[str] = set()
        for line in out.splitlines()[1:]:
            parts = line.split()
            if parts:
                proc_name = parts[-1].split(":", 1)[0].strip()
                if proc_name:
                    running.add(proc_name)
        return running

    def get_system_packages(self, serial: str) -> set[str]:
        """Return installed system package names from `pm list packages -s`."""
        out = self.adb.run_shell(serial, ["pm", "list", "packages", "-s"])
        pkgs: set[str] = set()
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                pkgs.add(line.removeprefix("package:").strip())
        return pkgs

    def list_third_party_apps(self, serial: str) -> list[AppInfo]:
        """List installed third-party packages with running/launcher/IME flags."""
        out = self.adb.run_shell(serial, ["pm", "list", "packages", "-f", "-3"])
        running_procs = self._get_running_process_names(serial)
        default_launcher = self._get_default_launcher(serial)
        default_ime = self._get_default_input_method_pkg(serial)

        apps: list[AppInfo] = []
        for raw_line in out.splitlines():
            line = raw_line.strip()
            if not line.startswith("package:"):
                continue
            payload = line.removeprefix("package:")
            if "=" in payload:
                apk_path, pkg = payload.rsplit("=", 1)
            else:
                apk_path, pkg = "", payload
            pkg = pkg.strip()
            if not pkg:
                continue
            apps.append(
                AppInfo(
                    package_name=pkg,
                    apk_path=apk_path.strip(),
                    is_running=(pkg in running_procs),
                    is_default_launcher=(pkg == default_launcher),
                    is_input_method=(pkg == default_ime),
                )
            )

        apps.sort(key=lambda a: (not a.is_running, a.package_name.lower()))
        return apps

    def force_stop_packages(
        self, serial: str, packages: list[str]
    ) -> tuple[list[str], list[tuple[str, str]]]:
        """Safely force-stop validated third-party packages, blocking critical/system packages.

        Returns `(stopped_packages, skipped_or_failed_list)`.
        """
        system_packages = self.get_system_packages(serial)
        stopped: list[str] = []
        errors: list[tuple[str, str]] = []

        for raw_pkg in packages:
            try:
                pkg = validate_package_name(raw_pkg)
            except ValueError as exc:
                errors.append((raw_pkg, str(exc)))
                continue

            if is_critical_system_package(pkg, system_packages):
                msg = "Blocked: critical or system package cannot be force-stopped."
                logger.warning("Refused force-stop on protected package %s", pkg)
                errors.append((pkg, msg))
                continue

            try:
                self.adb.run_shell(serial, ["am", "force-stop", pkg])
                stopped.append(pkg)
            except AdbError as exc:
                errors.append((pkg, str(exc)))

        return stopped, errors

    def get_animation_settings(self, serial: str) -> AnimationSettings:
        """Read global Android animation scales in a single fast `settings list global` call."""
        raw_list = self.adb.run_shell(serial, ["settings", "list", "global"], check=False)
        kv: dict[str, str] = {}
        for line in raw_list.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()

        def parse_scale(key: str) -> float | None:
            raw = kv.get(key)
            if raw is None and not kv:
                raw = self.adb.run_shell(serial, ["settings", "get", "global", key], check=False).strip()
            if not raw or raw.lower() == "null":
                return 1.0  # Android default when unset
            try:
                return float(raw)
            except ValueError:
                return None

        return AnimationSettings(
            window_scale=parse_scale(ANIMATION_KEYS[0]),
            transition_scale=parse_scale(ANIMATION_KEYS[1]),
            animator_scale=parse_scale(ANIMATION_KEYS[2]),
        )

    def set_animation_scales(self, serial: str, scale: float) -> AnimationSettings:
        """Set all three Android global animation scales to `scale` (e.g., 0.0 or 1.0)."""
        formatted = f"{scale:.1f}"
        for key in ANIMATION_KEYS:
            self.adb.run_shell(serial, ["settings", "put", "global", key, formatted])
        return self.get_animation_settings(serial)

    def _get_data_avail_storage(self, serial: str) -> str:
        out = self.adb.run_shell(serial, ["df", "-h", "/data"], check=False)
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        if len(lines) >= 2:
            parts = lines[-1].split()
            if len(parts) >= 4:
                return f"{parts[3]} free / {parts[1]} ({parts[4]} used)"
        return "Unknown"

    def run_safe_cleanup(self, serial: str) -> CleanupResult:
        """Perform safe Android 7 cleanup: trim app caches and ask ActivityManager to kill idle background processes."""
        mem_before = self.get_memory_stats(serial)
        storage_before = self._get_data_avail_storage(serial)
        notes: list[str] = []

        trimmed = False
        try:
            # 536870912 bytes = 512 MiB target free space; safely trims non-essential app caches only.
            trim_out = self.adb.run_shell(
                serial, ["pm", "trim-caches", "536870912", "internal"], check=False
            ).strip()
            trimmed = True
            if trim_out:
                notes.append(f"Cache trim output: {trim_out}")
            else:
                notes.append("Requested internal app cache trim via PackageManager (`pm trim-caches`).")
        except AdbError as exc:
            notes.append(f"Cache trim skipped: {exc}")

        killed_bg = False
        try:
            self.adb.run_shell(serial, ["am", "kill-all"])
            killed_bg = True
            notes.append(
                "Requested ActivityManager to release idle/cached background processes (`am kill-all`)."
            )
        except AdbError as exc:
            notes.append(f"Background process release failed: {exc}")

        mem_after = self.get_memory_stats(serial)
        storage_after = self._get_data_avail_storage(serial)

        return CleanupResult(
            before_available_kb=mem_before.available_kb,
            after_available_kb=mem_after.available_kb,
            storage_before_avail=storage_before,
            storage_after_avail=storage_after,
            trimmed_caches=trimmed,
            killed_background=killed_bg,
            notes=notes,
        )

    def reboot_device(self, serial: str) -> None:
        """Reboot the connected Android TV Box cleanly."""
        self.adb.run(["reboot"], serial=serial, timeout=10)
