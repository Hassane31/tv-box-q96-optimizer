"""Quick Optimize page: animation scale controls and safe Android 7 cleanup."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import AnimationSettings, CleanupResult
from .icons import make_icon
from .widgets import StatCard, format_kb


class OptimizePage(QScrollArea):
    """Provides animation scale toggles (0.0x / 1.0x) and safe cache/background cleanup."""

    refresh_requested = Signal()
    disable_animations_requested = Signal()
    restore_animations_requested = Signal()
    safe_cleanup_requested = Signal()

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
        title = QLabel("Quick Optimize")
        title.setProperty("role", "title")
        subtitle = QLabel(
            "Safe, reversible performance tuning for Android 7 Nougat on 2 GB TV Boxes"
        )
        subtitle.setProperty("role", "subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        self.refresh_btn = QPushButton("Read Current Settings")
        self.refresh_btn.setProperty("variant", "secondary")
        self.refresh_btn.setIcon(make_icon("refresh", "#93C5FD", 16))
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.refresh_btn)
        root.addLayout(header)

        # Animation Scales Card
        anim_card = QFrame()
        anim_card.setProperty("card", True)
        anim_layout = QVBoxLayout(anim_card)
        anim_layout.setContentsMargins(20, 18, 20, 18)
        anim_layout.setSpacing(14)

        anim_title = QLabel("UI Animation Scales")
        anim_title.setProperty("role", "section")
        anim_desc = QLabel(
            "Disabling window, transition, and animator duration scales eliminates visual transitions "
            "and makes remote-control navigation feel snappier on Amlogic Android 7 hardware."
        )
        anim_desc.setWordWrap(True)
        anim_desc.setProperty("role", "muted")

        scale_grid = QGridLayout()
        scale_grid.setSpacing(12)
        self.card_win_anim = StatCard("Window Animation Scale", "--", "window_animation_scale", "#3B82F6")
        self.card_trans_anim = StatCard("Transition Animation Scale", "--", "transition_animation_scale", "#8B5CF6")
        self.card_dur_anim = StatCard("Animator Duration Scale", "--", "animator_duration_scale", "#6366F1")
        scale_grid.addWidget(self.card_win_anim, 0, 0)
        scale_grid.addWidget(self.card_trans_anim, 0, 1)
        scale_grid.addWidget(self.card_dur_anim, 0, 2)

        anim_btns = QHBoxLayout()
        anim_btns.setSpacing(12)
        self.disable_anim_btn = QPushButton("Disable All Animations (0.0x)")
        self.disable_anim_btn.setProperty("variant", "primary")
        self.disable_anim_btn.setIcon(make_icon("optimize", "#FFFFFF", 16))
        self.disable_anim_btn.clicked.connect(self._confirm_disable_animations)

        self.restore_anim_btn = QPushButton("Restore Default Animations (1.0x)")
        self.restore_anim_btn.setProperty("variant", "secondary")
        self.restore_anim_btn.clicked.connect(self._confirm_restore_animations)

        anim_btns.addWidget(self.disable_anim_btn)
        anim_btns.addWidget(self.restore_anim_btn)
        anim_btns.addStretch()

        anim_layout.addWidget(anim_title)
        anim_layout.addWidget(anim_desc)
        anim_layout.addLayout(scale_grid)
        anim_layout.addLayout(anim_btns)
        root.addWidget(anim_card)

        # Safe Cleanup Card
        clean_card = QFrame()
        clean_card.setProperty("card", True)
        clean_layout = QVBoxLayout(clean_card)
        clean_layout.setContentsMargins(20, 18, 20, 18)
        clean_layout.setSpacing(12)

        clean_title = QLabel("Safe Cache & Background Process Cleanup")
        clean_title.setProperty("role", "section")
        clean_desc = QLabel(
            "This operation runs two safe, standard Android commands:\n"
            "  1. `pm trim-caches 536870912 internal` — asks Android's PackageManager to clear "
            "expendable app cache files on /data without touching logins, databases, or user settings.\n"
            "  2. `am kill-all` — asks ActivityManager to release idle/cached background processes "
            "that Android already marks as safe to reclaim.\n\n"
            "Transparency Note: Force-stopping or killing background apps temporarily frees memory "
            "for the active app, but it does NOT permanently increase available RAM because Android "
            "automatically restarts required services and re-caches apps as you use the TV Box."
        )
        clean_desc.setWordWrap(True)
        clean_desc.setProperty("role", "muted")

        clean_actions = QHBoxLayout()
        self.cleanup_btn = QPushButton("Run Safe Cleanup")
        self.cleanup_btn.setProperty("variant", "primary")
        self.cleanup_btn.setIcon(make_icon("shield", "#FFFFFF", 16))
        self.cleanup_btn.clicked.connect(self._confirm_safe_cleanup)
        clean_actions.addWidget(self.cleanup_btn)
        clean_actions.addStretch()

        self.cleanup_result_label = QLabel("No cleanup run yet in this session.")
        self.cleanup_result_label.setWordWrap(True)
        self.cleanup_result_label.setStyleSheet(
            "background-color: #0E1422; border: 1px solid #24304D; border-radius: 10px; "
            "padding: 12px; color: #CBD5E1; font-size: 12px;"
        )

        clean_layout.addWidget(clean_title)
        clean_layout.addWidget(clean_desc)
        clean_layout.addLayout(clean_actions)
        clean_layout.addWidget(self.cleanup_result_label)
        root.addWidget(clean_card)
        root.addStretch()

    def update_animations(self, settings: AnimationSettings | None) -> None:
        if settings is None:
            for card in (self.card_win_anim, self.card_trans_anim, self.card_dur_anim):
                card.set_data("--")
            return

        def fmt(val: float | None) -> tuple[str, str]:
            if val is None:
                return "Unknown", "Unparseable"
            if val == 0.0:
                return "0.0x (Off)", "Animations disabled"
            if val == 1.0:
                return "1.0x (Default)", "Standard Android speed"
            return f"{val:g}x", "Custom scale"

        w_val, w_sub = fmt(settings.window_scale)
        t_val, t_sub = fmt(settings.transition_scale)
        a_val, a_sub = fmt(settings.animator_scale)
        self.card_win_anim.set_data(w_val, f"window_animation_scale • {w_sub}")
        self.card_trans_anim.set_data(t_val, f"transition_animation_scale • {t_sub}")
        self.card_dur_anim.set_data(a_val, f"animator_duration_scale • {a_sub}")

    def show_cleanup_result(self, res: CleanupResult) -> None:
        delta_kb = res.after_available_kb - res.before_available_kb
        sign = "+" if delta_kb >= 0 else ""
        notes_text = "\n".join(f"• {n}" for n in res.notes)
        self.cleanup_result_label.setText(
            f"Cleanup completed.\n"
            f"Available RAM: {format_kb(res.before_available_kb)} → {format_kb(res.after_available_kb)} "
            f"({sign}{delta_kb // 1024} MB)\n"
            f"Internal /data storage: {res.storage_before_avail} → {res.storage_after_avail}\n"
            f"{notes_text}"
        )

    def _confirm_disable_animations(self) -> None:
        reply = QMessageBox.question(
            self,
            "Disable Android Animations",
            "Set window, transition, and animator duration scales to 0.0x on the Q96 Max?\n\n"
            "You can restore defaults (1.0x) at any time.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.disable_animations_requested.emit()

    def _confirm_restore_animations(self) -> None:
        reply = QMessageBox.question(
            self,
            "Restore Default Animations",
            "Restore window, transition, and animator duration scales to 1.0x?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.restore_animations_requested.emit()

    def _confirm_safe_cleanup(self) -> None:
        reply = QMessageBox.question(
            self,
            "Run Safe Cleanup",
            "Trim non-essential internal app caches (`pm trim-caches`) and release idle "
            "background processes (`am kill-all`)?\n\n"
            "No apps will be uninstalled and no user data will be deleted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.safe_cleanup_requested.emit()

    def set_busy(self, busy: bool) -> None:
        for btn in (
            self.refresh_btn,
            self.disable_anim_btn,
            self.restore_anim_btn,
            self.cleanup_btn,
        ):
            btn.setEnabled(not busy)
