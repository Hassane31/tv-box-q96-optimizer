"""Input validation helpers for ADB serials, targets, package names, APKs, and remote input."""

from __future__ import annotations

import re
from pathlib import Path

from .config import CRITICAL_SYSTEM_PACKAGES

# Standard Android package name: at least two dot-separated identifiers.
_PACKAGE_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$")

# ADB serial: USB serial or host:port (IPv4/hostname).
_ADB_SERIAL_RE = re.compile(r"^[a-zA-Z0-9._:-]{1,128}$")

# Wi-Fi ADB target: IPv4 or hostname with optional :port.
_WIFI_TARGET_RE = re.compile(r"^[a-zA-Z0-9.-]{1,120}(:\d{1,5})?$")


def is_valid_package_name(package_name: str) -> bool:
    """Return True if `package_name` matches Android's package naming rules."""
    if not isinstance(package_name, str):
        return False
    return bool(_PACKAGE_NAME_RE.fullmatch(package_name.strip()))


def validate_package_name(package_name: str) -> str:
    """Validate and return a normalized package name, or raise ValueError."""
    cleaned = package_name.strip() if isinstance(package_name, str) else ""
    if not is_valid_package_name(cleaned):
        raise ValueError(f"Invalid Android package name: {package_name!r}")
    return cleaned


def is_critical_system_package(
    package_name: str, system_packages: set[str] | frozenset[str] | None = None
) -> bool:
    """Return True if a package is protected and must not be force-stopped."""
    cleaned = package_name.strip()
    if cleaned in CRITICAL_SYSTEM_PACKAGES:
        return True
    if cleaned.startswith(("com.android.", "com.droidlogic.", "com.amlogic.", "android.")):
        return True
    if system_packages and cleaned in system_packages:
        return True
    return False


def validate_adb_serial(serial: str) -> str:
    """Validate and return an ADB device serial."""
    cleaned = serial.strip() if isinstance(serial, str) else ""
    if not cleaned or not _ADB_SERIAL_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid ADB device serial: {serial!r}")
    return cleaned


def validate_wifi_target(target: str) -> str:
    """Validate and normalize a Wi-Fi ADB target (defaulting port to 5555)."""
    cleaned = target.strip() if isinstance(target, str) else ""
    if not cleaned or not _WIFI_TARGET_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid Wi-Fi ADB target (expected IP or IP:PORT): {target!r}")
    if ":" in cleaned:
        host, port_str = cleaned.rsplit(":", 1)
        port = int(port_str)
        if not (1 <= port <= 65535):
            raise ValueError(f"Port out of range (1-65535): {port}")
        return f"{host}:{port}"
    return f"{cleaned}:5555"


def validate_remote_text(text: str, max_length: int = 256) -> str:
    """Validate text destined for `adb shell input text`.

    Rejects empty strings, control characters (newlines/NUL/tabs), and non-ASCII characters
    that Android 7 `input text` KeyCharacterMap cannot synthesize reliably.
    """
    if not isinstance(text, str) or not text:
        raise ValueError("Text input cannot be empty.")
    if len(text) > max_length:
        raise ValueError(f"Text input is too long (max {max_length} characters).")
    for ch in text:
        code = ord(ch)
        if code < 32 or code > 126:
            raise ValueError(
                "Only printable ASCII characters (no newlines or non-ASCII symbols) are supported by Android 7 `input text`."
            )
    return text


def validate_coordinates(x: int, y: int, max_w: int = 7680, max_h: int = 4320) -> tuple[int, int]:
    """Validate screen tap/swipe integer coordinates."""
    xi, yi = int(x), int(y)
    if not (0 <= xi <= max_w and 0 <= yi <= max_h):
        raise ValueError(f"Coordinates out of valid bounds: ({xi}, {yi})")
    return xi, yi


def validate_apk_path(path: str | Path) -> Path:
    """Ensure the candidate APK path exists, is a regular file, and has a `.apk` suffix."""
    p = Path(path).expanduser()
    if not p.exists() or not p.is_file():
        raise ValueError(f"APK file does not exist: {p}")
    if p.suffix.lower() != ".apk":
        raise ValueError(f"Selected file does not have a .apk extension: {p.name}")
    if p.stat().st_size <= 0:
        raise ValueError(f"APK file is empty: {p.name}")
    return p.resolve()
