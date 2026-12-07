"""Automated unit and live-device tests for Q96 Max Optimizer."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from q96_optimizer.adb_client import AdbClient
from q96_optimizer.device_service import DeviceService
from q96_optimizer.validators import (
    is_critical_system_package,
    is_valid_package_name,
    validate_package_name,
    validate_wifi_target,
)


class ValidatorTests(unittest.TestCase):
    def test_package_name_validation(self) -> None:
        self.assertTrue(is_valid_package_name("com.tvlauncher"))
        self.assertTrue(is_valid_package_name("ver3.ycntivi.off"))
        self.assertFalse(is_valid_package_name("com.bad;rm -rf /"))
        self.assertFalse(is_valid_package_name("singleword"))
        self.assertFalse(is_valid_package_name("$(whoami).pkg"))
        with self.assertRaises(ValueError):
            validate_package_name("bad pkg name")

    def test_critical_package_protection(self) -> None:
        self.assertTrue(is_critical_system_package("com.android.systemui"))
        self.assertTrue(is_critical_system_package("com.droidlogic.tv.settings"))
        self.assertTrue(is_critical_system_package("android"))
        self.assertTrue(is_critical_system_package("custom.oem.app", {"custom.oem.app"}))
        self.assertFalse(is_critical_system_package("com.iptvsmartflixplayer"))

    def test_wifi_target_validation(self) -> None:
        self.assertEqual(validate_wifi_target("192.168.1.11"), "192.168.1.11:5555")
        self.assertEqual(validate_wifi_target("192.168.1.11:5555"), "192.168.1.11:5555")
        with self.assertRaises(ValueError):
            validate_wifi_target("192.168.1.11;id")
        with self.assertRaises(ValueError):
            validate_wifi_target("192.168.1.11:99999")


class LiveQ96DeviceTests(unittest.TestCase):
    """Tests executed against the actual connected Q96 Max over Wireless ADB."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.adb = AdbClient()
        cls.service = DeviceService(cls.adb)
        cls.device = cls.service.select_primary_device()
        if cls.device is None or not cls.device.is_online:
            raise unittest.SkipTest("Q96 Max device is not connected via ADB.")

    def test_device_info_and_android7_detection(self) -> None:
        info = self.service.get_device_info(self.device.serial)
        self.assertTrue(info.connected)
        self.assertEqual(info.sdk_int, 25)
        self.assertIn("7.1.2 Nougat", info.android_display_version)
        self.assertNotEqual(info.physical_resolution, "Unknown")

    def test_real_memory_stats(self) -> None:
        stats = self.service.get_memory_stats(self.device.serial)
        self.assertGreater(stats.total_kb, 1_000_000)
        self.assertGreater(stats.available_kb, 0)
        self.assertEqual(stats.used_kb + stats.available_kb, stats.total_kb)
        self.assertGreater(stats.usage_percent, 0.0)
        self.assertLess(stats.usage_percent, 100.0)

    def test_third_party_apps_list_and_system_protection(self) -> None:
        apps = self.service.list_third_party_apps(self.device.serial)
        pkgs = {a.package_name for a in apps}
        self.assertGreater(len(apps), 0)
        self.assertNotIn("com.android.systemui", pkgs)
        self.assertNotIn("com.droidlogic.tv.settings", pkgs)

        stopped, errors = self.service.force_stop_packages(
            self.device.serial, ["com.android.systemui", "bad;pkg"]
        )
        self.assertEqual(stopped, [])
        self.assertEqual(len(errors), 2)

    def test_animation_settings_read(self) -> None:
        anim = self.service.get_animation_settings(self.device.serial)
        self.assertIsNotNone(anim.window_scale)
        self.assertIsNotNone(anim.transition_scale)
        self.assertIsNotNone(anim.animator_scale)


if __name__ == "__main__":
    unittest.main(verbosity=2)
