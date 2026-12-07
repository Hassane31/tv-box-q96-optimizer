"""RAM Monitor page: live memory gauge, 3-second auto-refresh toggle, and kernel breakdown."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import MemoryStats
from .icons import make_icon
from .widgets import CircularMemoryGauge, StatCard, format_kb, format_kb_compact


class RamMonitorPage(QScrollArea):
    """Detailed live RAM monitor polling `/proc/meminfo` every 3 seconds."""

    refresh_requested = Signal()
    auto_refresh_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)

        container = QWidget()
        self.setWidget(container)
        root = QVBoxLayout(container)
        root.setContentsMargins(24, 22, 24, 24)
        root.setSpacing(18)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title = QLabel("RAM Monitor")
        title.setProperty("role", "title")
        subtitle = QLabel(
            "Live Android 7 memory telemetry from /proc/meminfo (auto-refreshes every 3 seconds)"
        )
        subtitle.setProperty("role", "subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        self.auto_checkbox = QCheckBox("Auto-refresh (3s)")
        self.auto_checkbox.setChecked(True)
        self.auto_checkbox.setStyleSheet("color: #CBD5E1; font-weight: 600;")
        self.auto_checkbox.toggled.connect(self.auto_refresh_toggled.emit)

        self.refresh_btn = QPushButton("Sample Now")
        self.refresh_btn.setProperty("variant", "secondary")
        self.refresh_btn.setIcon(make_icon("refresh", "#93C5FD", 16))
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.auto_checkbox)
        header.addWidget(self.refresh_btn)
        root.addLayout(header)

        # Gauge + Breakdown split row
        hero = QHBoxLayout()
        hero.setSpacing(16)

        gauge_card = QFrame()
        gauge_card.setProperty("card", True)
        gauge_layout = QVBoxLayout(gauge_card)
        gauge_layout.setContentsMargins(24, 20, 24, 20)
        gauge_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gauge = CircularMemoryGauge()
        self.status_badge = QLabel("Waiting for device...")
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_badge.setStyleSheet("color: #94A3B8; font-size: 12px; font-weight: 600;")
        gauge_layout.addWidget(self.gauge, alignment=Qt.AlignmentFlag.AlignCenter)
        gauge_layout.addWidget(self.status_badge)
        hero.addWidget(gauge_card, stretch=1)

        metrics_grid = QGridLayout()
        metrics_grid.setSpacing(12)
        self.card_total = StatCard("Total Physical RAM", "--", "MemTotal", "#3B82F6")
        self.card_used = StatCard("Used RAM", "--", "Total - Available", "#8B5CF6")
        self.card_avail = StatCard("Available RAM", "--", "Usable without swapping", "#10B981")
        self.card_cached = StatCard("Page Cache & Buffers", "--", "Reclaimable kernel cache", "#06B6D4")
        self.card_free = StatCard("Unallocated Free", "--", "MemFree", "#6366F1")
        self.card_zram = StatCard("ZRAM / Swap", "--", "Compressed swap usage", "#F59E0B")

        metrics_grid.addWidget(self.card_total, 0, 0)
        metrics_grid.addWidget(self.card_used, 0, 1)
        metrics_grid.addWidget(self.card_avail, 1, 0)
        metrics_grid.addWidget(self.card_cached, 1, 1)
        metrics_grid.addWidget(self.card_free, 2, 0)
        metrics_grid.addWidget(self.card_zram, 2, 1)

        hero.addLayout(metrics_grid, stretch=2)
        root.addLayout(hero)

        # Android 7 compatibility & telemetry note card
        note_card = QFrame()
        note_card.setProperty("cardAlt", True)
        note_layout = QVBoxLayout(note_card)
        note_layout.setContentsMargins(18, 14, 18, 14)
        note_layout.setSpacing(6)
        note_title = QLabel("Android 7 Nougat Memory Model Notes")
        note_title.setProperty("role", "section")
        self.note_text = QLabel(
            "Android 7 keeps frequently used libraries in Page Cache (Cached) and compresses "
            "inactive anonymous pages into ZRAM swap to keep a 2 GB TV Box responsive. "
            "Available RAM includes reclaimable cache where supported by the kernel."
        )
        self.note_text.setWordWrap(True)
        self.note_text.setProperty("role", "muted")
        note_layout.addWidget(note_title)
        note_layout.addWidget(self.note_text)
        root.addWidget(note_card)
        root.addStretch()

    def update_memory(self, stats: MemoryStats | None) -> None:
        if stats is None:
            self.gauge.set_usage(0.0, "Disconnected")
            self.status_badge.setText("No live telemetry")
            for card in (
                self.card_total,
                self.card_used,
                self.card_avail,
                self.card_cached,
                self.card_free,
                self.card_zram,
            ):
                card.set_data("--")
            return

        self.gauge.set_usage(
            stats.usage_percent,
            f"{format_kb_compact(stats.used_kb)} / {format_kb_compact(stats.total_kb)}",
        )
        pressure = (
            "High memory pressure"
            if stats.usage_percent >= 88
            else "Moderate load"
            if stats.usage_percent >= 70
            else "Healthy headroom"
        )
        fallback_tag = " • Fallback calc" if stats.used_fallback_calc else " • Kernel MemAvailable"
        self.status_badge.setText(
            f"{pressure} • Sampled {stats.captured_at.strftime('%H:%M:%S')}{fallback_tag}"
        )

        self.card_total.set_data(format_kb(stats.total_kb), f"{stats.total_kb:,} kB")
        self.card_used.set_data(format_kb(stats.used_kb), f"{stats.usage_percent:.1f}% utilized")
        self.card_avail.set_data(format_kb(stats.available_kb), f"{stats.available_kb:,} kB")
        self.card_cached.set_data(
            format_kb(stats.cached_kb + stats.buffers_kb),
            f"Cached {format_kb_compact(stats.cached_kb)} + Buffers {format_kb_compact(stats.buffers_kb)}",
        )
        self.card_free.set_data(format_kb(stats.free_kb), f"{stats.free_kb:,} kB immediate free")
        self.card_zram.set_data(
            f"{format_kb_compact(stats.swap_used_kb)} / {format_kb_compact(stats.swap_total_kb)}",
            f"Free swap: {format_kb_compact(stats.swap_free_kb)}",
        )
