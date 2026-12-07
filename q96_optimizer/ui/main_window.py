"""Main application window coordinating navigation, timers, background ADB workers, and state."""

from __future__ import annotations

import logging

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QThreadPool, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..adb_client import AdbClient, AdbDisconnectedError, AdbNotFoundError
from ..apk_service import ApkService
from ..config import APP_NAME, APP_VERSION, DEFAULT_RAM_POLL_INTERVAL_MS
from ..device_service import DeviceService
from ..models import (
    AnimationSettings,
    AppInfo,
    CleanupResult,
    CommandLogEntry,
    DeviceInfo,
    MemoryStats,
)
from ..remote_service import RemoteService
from ..workers import AdbWorker
from .apk_manager_page import ApkManagerPage
from .app_manager_page import AppManagerPage
from .dashboard_page import DashboardPage
from .device_control_page import DeviceControlPage
from .icons import make_icon
from .optimize_page import OptimizePage
from .ram_monitor_page import RamMonitorPage
from .remote_page import RemotePage
from .widgets import StatusPill

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Responsive main window for Q96 Max Optimizer."""

    _command_logged_signal = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setMinimumSize(960, 640)
        self.resize(1180, 760)

        self.adb = AdbClient()
        self.service = DeviceService(self.adb)
        self.apk_service = ApkService(self.adb)
        self.remote_service = RemoteService(self.adb)
        self.thread_pool = QThreadPool.globalInstance()

        self._active_serial: str | None = None
        self._last_wifi_target: str = ""
        self._ram_poll_inflight = False
        self._apps_loaded = False
        self._anim_loaded = False
        self._inflight_workers: set[AdbWorker] = set()
        self._closing = False

        # Bridge background thread ADB log events onto the Qt GUI thread safely.
        self._command_logged_signal.connect(self._on_command_logged)
        self.adb.add_log_listener(lambda entry: self._command_logged_signal.emit(entry))

        self._build_ui()
        self._setup_timers()

        # Perform initial discovery on startup without blocking UI.
        QTimer.singleShot(100, self.refresh_all)

    def _build_ui(self) -> None:
        root_widget = QWidget()
        root_widget.setObjectName("RootWindow")
        self.setCentralWidget(root_widget)

        outer = QHBoxLayout(root_widget)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(232)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 18, 14, 16)
        side_layout.setSpacing(8)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(2)
        brand_title = QLabel("Q96 Max")
        brand_title.setStyleSheet("font-size: 18px; font-weight: 800; color: #F8FAFC;")
        brand_sub = QLabel("Android 7 Optimizer")
        brand_sub.setStyleSheet("font-size: 12px; font-weight: 600; color: #8B5CF6;")
        brand_box.addWidget(brand_title)
        brand_box.addWidget(brand_sub)
        side_layout.addLayout(brand_box)
        side_layout.addSpacing(14)

        self._nav_buttons: list[QPushButton] = []
        nav_specs = [
            ("Dashboard", "dashboard"),
            ("RAM Monitor", "ram"),
            ("App Manager", "apps"),
            ("APK Installer", "apk"),
            ("Virtual Remote", "remote"),
            ("Quick Optimize", "optimize"),
            ("Settings", "settings"),
        ]
        for idx, (label, icon_name) in enumerate(nav_specs):
            btn = QPushButton(f"  {label}")
            btn.setProperty("nav", True)
            btn.setProperty("active", idx == 0)
            btn.setIcon(make_icon(icon_name, "#93C5FD" if idx == 0 else "#94A3B8", 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self._switch_page(i))
            side_layout.addWidget(btn)
            self._nav_buttons.append(btn)

        side_layout.addStretch()

        safety_badge = QFrame()
        safety_badge.setProperty("cardAlt", True)
        sb_layout = QVBoxLayout(safety_badge)
        sb_layout.setContentsMargins(12, 10, 12, 10)
        sb_layout.setSpacing(3)
        sb_title = QLabel("Safe Mode Active")
        sb_title.setStyleSheet("color: #6EE7B7; font-size: 12px; font-weight: 700;")
        sb_desc = QLabel("No uninstalls, no system-app kills, no shell=True.")
        sb_desc.setWordWrap(True)
        sb_desc.setStyleSheet("color: #94A3B8; font-size: 11px;")
        sb_layout.addWidget(sb_title)
        sb_layout.addWidget(sb_desc)
        side_layout.addWidget(safety_badge)

        outer.addWidget(sidebar)

        # Main right column (TopBar + Stacked Pages + Footer Status)
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(58)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(22, 8, 22, 8)
        top_layout.setSpacing(12)

        self.page_heading = QLabel("Overview")
        self.page_heading.setStyleSheet("font-size: 15px; font-weight: 700; color: #E2E8F0;")

        self.status_pill = StatusPill()

        self.top_refresh_btn = QPushButton("Refresh")
        self.top_refresh_btn.setProperty("variant", "secondary")
        self.top_refresh_btn.setIcon(make_icon("refresh", "#93C5FD", 15))
        self.top_refresh_btn.clicked.connect(self.refresh_all)

        top_layout.addWidget(self.page_heading)
        top_layout.addStretch()
        top_layout.addWidget(self.status_pill)
        top_layout.addWidget(self.top_refresh_btn)
        right_col.addWidget(top_bar)

        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.ram_page = RamMonitorPage()
        self.apps_page = AppManagerPage()
        self.apk_page = ApkManagerPage()
        self.remote_page = RemotePage()
        self.optimize_page = OptimizePage()
        self.device_page = DeviceControlPage()

        for page in (
            self.dashboard_page,
            self.ram_page,
            self.apps_page,
            self.apk_page,
            self.remote_page,
            self.optimize_page,
            self.device_page,
        ):
            self.stack.addWidget(page)

        right_col.addWidget(self.stack, stretch=1)

        # Thin bottom status bar
        self.footer_label = QLabel("Ready.")
        self.footer_label.setStyleSheet(
            "background-color: #0F1524; border-top: 1px solid #1E293B; "
            "color: #94A3B8; padding: 6px 20px; font-size: 12px;"
        )
        right_col.addWidget(self.footer_label)

        outer.addLayout(right_col, stretch=1)

        # Connect page signals
        self.dashboard_page.refresh_requested.connect(self.refresh_all)
        self.ram_page.refresh_requested.connect(self.poll_ram_once)
        self.ram_page.auto_refresh_toggled.connect(self._on_auto_refresh_toggled)
        self.apps_page.refresh_requested.connect(self.load_apps)
        self.apps_page.force_stop_requested.connect(self.force_stop_apps)
        self.apps_page.launch_requested.connect(self.launch_app)
        self.apk_page.install_requested.connect(self.install_apk)
        self.apk_page.refresh_apps_requested.connect(self.load_apps)
        self.apk_page.launch_app_requested.connect(self.launch_app)
        self.remote_page.key_requested.connect(self.send_remote_key)
        self.remote_page.text_requested.connect(self.send_remote_text)
        self.remote_page.tap_requested.connect(self.send_remote_tap)
        self.remote_page.swipe_requested.connect(self.send_remote_swipe)
        self.optimize_page.refresh_requested.connect(self.load_animations)
        self.optimize_page.disable_animations_requested.connect(lambda: self.apply_animation_scale(0.0))
        self.optimize_page.restore_animations_requested.connect(lambda: self.apply_animation_scale(1.0))
        self.optimize_page.safe_cleanup_requested.connect(self.run_safe_cleanup)
        self.device_page.check_connection_requested.connect(self.check_adb_connection)
        self.device_page.reconnect_requested.connect(self.reconnect_wifi)
        self.device_page.reboot_requested.connect(self.reboot_device)

    def _setup_timers(self) -> None:
        self.ram_timer = QTimer(self)
        self.ram_timer.setInterval(DEFAULT_RAM_POLL_INTERVAL_MS)
        self.ram_timer.timeout.connect(self._on_ram_timer)
        self.ram_timer.start()

    def _switch_page(self, index: int) -> None:
        headings = [
            "Overview",
            "Live RAM Telemetry",
            "App Manager",
            "APK Installer & Launcher",
            "Virtual Android TV Remote",
            "Quick Optimize",
            "Settings & Device Control",
        ]
        icon_names = ["dashboard", "ram", "apps", "apk", "remote", "optimize", "settings"]
        self.page_heading.setText(headings[index])

        for idx, btn in enumerate(self._nav_buttons):
            active = idx == index
            btn.setProperty("active", active)
            btn.setIcon(make_icon(icon_names[idx], "#FFFFFF" if active else "#94A3B8", 18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        target = self.stack.widget(index)
        self.stack.setCurrentIndex(index)
        self._animate_page_fade(target)

        if index in (2, 3) and not self._apps_loaded and self._active_serial:
            self.load_apps()
        elif index == 5 and not self._anim_loaded and self._active_serial:
            self.load_animations()

    def _animate_page_fade(self, widget: QWidget) -> None:
        effect = widget.graphicsEffect()
        if not isinstance(effect, QGraphicsOpacityEffect):
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", widget)
        anim.setDuration(160)
        anim.setStartValue(0.72)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _run_async(self, fn, on_result, on_error=None, on_finished=None) -> None:
        if self._closing:
            return
        worker = AdbWorker(fn, parent=self)
        self._inflight_workers.add(worker)

        def _cleanup() -> None:
            self._inflight_workers.discard(worker)
            worker.signals.deleteLater()
            if on_finished is not None and not self._closing:
                on_finished()

        worker.signals.result.connect(
            lambda val: None if self._closing else on_result(val),
            Qt.ConnectionType.QueuedConnection,
        )
        err_handler = on_error if on_error is not None else self._handle_worker_error
        worker.signals.error.connect(
            lambda exc, tb: None if self._closing else err_handler(exc, tb),
            Qt.ConnectionType.QueuedConnection,
        )
        worker.signals.finished.connect(_cleanup, Qt.ConnectionType.QueuedConnection)
        self.thread_pool.start(worker)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._closing = True
        self.ram_timer.stop()
        self.thread_pool.waitForDone(3000)
        super().closeEvent(event)

    def _set_footer(self, text: str) -> None:
        self.footer_label.setText(text)

    def _on_command_logged(self, entry: CommandLogEntry) -> None:
        self.device_page.append_log_entry(entry)

    def _handle_worker_error(self, exc: Exception, _tb: str) -> None:
        logger.warning("ADB operation failed: %s", exc)
        if isinstance(exc, AdbNotFoundError):
            self.status_pill.set_status(False, "ADB Missing")
            self.device_page.set_connection_state(False, str(exc))
            self._set_footer(str(exc))
            QMessageBox.critical(self, "ADB Not Found", str(exc))
        elif isinstance(exc, AdbDisconnectedError):
            self._mark_disconnected(str(exc))
        else:
            self._set_footer(f"Error: {exc}")

    def _mark_disconnected(self, reason: str) -> None:
        self._active_serial = None
        self.status_pill.set_status(False, "Disconnected")
        self.dashboard_page.update_device_info(None, reason)
        self.dashboard_page.update_memory(None)
        self.ram_page.update_memory(None)
        self.device_page.set_connection_state(False, f"Disconnected ({reason})")
        self._set_footer(f"Disconnected: {reason}")

    def refresh_all(self) -> None:
        self.dashboard_page.set_busy(True)
        self.top_refresh_btn.setEnabled(False)
        self._set_footer("Discovering ADB devices and reading Q96 Max telemetry...")

        def task():
            dev = self.service.select_primary_device()
            if dev is None:
                return None, None, None
            if not dev.is_online:
                return dev, None, None
            info = self.service.get_device_info(dev.serial)
            mem = self.service.get_memory_stats(dev.serial)
            return dev, info, mem

        def on_done(payload) -> None:
            dev, info, mem = payload
            if dev is None:
                self._mark_disconnected("No ADB devices attached")
                return
            if ":" in dev.serial:
                self._last_wifi_target = dev.serial
                self.device_page.set_target_text(dev.serial)
            if not dev.is_online or info is None:
                self._mark_disconnected(f"{dev.serial} is {dev.state}")
                self.status_pill.set_status(False, f"{dev.serial} ({dev.state})", warning=True)
                return

            self._active_serial = dev.serial
            self.status_pill.set_status(True, f"Connected • {info.model} ({dev.serial})")
            self.dashboard_page.update_device_info(info)
            self.dashboard_page.update_memory(mem)
            self.ram_page.update_memory(mem)
            self.device_page.set_connection_state(
                True, f"Connected to {info.model} at {dev.serial} ({info.android_display_version})"
            )
            res_str = info.override_resolution or info.physical_resolution
            if "x" in res_str:
                try:
                    w_str, h_str = res_str.lower().split("x", 1)
                    self.remote_page.set_screen_resolution(int(w_str), int(h_str))
                except ValueError:
                    pass
            self._set_footer(f"Connected to {info.model} ({dev.serial}).")

            # Also refresh secondary pages in the background once connected
            self.load_apps()
            self.load_animations()

        def on_finish() -> None:
            self.dashboard_page.set_busy(False)
            self.top_refresh_btn.setEnabled(True)

        self._run_async(task, on_done, on_finished=on_finish)

    def _on_ram_timer(self) -> None:
        if self._active_serial and not self._ram_poll_inflight:
            self.poll_ram_once()

    def _on_auto_refresh_toggled(self, enabled: bool) -> None:
        if enabled:
            self.ram_timer.start()
            self._set_footer("RAM Monitor auto-refresh enabled (3s).")
        else:
            self.ram_timer.stop()
            self._set_footer("RAM Monitor auto-refresh paused.")

    def poll_ram_once(self) -> None:
        serial = self._active_serial
        if not serial or self._ram_poll_inflight:
            return
        self._ram_poll_inflight = True

        def on_done(stats: MemoryStats) -> None:
            self.dashboard_page.update_memory(stats)
            self.ram_page.update_memory(stats)

        def on_err(exc: Exception, tb: str) -> None:
            self._handle_worker_error(exc, tb)

        def on_finish() -> None:
            self._ram_poll_inflight = False

        self._run_async(
            lambda: self.service.get_memory_stats(serial),
            on_done,
            on_error=on_err,
            on_finished=on_finish,
        )

    def load_apps(self) -> None:
        serial = self._active_serial
        if not serial:
            return
        self.apps_page.set_busy(True)
        self.apk_page.set_busy(True)
        self._set_footer("Loading installed third-party packages...")

        def on_done(apps: list[AppInfo]) -> None:
            self._apps_loaded = True
            self.apps_page.set_apps(apps)
            self.apk_page.set_apps(apps)
            self._set_footer(f"Loaded {len(apps)} third-party applications.")

        def on_finish() -> None:
            self.apps_page.set_busy(False)
            self.apk_page.set_busy(False)

        self._run_async(
            lambda: self.service.list_third_party_apps(serial),
            on_done,
            on_finished=on_finish,
        )

    def force_stop_apps(self, packages: list[str]) -> None:
        serial = self._active_serial
        if not serial:
            QMessageBox.warning(self, "Not Connected", "No active Q96 Max device connected.")
            return
        self.apps_page.set_busy(True)
        self._set_footer(f"Force-stopping {len(packages)} package(s)...")

        def on_done(result: tuple[list[str], list[tuple[str, str]]]) -> None:
            stopped, errors = result
            msg_parts: list[str] = []
            if stopped:
                msg_parts.append(f"Force-stopped ({len(stopped)}):\n" + "\n".join(f"• {p}" for p in stopped))
            if errors:
                msg_parts.append(
                    "Skipped / Failed:\n" + "\n".join(f"• {p}: {err}" for p, err in errors)
                )
            QMessageBox.information(self, "Force Stop Complete", "\n\n".join(msg_parts) or "Done.")
            self._set_footer(f"Force-stopped {len(stopped)} app(s); {len(errors)} skipped/failed.")
            self.load_apps()
            self.poll_ram_once()

        self._run_async(
            lambda: self.service.force_stop_packages(serial, packages),
            on_done,
            on_finished=lambda: self.apps_page.set_busy(False),
        )

    def load_animations(self) -> None:
        serial = self._active_serial
        if not serial:
            return
        self.optimize_page.set_busy(True)

        def on_done(anim: AnimationSettings) -> None:
            self._anim_loaded = True
            self.optimize_page.update_animations(anim)

        self._run_async(
            lambda: self.service.get_animation_settings(serial),
            on_done,
            on_finished=lambda: self.optimize_page.set_busy(False),
        )

    def apply_animation_scale(self, scale: float) -> None:
        serial = self._active_serial
        if not serial:
            QMessageBox.warning(self, "Not Connected", "Connect to Q96 Max first.")
            return
        self.optimize_page.set_busy(True)
        self._set_footer(f"Applying animation scale {scale:.1f}x...")

        def on_done(anim: AnimationSettings) -> None:
            self.optimize_page.update_animations(anim)
            state_str = "disabled (0.0x)" if scale == 0.0 else f"restored to {scale:.1f}x"
            self._set_footer(f"Android animations {state_str}.")
            QMessageBox.information(
                self,
                "Animations Updated",
                f"All three animation scales have been {state_str}.",
            )

        self._run_async(
            lambda: self.service.set_animation_scales(serial, scale),
            on_done,
            on_finished=lambda: self.optimize_page.set_busy(False),
        )

    def run_safe_cleanup(self) -> None:
        serial = self._active_serial
        if not serial:
            QMessageBox.warning(self, "Not Connected", "Connect to Q96 Max first.")
            return
        self.optimize_page.set_busy(True)
        self._set_footer("Running safe cache trim & background process release...")

        def on_done(res: CleanupResult) -> None:
            self.optimize_page.show_cleanup_result(res)
            self._set_footer("Safe cleanup completed.")
            self.poll_ram_once()
            self.load_apps()

        self._run_async(
            lambda: self.service.run_safe_cleanup(serial),
            on_done,
            on_finished=lambda: self.optimize_page.set_busy(False),
        )

    def check_adb_connection(self) -> None:
        self.device_page.set_busy(True)
        self._set_footer("Checking ADB connection...")

        def on_done(payload) -> None:
            connected, state, dev = payload
            if connected and dev:
                self._active_serial = dev.serial
                if ":" in dev.serial:
                    self._last_wifi_target = dev.serial
                    self.device_page.set_target_text(dev.serial)
                self.status_pill.set_status(True, f"Connected • {dev.serial}")
                self.device_page.set_connection_state(True, f"Online ({dev.serial}, state={state})")
                self._set_footer(f"ADB connection healthy: {dev.serial}")
                self.refresh_all()
            else:
                detail = f"{dev.serial} ({state})" if dev else state
                self._mark_disconnected(detail)

        self._run_async(
            lambda: self.service.check_connection(self._active_serial),
            on_done,
            on_finished=lambda: self.device_page.set_busy(False),
        )

    def reconnect_wifi(self, target: str) -> None:
        self.device_page.set_busy(True)
        self._last_wifi_target = target
        self._set_footer(f"Connecting to {target} over Wireless ADB...")

        def task():
            ok, msg = self.adb.connect_wifi(target)
            if ok:
                connected, state, dev = self.service.check_connection(target)
                return ok, msg, connected, state, dev
            return ok, msg, False, "disconnected", None

        def on_done(payload) -> None:
            ok, msg, connected, state, dev = payload
            if ok and connected and dev:
                self._active_serial = dev.serial
                self._set_footer(f"Reconnected to {dev.serial}.")
                self.refresh_all()
                QMessageBox.information(self, "ADB Connected", msg)
            else:
                self._mark_disconnected(msg)
                QMessageBox.warning(self, "ADB Reconnect Failed", f"{msg} (state: {state})")

        self._run_async(task, on_done, on_finished=lambda: self.device_page.set_busy(False))

    def reboot_device(self) -> None:
        serial = self._active_serial
        if not serial:
            return
        self.device_page.set_busy(True)
        self._set_footer(f"Sending reboot command to {serial}...")

        def on_done(_res) -> None:
            self._mark_disconnected("Rebooting TV Box...")
            QMessageBox.information(
                self,
                "Reboot Initiated",
                "Reboot command sent to Q96 Max. Wait 30-60 seconds, then click 'Reconnect Wi-Fi ADB'.",
            )

        self._run_async(
            lambda: self.service.reboot_device(serial),
            on_done,
            on_finished=lambda: self.device_page.set_busy(False),
        )

    # --- APK Installer & App Launcher ---

    def install_apk(self, apk_path: str, replace_existing: bool) -> None:
        serial = self._active_serial
        if not serial:
            QMessageBox.warning(self, "Not Connected", "Connect to Q96 Max before installing an APK.")
            return
        self.apk_page.set_busy(True)
        mode_str = "adb install -r" if replace_existing else "adb install"
        self.apk_page.set_install_progress(True, f"Starting `{mode_str}` for {apk_path}...")
        self._set_footer(f"Installing APK via {mode_str}...")

        def on_done(payload: tuple[bool, str]) -> None:
            ok, output = payload
            self.apk_page.set_install_progress(False, output)
            if ok:
                self._set_footer("APK installation succeeded.")
                QMessageBox.information(self, "APK Installed", f"Installation succeeded.\n\n{output}")
                self.load_apps()
            else:
                self._set_footer("APK installation failed.")
                QMessageBox.warning(self, "APK Installation Failed", output)

        def on_err(exc: Exception, tb: str) -> None:
            self.apk_page.set_install_progress(False, f"Error: {exc}")
            self._handle_worker_error(exc, tb)

        self._run_async(
            lambda: self.apk_service.install_apk(serial, apk_path, replace_existing=replace_existing),
            on_done,
            on_error=on_err,
            on_finished=lambda: self.apk_page.set_busy(False),
        )

    def launch_app(self, package_name: str) -> None:
        serial = self._active_serial
        if not serial:
            QMessageBox.warning(self, "Not Connected", "Connect to Q96 Max first.")
            return
        self._set_footer(f"Launching {package_name} on Q96 Max...")

        def on_done(payload: tuple[bool, str]) -> None:
            ok, output = payload
            if ok:
                self._set_footer(f"Launched {package_name}.")
                self.apk_page.install_output.appendPlainText(output)
                self.load_apps()
            else:
                self._set_footer(f"Launch failed for {package_name}.")
                QMessageBox.warning(self, "Launch Failed", output)

        self._run_async(
            lambda: self.apk_service.launch_app(serial, package_name),
            on_done,
        )

    # --- Virtual Android TV Remote ---

    def send_remote_key(self, action: str) -> None:
        serial = self._active_serial
        if not serial:
            self.remote_page.set_feedback("Disconnected: connect Q96 Max first.", error=True)
            return
        self.remote_page.set_feedback(f"Sending key: {action}...")

        def on_done(spec) -> None:
            msg = f"Sent {spec.label} (KEYCODE {spec.keycode})"
            self.remote_page.set_feedback(msg)
            self._set_footer(msg)

        def on_err(exc: Exception, tb: str) -> None:
            self.remote_page.set_feedback(f"Key failed: {exc}", error=True)
            self._handle_worker_error(exc, tb)

        self._run_async(
            lambda: self.remote_service.send_key(serial, action),
            on_done,
            on_error=on_err,
        )

    def send_remote_text(self, text: str) -> None:
        serial = self._active_serial
        if not serial:
            self.remote_page.set_feedback("Disconnected: connect Q96 Max first.", error=True)
            return
        self.remote_page.set_feedback("Sending text to Android...")

        def on_done(sent_text: str) -> None:
            self.remote_page.text_input.clear()
            msg = f"Typed {len(sent_text)} char(s) on Q96 Max."
            self.remote_page.set_feedback(msg)
            self._set_footer(msg)

        def on_err(exc: Exception, tb: str) -> None:
            self.remote_page.set_feedback(f"Text input failed: {exc}", error=True)
            self._handle_worker_error(exc, tb)

        self._run_async(
            lambda: self.remote_service.send_text(serial, text),
            on_done,
            on_error=on_err,
        )

    def send_remote_tap(self, x: int, y: int, source: str) -> None:
        serial = self._active_serial
        if not serial:
            self.remote_page.set_feedback("Disconnected: connect Q96 Max first.", error=True)
            return

        def on_done(coords: tuple[int, int]) -> None:
            msg = f"Sent {source} tap at ({coords[0]}, {coords[1]})"
            self.remote_page.set_feedback(msg)
            self._set_footer(msg)

        def on_err(exc: Exception, tb: str) -> None:
            self.remote_page.set_feedback(f"Tap failed: {exc}", error=True)
            self._handle_worker_error(exc, tb)

        self._run_async(
            lambda: self.remote_service.send_tap(serial, x, y, source=source),
            on_done,
            on_error=on_err,
        )

    def send_remote_swipe(
        self, x1: int, y1: int, x2: int, y2: int, duration_ms: int, source: str
    ) -> None:
        serial = self._active_serial
        if not serial:
            self.remote_page.set_feedback("Disconnected: connect Q96 Max first.", error=True)
            return

        def on_done(coords: tuple[int, int, int, int]) -> None:
            msg = f"Sent {source} swipe ({coords[0]},{coords[1]}) → ({coords[2]},{coords[3]})"
            self.remote_page.set_feedback(msg)
            self._set_footer(msg)

        def on_err(exc: Exception, tb: str) -> None:
            self.remote_page.set_feedback(f"Swipe failed: {exc}", error=True)
            self._handle_worker_error(exc, tb)

        self._run_async(
            lambda: self.remote_service.send_swipe(
                serial, x1, y1, x2, y2, duration_ms=duration_ms, source=source
            ),
            on_done,
            on_error=on_err,
        )
