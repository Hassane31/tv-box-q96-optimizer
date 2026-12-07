"""Application configuration, constants, and safety rules for Q96 Max Optimizer."""

from __future__ import annotations

APP_NAME = "Q96 Max Optimizer"
APP_VERSION = "1.0.0"

DEFAULT_RAM_POLL_INTERVAL_MS = 3000
ADB_COMMAND_TIMEOUT_SEC = 10
ADB_CONNECT_TIMEOUT_SEC = 8
MAX_COMMAND_LOG_ENTRIES = 250

# Android SDK API level to human-readable version map (for accurate Android 7 detection
# even when TV Box firmware spoofs ro.build.version.release).
ANDROID_SDK_MAP: dict[int, str] = {
    24: "7.0 Nougat",
    25: "7.1.2 Nougat",
    26: "8.0 Oreo",
    27: "8.1 Oreo",
    28: "9 Pie",
    29: "10",
    30: "11",
    31: "12",
    32: "12L",
    33: "13",
    34: "14",
}

ANIMATION_KEYS: tuple[str, ...] = (
    "window_animation_scale",
    "transition_animation_scale",
    "animator_duration_scale",
)

# Critical Android & Amlogic/Droidlogic system packages that must NEVER be force-stopped.
CRITICAL_SYSTEM_PACKAGES: frozenset[str] = frozenset(
    {
        "android",
        "com.android.systemui",
        "com.android.settings",
        "com.android.tv.settings",
        "com.android.providers.settings",
        "com.android.providers.media",
        "com.android.providers.downloads",
        "com.android.packageinstaller",
        "com.android.shell",
        "com.android.keychain",
        "com.android.inputmethod.latin",
        "com.android.bluetooth",
        "com.android.nfc",
        "com.android.phone",
        "com.android.server.telecom",
        "com.android.vending",
        "com.google.android.gms",
        "com.google.android.gsf",
        "com.google.android.ext.services",
        "android.ext.services",
        "com.droidlogic",
        "com.droidlogic.tv.settings",
        "com.droidlogic.SubTitleService",
        "com.droidlogic.inputmethod.remote",
        "com.droidlogic.otaupgrade",
        "com.droidlogic.dig",
        "com.amlogic.miracast",
    }
)
