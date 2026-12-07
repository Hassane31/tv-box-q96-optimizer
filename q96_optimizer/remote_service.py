"""Virtual Android TV Remote service using Android 7 compatible `adb shell input`."""

from __future__ import annotations

import logging
import shlex
from dataclasses import dataclass

from .adb_client import AdbClient
from .validators import validate_coordinates, validate_remote_text

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RemoteKeySpec:
    """Android KeyEvent definition."""

    action: str
    keycode: str
    label: str


REMOTE_KEYS: dict[str, RemoteKeySpec] = {
    "power": RemoteKeySpec("power", "26", "Power"),
    "up": RemoteKeySpec("up", "19", "D-Pad Up"),
    "down": RemoteKeySpec("down", "20", "D-Pad Down"),
    "left": RemoteKeySpec("left", "21", "D-Pad Left"),
    "right": RemoteKeySpec("right", "22", "D-Pad Right"),
    "ok": RemoteKeySpec("ok", "23", "Center OK"),
    "back": RemoteKeySpec("back", "4", "Back"),
    "home": RemoteKeySpec("home", "3", "Home"),
    "menu": RemoteKeySpec("menu", "82", "Menu"),
    "vol_up": RemoteKeySpec("vol_up", "24", "Volume Up"),
    "vol_down": RemoteKeySpec("vol_down", "25", "Volume Down"),
    "mute": RemoteKeySpec("mute", "164", "Mute"),
    "play_pause": RemoteKeySpec("play_pause", "85", "Play / Pause"),
    "prev": RemoteKeySpec("prev", "88", "Previous"),
    "next": RemoteKeySpec("next", "87", "Next"),
    "enter": RemoteKeySpec("enter", "66", "Enter"),
    "backspace": RemoteKeySpec("backspace", "67", "Backspace"),
}

_VALID_POINTER_SOURCES = frozenset({"touchscreen", "mouse"})


class RemoteService:
    """Executes safe Android 7 remote navigation, media, text, and touchpad commands over ADB."""

    def __init__(self, adb: AdbClient) -> None:
        self.adb = adb

    def send_key(self, serial: str, action: str, *, longpress: bool = False) -> RemoteKeySpec:
        """Send an allowlisted Android KeyEvent (`input keyevent`)."""
        spec = REMOTE_KEYS.get(action)
        if spec is None:
            raise ValueError(f"Unsupported remote key action: {action!r}")
        cmd = ["input", "keyevent"]
        if longpress:
            cmd.append("--longpress")
        cmd.append(spec.keycode)
        self.adb.run_shell(serial, cmd, timeout=8)
        return spec

    def send_text(self, serial: str, text: str) -> str:
        """Safely type printable ASCII text into Android via `input text`.

        Spaces are converted to `%s` (Android `input text` token) and the payload is wrapped
        with `shlex.quote` so Android's `/system/bin/sh` never evaluates shell metacharacters.
        """
        validated = validate_remote_text(text)
        encoded = validated.replace(" ", "%s")
        # Note: Android 7 Input.java converts `%s` -> space; other printable chars are literal
        # inside POSIX single quotes via shlex.quote.
        quoted_arg = shlex.quote(encoded)
        self.adb.run_shell(serial, ["input", "text", quoted_arg], timeout=10)
        return validated

    def send_tap(
        self, serial: str, x: int, y: int, *, source: str = "touchscreen"
    ) -> tuple[int, int]:
        """Send a single tap/click at `(x, y)` on the TV Box screen."""
        if source not in _VALID_POINTER_SOURCES:
            raise ValueError(f"Invalid input source: {source!r}")
        xi, yi = validate_coordinates(x, y)
        self.adb.run_shell(serial, ["input", source, "tap", str(xi), str(yi)], timeout=8)
        return xi, yi

    def send_swipe(
        self,
        serial: str,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        *,
        duration_ms: int = 250,
        source: str = "touchscreen",
    ) -> tuple[int, int, int, int]:
        """Send a swipe gesture from `(x1, y1)` to `(x2, y2)`."""
        if source not in _VALID_POINTER_SOURCES:
            raise ValueError(f"Invalid input source: {source!r}")
        sx1, sy1 = validate_coordinates(x1, y1)
        sx2, sy2 = validate_coordinates(x2, y2)
        dur = max(50, min(int(duration_ms), 2000))
        self.adb.run_shell(
            serial,
            ["input", source, "swipe", str(sx1), str(sy1), str(sx2), str(sy2), str(dur)],
            timeout=8,
        )
        return sx1, sy1, sx2, sy2
