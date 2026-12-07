"""End-to-end GUI and safe-feature integration tests against the connected Q96 Max."""

from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from q96_optimizer.ui.main_window import MainWindow
from q96_optimizer.ui.theme import STYLESHEET


class GuiAndSafeOpsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not os.environ.get("QT_QPA_PLATFORM") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLESHEET)

    def test_mainwindow_live_telemetry_and_safe_features(self) -> None:
        win = MainWindow()
        win.show()

        # Wait up to 15 seconds for initial async refresh_all + apps + animations to complete
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            self.app.processEvents()
            if (
                win._active_serial is not None
                and win._apps_loaded
                and win._anim_loaded
                and win.dashboard_page.card_total_ram.value_label.text() != "--"
            ):
                break
            time.sleep(0.05)

        self.assertIsNotNone(win._active_serial, "Expected active Q96 Max ADB connection")
        self.assertIn("Connected", win.dashboard_page.card_status.value_label.text())
        self.assertIn("7.1.2", win.dashboard_page.card_android.value_label.text())
        self.assertNotEqual(win.dashboard_page.card_total_ram.value_label.text(), "--")
        self.assertNotEqual(win.dashboard_page.card_used_ram.value_label.text(), "--")
        self.assertNotEqual(win.dashboard_page.card_avail_ram.value_label.text(), "--")
        self.assertGreater(win.apps_page.table.rowCount(), 0)

        # Verify page switching across all 5 navigation views
        for idx in range(5):
            win._switch_page(idx)
            self.app.processEvents()
            self.assertEqual(win.stack.currentIndex(), idx)

        # Verify 3-second RAM auto-refresh timer updates timestamp
        first_ram_badge = win.ram_page.status_badge.text()
        ram_deadline = time.monotonic() + 6.0
        while time.monotonic() < ram_deadline:
            self.app.processEvents()
            if win.ram_page.status_badge.text() != first_ram_badge:
                break
            time.sleep(0.05)
        self.assertNotEqual(
            win.ram_page.status_badge.text(),
            first_ram_badge,
            "Expected RAM Monitor 3s auto-refresh to update telemetry",
        )

        # Verify safe cleanup operation on real Q96 Max
        cleanup_res = win.service.run_safe_cleanup(win._active_serial)
        self.assertTrue(cleanup_res.trimmed_caches)
        self.assertTrue(cleanup_res.killed_background)
        win.optimize_page.show_cleanup_result(cleanup_res)
        self.assertIn("Cleanup completed", win.optimize_page.cleanup_result_label.text())

        # Verify animation disable (0.0) and restore (1.0) on real Q96 Max
        disabled_anim = win.service.set_animation_scales(win._active_serial, 0.0)
        self.assertTrue(disabled_anim.all_disabled)
        restored_anim = win.service.set_animation_scales(win._active_serial, 1.0)
        self.assertEqual(restored_anim.window_scale, 1.0)
        self.assertEqual(restored_anim.transition_scale, 1.0)
        self.assertEqual(restored_anim.animator_scale, 1.0)
        win.optimize_page.update_animations(restored_anim)

        # Verify Command Audit Log recorded executed ADB commands
        log_text = win.device_page.log_view.toPlainText()
        self.assertIn("devices -l", log_text)
        self.assertIn("cat /proc/meminfo", log_text)
        self.assertIn("pm trim-caches", log_text)
        self.assertIn("am kill-all", log_text)

        win.ram_timer.stop()
        win.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
