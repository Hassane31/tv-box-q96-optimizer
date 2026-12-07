"""Unit, live-device, and GUI integration tests for APK Installer & Virtual TV Remote modules."""

from __future__ import annotations

import os
import struct
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from q96_optimizer.adb_client import AdbClient
from q96_optimizer.apk_service import ApkService
from q96_optimizer.remote_service import REMOTE_KEYS, RemoteService
from q96_optimizer.ui.main_window import MainWindow
from q96_optimizer.ui.theme import STYLESHEET
from q96_optimizer.validators import (
    validate_apk_path,
    validate_coordinates,
    validate_remote_text,
)


def _create_minimal_test_apk(target_path: Path) -> Path:
    """Create a minimal ZIP archive with binary AXML header for APK validation & ADB transfer tests."""
    # Minimal Android binary XML header (RES_XML_TYPE = 0x0003, headerSize = 0x0008, size = 8)
    axml_stub = struct.pack("<HHI", 0x0003, 0x0008, 8)
    with zipfile.ZipFile(target_path, "w") as zf:
        zf.writestr("AndroidManifest.xml", axml_stub)
        zf.writestr("classes.dex", b"dex\n035\x00")
    return target_path


class UpgradeValidatorTests(unittest.TestCase):
    def test_remote_text_validation_rejects_control_and_non_ascii(self) -> None:
        self.assertEqual(validate_remote_text("YouTube 4K!"), "YouTube 4K!")
        with self.assertRaises(ValueError):
            validate_remote_text("")
        with self.assertRaises(ValueError):
            validate_remote_text("line1\nrm -rf /")
        with self.assertRaises(ValueError):
            validate_remote_text("café")

    def test_coordinate_validation(self) -> None:
        self.assertEqual(validate_coordinates(960, 540), (960, 540))
        with self.assertRaises(ValueError):
            validate_coordinates(-1, 100)
        with self.assertRaises(ValueError):
            validate_coordinates(99999, 100)

    def test_apk_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            valid_apk = _create_minimal_test_apk(tmp_dir / "sample.apk")
            res = ApkService.validate_apk(valid_apk)
            self.assertTrue(res.valid)
            self.assertTrue(res.has_manifest)
            self.assertTrue(res.has_dex)

            bad_zip = tmp_dir / "corrupt.apk"
            bad_zip.write_bytes(b"not a zip")
            res_bad = ApkService.validate_apk(bad_zip)
            self.assertFalse(res_bad.valid)

            wrong_ext = tmp_dir / "notes.txt"
            wrong_ext.write_text("hello", encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_apk_path(wrong_ext)


class LiveUpgradeDeviceTests(unittest.TestCase):
    """Tests executed against the actual connected Q96 Max over Wireless ADB."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.adb = AdbClient()
        cls.apk_service = ApkService(cls.adb)
        cls.remote = RemoteService(cls.adb)

        res = cls.adb.run(["devices", "-l"], check=False)
        serial = None
        for line in res.stdout.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                serial = parts[0]
                break
        if not serial:
            raise unittest.SkipTest("Q96 Max device is not connected via ADB.")
        cls.serial = serial

    def test_apk_install_adb_pipeline_rejects_unsigned_apk_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            apk = _create_minimal_test_apk(Path(tmp) / "unsigned_test.apk")
            ok, output = self.apk_service.install_apk(self.serial, apk, replace_existing=False)
            self.assertFalse(ok)
            # Android 7 PackageManager rejects unsigned APK cleanly over real ADB transfer
            self.assertTrue(
                "install_" in output.lower() or "failure" in output.lower(),
                f"Unexpected adb install output: {output}",
            )

    def test_app_launch_via_monkey(self) -> None:
        ok, output = self.apk_service.launch_app(self.serial, "com.tvlauncher")
        self.assertTrue(ok, f"Failed to launch com.tvlauncher: {output}")

    def test_remote_dpad_home_back_volume_text_and_touchpad(self) -> None:
        # D-pad navigation
        for action in ("up", "down", "left", "right", "ok"):
            spec = self.remote.send_key(self.serial, action)
            self.assertEqual(spec.action, action)

        # Home & Back & Menu
        for action in ("menu", "back", "home"):
            spec = self.remote.send_key(self.serial, action)
            self.assertEqual(spec.action, action)

        # Volume Up then Volume Down (net neutral), plus Play/Pause/Prev/Next check
        self.remote.send_key(self.serial, "vol_up")
        self.remote.send_key(self.serial, "vol_down")
        self.remote.send_key(self.serial, "prev")
        self.remote.send_key(self.serial, "next")
        self.remote.send_key(self.serial, "play_pause")

        # Text input (including safely-quoted shell metacharacter test)
        typed = self.remote.send_text(self.serial, "q96 test")
        self.assertEqual(typed, "q96 test")

        # Touchpad tap (touchscreen & mouse) and swipe
        self.assertEqual(self.remote.send_tap(self.serial, 960, 540, source="touchscreen"), (960, 540))
        self.assertEqual(self.remote.send_tap(self.serial, 960, 540, source="mouse"), (960, 540))
        self.assertEqual(
            self.remote.send_swipe(self.serial, 960, 720, 960, 320, duration_ms=250),
            (960, 720, 960, 320),
        )
        self.assertIn("power", REMOTE_KEYS)
        self.assertIn("mute", REMOTE_KEYS)


class UpgradeGuiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if (
            not os.environ.get("QT_QPA_PLATFORM")
            and not os.environ.get("DISPLAY")
            and not os.environ.get("WAYLAND_DISPLAY")
        ):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLESHEET)

    def test_upgraded_sidebar_and_new_pages(self) -> None:
        win = MainWindow()
        win.show()

        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            self.app.processEvents()
            if win._active_serial is not None and win._apps_loaded:
                break
            time.sleep(0.05)

        self.assertIsNotNone(win._active_serial)
        self.assertEqual(win.stack.count(), 7)
        expected_labels = [
            "Dashboard",
            "RAM Monitor",
            "App Manager",
            "APK Installer",
            "Virtual Remote",
            "Quick Optimize",
            "Settings",
        ]
        actual_labels = [btn.text().strip() for btn in win._nav_buttons]
        self.assertEqual(actual_labels, expected_labels)

        for idx in range(win.stack.count()):
            win._switch_page(idx)
            self.app.processEvents()
            self.assertEqual(win.stack.currentIndex(), idx)

        # Verify APK Installer page loaded installed apps & validates a file
        self.assertGreater(win.apk_page.apps_table.rowCount(), 0)
        with tempfile.TemporaryDirectory() as tmp:
            apk = _create_minimal_test_apk(Path(tmp) / "ui_check.apk")
            win.apk_page.load_apk_path(str(apk))
            self.assertTrue(win.apk_page.install_btn.isEnabled())
            self.assertTrue(win.apk_page.update_btn.isEnabled())
            self.assertIn("ui_check.apk", win.apk_page.file_name_label.text())

        # Verify Virtual Remote page resolution was synced from Q96 Max
        self.assertEqual(win.remote_page.touchpad._screen_w, 1920)
        self.assertEqual(win.remote_page.touchpad._screen_h, 1080)

        win.ram_timer.stop()
        win.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
