"""Device Control page: Wi-Fi ADB connection checks, reconnect, reboot, and Command Audit Log."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..models import CommandLogEntry
from ..validators import validate_wifi_target
from .icons import make_icon


class DeviceControlPage(QWidget):
    """Manage Wireless ADB connection, reboot the TV Box, and inspect executed commands."""

    check_connection_requested = Signal()
    reconnect_requested = Signal(str)
    reboot_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 24)
        root.setSpacing(16)

        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title = QLabel("Settings & Device Control")
        title.setProperty("role", "title")
        subtitle = QLabel(
            "Wireless ADB connection settings, TV Box power control, and executed ADB Command Audit Log"
        )
        subtitle.setProperty("role", "subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        root.addLayout(title_box)

        # Wireless ADB Connection Card
        adb_card = QFrame()
        adb_card.setProperty("card", True)
        adb_layout = QVBoxLayout(adb_card)
        adb_layout.setContentsMargins(20, 18, 20, 18)
        adb_layout.setSpacing(12)

        adb_hdr = QLabel("Wireless ADB Connection")
        adb_hdr.setProperty("role", "section")

        self.connection_status_label = QLabel("Status: Checking...")
        self.connection_status_label.setStyleSheet("color: #CBD5E1; font-size: 13px;")

        conn_row = QHBoxLayout()
        conn_row.setSpacing(10)
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("TV Box IP:PORT (e.g. 192.168.1.11:5555)")

        self.check_btn = QPushButton("Check ADB Connection")
        self.check_btn.setProperty("variant", "secondary")
        self.check_btn.setIcon(make_icon("wifi", "#93C5FD", 16))
        self.check_btn.clicked.connect(self.check_connection_requested.emit)

        self.reconnect_btn = QPushButton("Reconnect Wi-Fi ADB")
        self.reconnect_btn.setProperty("variant", "primary")
        self.reconnect_btn.setIcon(make_icon("refresh", "#FFFFFF", 16))
        self.reconnect_btn.clicked.connect(self._on_reconnect_clicked)

        conn_row.addWidget(self.target_input, stretch=1)
        conn_row.addWidget(self.check_btn)
        conn_row.addWidget(self.reconnect_btn)

        adb_layout.addWidget(adb_hdr)
        adb_layout.addWidget(self.connection_status_label)
        adb_layout.addLayout(conn_row)
        root.addWidget(adb_card)

        # Power Control Card
        pwr_card = QFrame()
        pwr_card.setProperty("card", True)
        pwr_layout = QHBoxLayout(pwr_card)
        pwr_layout.setContentsMargins(20, 16, 20, 16)
        pwr_layout.setSpacing(14)

        pwr_text = QVBoxLayout()
        pwr_text.setSpacing(4)
        pwr_title = QLabel("TV Box Power Control")
        pwr_title.setProperty("role", "section")
        pwr_sub = QLabel(
            "Cleanly restarts Android on the Q96 Max. Wireless ADB will drop during reboot "
            "and may take 30-60 seconds to come back online."
        )
        pwr_sub.setWordWrap(True)
        pwr_sub.setProperty("role", "muted")
        pwr_text.addWidget(pwr_title)
        pwr_text.addWidget(pwr_sub)

        self.reboot_btn = QPushButton("Reboot TV Box")
        self.reboot_btn.setProperty("variant", "danger")
        self.reboot_btn.setIcon(make_icon("power", "#FCA5A5", 16))
        self.reboot_btn.clicked.connect(self._on_reboot_clicked)

        pwr_layout.addLayout(pwr_text, stretch=1)
        pwr_layout.addWidget(self.reboot_btn)
        root.addWidget(pwr_card)

        # Command Audit Log Card
        log_card = QFrame()
        log_card.setProperty("card", True)
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(20, 16, 20, 16)
        log_layout.setSpacing(8)

        log_hdr = QHBoxLayout()
        log_title = QLabel("Executed ADB Command Audit Log")
        log_title.setProperty("role", "section")
        log_hint = QLabel("All commands run via subprocess argument lists (shell=False)")
        log_hint.setProperty("role", "muted")
        log_hdr.addWidget(log_title)
        log_hdr.addStretch()
        log_hdr.addWidget(log_hint)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText("ADB command history will appear here...")
        self.log_view.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Fira Code', monospace; font-size: 12px;"
        )

        log_layout.addLayout(log_hdr)
        log_layout.addWidget(self.log_view, stretch=1)
        root.addWidget(log_card, stretch=1)

    def set_target_text(self, target: str) -> None:
        if target and not self.target_input.text().strip():
            self.target_input.setText(target)

    def set_connection_state(self, connected: bool, detail: str) -> None:
        color = "#6EE7B7" if connected else "#FCA5A5"
        self.connection_status_label.setText(f"Status: {detail}")
        self.connection_status_label.setStyleSheet(
            f"color: {color}; font-size: 13px; font-weight: 600;"
        )
        self.reboot_btn.setEnabled(connected)

    def append_log_entry(self, entry: CommandLogEntry) -> None:
        status = "OK" if entry.success else f"ERR({entry.returncode})"
        cmd_str = " ".join(entry.command)
        line = f"[{entry.timestamp}] [{status}] ({entry.duration_ms}ms) $ {cmd_str}"
        if not entry.success and entry.stderr_preview:
            line += f"\n    stderr: {entry.stderr_preview}"
        self.log_view.appendPlainText(line)

    def _on_reconnect_clicked(self) -> None:
        raw = self.target_input.text().strip()
        try:
            normalized = validate_wifi_target(raw)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Target", str(exc))
            return
        self.target_input.setText(normalized)
        self.reconnect_requested.emit(normalized)

    def _on_reboot_clicked(self) -> None:
        reply = QMessageBox.question(
            self,
            "Confirm TV Box Reboot",
            "Are you sure you want to reboot the Q96 Max TV Box?\n\n"
            "Any active playback will stop and ADB will disconnect until Android finishes booting.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.reboot_requested.emit()

    def set_busy(self, busy: bool) -> None:
        self.check_btn.setEnabled(not busy)
        self.reconnect_btn.setEnabled(not busy)
