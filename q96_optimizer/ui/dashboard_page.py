"""Dashboard page: device connection status, Android version, RAM overview, and hardware card."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import DeviceInfo, MemoryStats
from .icons import make_icon
from .widgets import StatCard, format_kb


class DashboardPage(QScrollArea):
    """Overview page showing connection status, Android version, and live RAM summary."""

    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)

        container = QWidget()
        self.setWidget(container)
        root = QVBoxLayout(container)
        root.setContentsMargins(24, 22, 24, 24)
        root.setSpacing(18)

        # Header row
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title = QLabel("Device Dashboard")
        title.setProperty("role", "title")
        subtitle = QLabel("Real-time overview of your connected Q96 Max Android TV Box")
        subtitle.setProperty("role", "subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        self.refresh_btn = QPushButton("Live Refresh")
        self.refresh_btn.setProperty("variant", "primary")
        self.refresh_btn.setIcon(make_icon("refresh", "#FFFFFF", 16))
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.refresh_btn)
        root.addLayout(header)

        # Top KPI cards (2x3 responsive grid)
        grid = QGridLayout()
        grid.setSpacing(14)

        self.card_status = StatCard("Connection Status", "Checking...", "Waiting for ADB", "#10B981")
        self.card_android = StatCard("Android Version", "--", "SDK & Build ID", "#8B5CF6")
        self.card_total_ram = StatCard("Total RAM", "--", "Physical system memory", "#3B82F6")
        self.card_used_ram = StatCard("Used RAM", "--", "Active + non-reclaimable", "#A855F7")
        self.card_avail_ram = StatCard("Available RAM", "--", "Ready for apps & buffers", "#06B6D4")
        self.card_display = StatCard("Display & Hardware", "--", "Resolution & SoC", "#6366F1")

        grid.addWidget(self.card_status, 0, 0)
        grid.addWidget(self.card_android, 0, 1)
        grid.addWidget(self.card_display, 0, 2)
        grid.addWidget(self.card_total_ram, 1, 0)
        grid.addWidget(self.card_used_ram, 1, 1)
        grid.addWidget(self.card_avail_ram, 1, 2)
        root.addLayout(grid)

        # RAM bar summary card
        bar_card = QFrame()
        bar_card.setProperty("card", True)
        bar_layout = QVBoxLayout(bar_card)
        bar_layout.setContentsMargins(20, 18, 20, 18)
        bar_layout.setSpacing(10)

        bar_hdr = QHBoxLayout()
        bar_title = QLabel("Memory Pressure")
        bar_title.setProperty("role", "section")
        self.ram_pct_label = QLabel("-- %")
        self.ram_pct_label.setStyleSheet("font-size: 15px; font-weight: 700; color: #93C5FD;")
        bar_hdr.addWidget(bar_title)
        bar_hdr.addStretch()
        bar_hdr.addWidget(self.ram_pct_label)

        self.ram_bar = QProgressBar()
        self.ram_bar.setRange(0, 100)
        self.ram_bar.setValue(0)
        self.ram_bar.setFixedHeight(14)

        self.ram_detail_label = QLabel("Waiting for live /proc/meminfo telemetry...")
        self.ram_detail_label.setProperty("role", "muted")

        bar_layout.addLayout(bar_hdr)
        bar_layout.addWidget(self.ram_bar)
        bar_layout.addWidget(self.ram_detail_label)
        root.addWidget(bar_card)

        # Hardware details card
        hw_card = QFrame()
        hw_card.setProperty("card", True)
        hw_layout = QVBoxLayout(hw_card)
        hw_layout.setContentsMargins(20, 18, 20, 18)
        hw_layout.setSpacing(10)

        hw_title = QLabel("Connected Device Fingerprint")
        hw_title.setProperty("role", "section")
        hw_layout.addWidget(hw_title)

        self.hw_grid = QGridLayout()
        self.hw_grid.setHorizontalSpacing(24)
        self.hw_grid.setVerticalSpacing(8)
        self._hw_fields: dict[str, QLabel] = {}

        field_specs = [
            ("ADB Target", "serial", 0, 0),
            ("Model / Manufacturer", "model", 0, 1),
            ("Device / Platform", "platform", 1, 0),
            ("Build Fingerprint", "build", 1, 1),
            ("Resolution & DPI", "resolution", 2, 0),
            ("Default Launcher", "launcher", 2, 1),
        ]
        for label_text, key, row, col in field_specs:
            cell = QVBoxLayout()
            cell.setSpacing(2)
            k_lbl = QLabel(label_text)
            k_lbl.setStyleSheet("color: #64748B; font-size: 11px; font-weight: 600;")
            v_lbl = QLabel("--")
            v_lbl.setStyleSheet("color: #E2E8F0; font-size: 13px;")
            v_lbl.setWordWrap(True)
            cell.addWidget(k_lbl)
            cell.addWidget(v_lbl)
            self.hw_grid.addLayout(cell, row, col)
            self._hw_fields[key] = v_lbl

        hw_layout.addLayout(self.hw_grid)
        root.addWidget(hw_card)
        root.addStretch()

    def update_device_info(self, info: DeviceInfo | None, status_msg: str = "") -> None:
        if info is None or not info.connected:
            self.card_status.set_data("Disconnected", status_msg or "Check Wi-Fi ADB in Device Control")
            self.card_android.set_data("--", "Unavailable")
            self.card_display.set_data("--", "Unavailable")
            for lbl in self._hw_fields.values():
                lbl.setText("--")
            return

        self.card_status.set_data("Connected", f"Wireless ADB • {info.serial}")
        self.card_android.set_data(
            f"Android 7.1.2" if info.sdk_int == 25 else f"API {info.sdk_int or '?'}",
            info.android_display_version,
        )
        self.card_display.set_data(
            info.override_resolution or info.physical_resolution,
            f"{info.manufacturer} {info.model} ({info.board_platform})",
        )

        self._hw_fields["serial"].setText(f"{info.serial} ({info.state})")
        self._hw_fields["model"].setText(f"{info.model} • {info.manufacturer}")
        self._hw_fields["platform"].setText(f"{info.device_codename} • {info.board_platform}")
        self._hw_fields["build"].setText(info.build_display)
        density_info = info.override_density or info.physical_density or "Unknown DPI"
        self._hw_fields["resolution"].setText(f"{info.resolution_summary} @ {density_info}")
        self._hw_fields["launcher"].setText(info.default_launcher or "Unknown")

    def update_memory(self, stats: MemoryStats | None) -> None:
        if stats is None:
            self.card_total_ram.set_data("--", "No data")
            self.card_used_ram.set_data("--", "No data")
            self.card_avail_ram.set_data("--", "No data")
            self.ram_bar.setValue(0)
            self.ram_pct_label.setText("-- %")
            self.ram_detail_label.setText("Waiting for device connection...")
            return

        self.card_total_ram.set_data(format_kb(stats.total_kb), "Reported via /proc/meminfo")
        self.card_used_ram.set_data(
            format_kb(stats.used_kb),
            f"{stats.usage_percent:.1f}% of physical RAM",
        )
        self.card_avail_ram.set_data(
            format_kb(stats.available_kb),
            "Kernel MemAvailable" if not stats.used_fallback_calc else "MemFree + Buffers + Cached",
        )
        self.ram_bar.setValue(int(round(stats.usage_percent)))
        self.ram_pct_label.setText(f"{stats.usage_percent:.1f}% Used")
        self.ram_detail_label.setText(
            f"Last updated {stats.captured_at.strftime('%H:%M:%S')}  •  "
            f"Free: {format_kb(stats.free_kb)}  •  "
            f"Cached: {format_kb(stats.cached_kb)}  •  "
            f"ZRAM Swap: {format_kb(stats.swap_used_kb)} / {format_kb(stats.swap_total_kb)}"
        )

    def set_busy(self, busy: bool) -> None:
        self.refresh_btn.setEnabled(not busy)
        self.refresh_btn.setText("Refreshing..." if busy else "Live Refresh")
