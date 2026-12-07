"""Virtual Android TV Remote page (Module 2): D-pad, media, volume, text, and touchpad."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..validators import validate_remote_text
from .icons import make_icon


class TouchpadWidget(QFrame):
    """Interactive 16:9 touchpad translating clicks/taps and drags into TV screen coordinates."""

    tap_requested = Signal(int, int, str)  # x, y, source
    swipe_requested = Signal(int, int, int, int, int, str)  # x1, y1, x2, y2, duration_ms, source
    hover_coords = Signal(int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(320, 190)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setStyleSheet(
            "background-color: #0E1422; border: 1px solid #334155; border-radius: 14px;"
        )

        self._screen_w = 1920
        self._screen_h = 1080
        self._source = "touchscreen"
        self._press_pos: QPointF | None = None
        self._current_pos: QPointF | None = None
        self._last_tap_pos: QPointF | None = None

    def set_target_resolution(self, width: int, height: int) -> None:
        if width > 0 and height > 0:
            self._screen_w = width
            self._screen_h = height

    def set_pointer_source(self, source: str) -> None:
        if source in ("touchscreen", "mouse"):
            self._source = source

    def _map_point(self, pos: QPointF) -> tuple[int, int]:
        w = max(1, self.width())
        h = max(1, self.height())
        nx = max(0.0, min(1.0, pos.x() / w))
        ny = max(0.0, min(1.0, pos.y() / h))
        return int(round(nx * (self._screen_w - 1))), int(round(ny * (self._screen_h - 1)))

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position()
            self._current_pos = event.position()
            self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        sx, sy = self._map_point(event.position())
        self.hover_coords.emit(sx, sy)
        if self._press_pos is not None:
            self._current_pos = event.position()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._press_pos is not None:
            end_pos = event.position()
            dist = math.hypot(end_pos.x() - self._press_pos.x(), end_pos.y() - self._press_pos.y())
            if dist < 12.0:
                tx, ty = self._map_point(end_pos)
                self._last_tap_pos = end_pos
                self.tap_requested.emit(tx, ty, self._source)
            else:
                x1, y1 = self._map_point(self._press_pos)
                x2, y2 = self._map_point(end_pos)
                duration = max(140, min(600, int(dist * 1.6)))
                self.swipe_requested.emit(x1, y1, x2, y2, duration, self._source)
            self._press_pos = None
            self._current_pos = None
            self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Subtle reference grid
        grid_pen = QPen(QColor("#1B253B"), 1, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        for frac in (0.25, 0.5, 0.75):
            x = int(self.width() * frac)
            y = int(self.height() * frac)
            painter.drawLine(x, 8, x, self.height() - 8)
            painter.drawLine(8, y, self.width() - 8, y)

        # Center hint text
        painter.setPen(QColor("#64748B"))
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            f"Touchpad ({self._screen_w}×{self._screen_h})\nClick to Tap • Drag to Swipe",
        )

        # Last tap marker
        if self._last_tap_pos is not None:
            painter.setPen(QPen(QColor("#3B82F6"), 2))
            painter.drawEllipse(self._last_tap_pos, 10, 10)

        # Active swipe gesture line
        if self._press_pos is not None and self._current_pos is not None:
            grad = QLinearGradient(self._press_pos, self._current_pos)
            grad.setColorAt(0.0, QColor("#3B82F6"))
            grad.setColorAt(1.0, QColor("#A855F7"))
            painter.setPen(QPen(grad, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(self._press_pos, self._current_pos)
            painter.setBrush(QColor("#8B5CF6"))
            painter.drawEllipse(self._current_pos, 6, 6)


class RemotePage(QScrollArea):
    """Virtual Android TV Remote with D-pad, media/volume, text input, and touchpad."""

    key_requested = Signal(str)
    text_requested = Signal(str)
    tap_requested = Signal(int, int, str)
    swipe_requested = Signal(int, int, int, int, int, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._screen_w = 1920
        self._screen_h = 1080
        self._pointer_source = "touchscreen"

        container = QWidget()
        self.setWidget(container)
        root = QVBoxLayout(container)
        root.setContentsMargins(24, 22, 24, 24)
        root.setSpacing(16)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title = QLabel("Virtual Android TV Remote")
        title.setProperty("role", "title")
        subtitle = QLabel(
            "Full replacement remote for Q96 Max over Wireless ADB (D-Pad, Media, Text Input & Touchpad)"
        )
        subtitle.setProperty("role", "subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        self.feedback_label = QLabel("Ready to send remote commands.")
        self.feedback_label.setStyleSheet(
            "background-color: #141C2F; border: 1px solid #24304D; border-radius: 9px; "
            "padding: 7px 12px; color: #93C5FD; font-size: 12px; font-weight: 600;"
        )

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.feedback_label)
        root.addLayout(header)

        columns = QHBoxLayout()
        columns.setSpacing(18)

        # LEFT COLUMN: Physical Remote Layout
        remote_card = QFrame()
        remote_card.setProperty("card", True)
        r_layout = QVBoxLayout(remote_card)
        r_layout.setContentsMargins(22, 20, 22, 20)
        r_layout.setSpacing(16)

        # Power + Navigation Top Row
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        self.btn_power = self._make_remote_btn("Power", "power", variant="danger", icon_name="power")
        self.btn_power.clicked.disconnect()
        self.btn_power.clicked.connect(self._confirm_power)
        self.btn_menu = self._make_remote_btn("Menu", "menu")
        self.btn_home = self._make_remote_btn("Home", "home", variant="secondary")
        self.btn_back = self._make_remote_btn("Back", "back")

        for b in (self.btn_power, self.btn_menu, self.btn_home, self.btn_back):
            top_row.addWidget(b)
        r_layout.addLayout(top_row)

        # Large Comfortable D-Pad Cluster
        dpad_frame = QFrame()
        dpad_frame.setProperty("cardAlt", True)
        dpad_outer = QVBoxLayout(dpad_frame)
        dpad_outer.setContentsMargins(16, 16, 16, 16)
        dpad_outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        dpad_grid = QGridLayout()
        dpad_grid.setSpacing(10)

        self.btn_up = self._make_dpad_btn("▲\nUp", "up")
        self.btn_left = self._make_dpad_btn("◀\nLeft", "left")
        self.btn_ok = self._make_dpad_btn("OK", "ok", is_center=True)
        self.btn_right = self._make_dpad_btn("▶\nRight", "right")
        self.btn_down = self._make_dpad_btn("▼\nDown", "down")

        dpad_grid.addWidget(self.btn_up, 0, 1)
        dpad_grid.addWidget(self.btn_left, 1, 0)
        dpad_grid.addWidget(self.btn_ok, 1, 1)
        dpad_grid.addWidget(self.btn_right, 1, 2)
        dpad_grid.addWidget(self.btn_down, 2, 1)

        dpad_outer.addLayout(dpad_grid)
        r_layout.addWidget(dpad_frame)

        # Volume & Media Controls
        media_grid = QGridLayout()
        media_grid.setSpacing(10)
        self.btn_vol_up = self._make_remote_btn("Vol +", "vol_up", variant="secondary")
        self.btn_vol_down = self._make_remote_btn("Vol -", "vol_down", variant="secondary")
        self.btn_mute = self._make_remote_btn("Mute", "mute")
        self.btn_prev = self._make_remote_btn("⏮ Prev", "prev")
        self.btn_play_pause = self._make_remote_btn("⏯ Play/Pause", "play_pause", variant="primary")
        self.btn_next = self._make_remote_btn("Next ⏭", "next")

        media_grid.addWidget(self.btn_vol_down, 0, 0)
        media_grid.addWidget(self.btn_mute, 0, 1)
        media_grid.addWidget(self.btn_vol_up, 0, 2)
        media_grid.addWidget(self.btn_prev, 1, 0)
        media_grid.addWidget(self.btn_play_pause, 1, 1)
        media_grid.addWidget(self.btn_next, 1, 2)
        r_layout.addLayout(media_grid)

        columns.addWidget(remote_card, stretch=1)

        # RIGHT COLUMN: Text Input + Interactive Touchpad
        right_col = QVBoxLayout()
        right_col.setSpacing(16)

        # Text Input Card
        text_card = QFrame()
        text_card.setProperty("card", True)
        t_layout = QVBoxLayout(text_card)
        t_layout.setContentsMargins(18, 16, 18, 16)
        t_layout.setSpacing(10)

        t_title = QLabel("Remote Keyboard & Text Input")
        t_title.setProperty("role", "section")
        t_hint = QLabel(
            "Type into focused Android TV search bars or login boxes (printable ASCII, safely escaped)."
        )
        t_hint.setWordWrap(True)
        t_hint.setProperty("role", "muted")

        t_row = QHBoxLayout()
        t_row.setSpacing(8)
        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Enter text to send to Q96 Max...")
        self.text_input.returnPressed.connect(self._on_send_text)

        self.send_text_btn = QPushButton("Send")
        self.send_text_btn.setProperty("variant", "primary")
        self.send_text_btn.setIcon(make_icon("send", "#FFFFFF", 15))
        self.send_text_btn.clicked.connect(self._on_send_text)

        self.enter_btn = QPushButton("Enter")
        self.enter_btn.clicked.connect(lambda: self.key_requested.emit("enter"))

        self.backspace_btn = QPushButton("⌫")
        self.backspace_btn.setToolTip("Send Backspace (KEYCODE_DEL)")
        self.backspace_btn.clicked.connect(lambda: self.key_requested.emit("backspace"))

        t_row.addWidget(self.text_input, stretch=1)
        t_row.addWidget(self.send_text_btn)
        t_row.addWidget(self.enter_btn)
        t_row.addWidget(self.backspace_btn)

        t_layout.addWidget(t_title)
        t_layout.addWidget(t_hint)
        t_layout.addLayout(t_row)
        right_col.addWidget(text_card)

        # Touchpad Card
        pad_card = QFrame()
        pad_card.setProperty("card", True)
        p_layout = QVBoxLayout(pad_card)
        p_layout.setContentsMargins(18, 16, 18, 16)
        p_layout.setSpacing(10)

        p_hdr = QHBoxLayout()
        p_title = QLabel("Touchpad & Mouse Mode")
        p_title.setProperty("role", "section")
        self.coords_label = QLabel("Cursor: --, --")
        self.coords_label.setProperty("role", "muted")
        p_hdr.addWidget(p_title)
        p_hdr.addStretch()
        p_hdr.addWidget(self.coords_label)

        mode_row = QHBoxLayout()
        mode_lbl = QLabel("Input source:")
        mode_lbl.setProperty("role", "muted")
        self.radio_touch = QRadioButton("Touchscreen Tap / Swipe")
        self.radio_mouse = QRadioButton("Mouse Click / Drag")
        self.radio_touch.setChecked(True)
        for rb in (self.radio_touch, self.radio_mouse):
            rb.setStyleSheet("color: #CBD5E1; font-size: 12px;")
        group = QButtonGroup(self)
        group.addButton(self.radio_touch)
        group.addButton(self.radio_mouse)
        self.radio_touch.toggled.connect(
            lambda checked: self._set_pointer_source("touchscreen" if checked else "mouse")
        )
        mode_row.addWidget(mode_lbl)
        mode_row.addWidget(self.radio_touch)
        mode_row.addWidget(self.radio_mouse)
        mode_row.addStretch()

        self.touchpad = TouchpadWidget()
        self.touchpad.setMinimumHeight(230)
        self.touchpad.hover_coords.connect(
            lambda x, y: self.coords_label.setText(f"Target: ({x}, {y})")
        )
        self.touchpad.tap_requested.connect(self.tap_requested.emit)
        self.touchpad.swipe_requested.connect(self.swipe_requested.emit)

        # Quick Directional Swipe Buttons
        swipe_row = QHBoxLayout()
        swipe_row.setSpacing(8)
        for label, direction in (
            ("Swipe Up", "up"),
            ("Swipe Down", "down"),
            ("Swipe Left", "left"),
            ("Swipe Right", "right"),
        ):
            btn = QPushButton(label)
            btn.clicked.connect(lambda _c=False, d=direction: self._quick_swipe(d))
            swipe_row.addWidget(btn)

        p_layout.addLayout(p_hdr)
        p_layout.addLayout(mode_row)
        p_layout.addWidget(self.touchpad, stretch=1)
        p_layout.addLayout(swipe_row)
        right_col.addWidget(pad_card, stretch=1)

        columns.addLayout(right_col, stretch=1)
        root.addLayout(columns, stretch=1)

    def _make_remote_btn(
        self, label: str, action: str, *, variant: str = "", icon_name: str | None = None
    ) -> QPushButton:
        btn = QPushButton(label)
        btn.setMinimumHeight(42)
        if variant:
            btn.setProperty("variant", variant)
        if icon_name:
            btn.setIcon(make_icon(icon_name, "#FCA5A5" if variant == "danger" else "#E2E8F0", 16))
        btn.clicked.connect(lambda _c=False, a=action: self.key_requested.emit(a))
        return btn

    def _make_dpad_btn(self, label: str, action: str, *, is_center: bool = False) -> QPushButton:
        btn = QPushButton(label)
        btn.setFixedSize(86, 72)
        if is_center:
            btn.setProperty("variant", "primary")
            btn.setStyleSheet("font-size: 16px; font-weight: 800; border-radius: 36px;")
        else:
            btn.setProperty("variant", "secondary")
            btn.setStyleSheet("font-size: 13px; font-weight: 700; border-radius: 14px;")
        btn.clicked.connect(lambda _c=False, a=action: self.key_requested.emit(a))
        return btn

    def _set_pointer_source(self, source: str) -> None:
        self._pointer_source = source
        self.touchpad.set_pointer_source(source)

    def set_screen_resolution(self, width: int, height: int) -> None:
        if width > 0 and height > 0:
            self._screen_w = width
            self._screen_h = height
            self.touchpad.set_target_resolution(width, height)

    def _quick_swipe(self, direction: str) -> None:
        cx, cy = self._screen_w // 2, self._screen_h // 2
        dx = int(self._screen_w * 0.28)
        dy = int(self._screen_h * 0.28)
        if direction == "up":
            self.swipe_requested.emit(cx, cy + dy, cx, cy - dy, 260, self._pointer_source)
        elif direction == "down":
            self.swipe_requested.emit(cx, cy - dy, cx, cy + dy, 260, self._pointer_source)
        elif direction == "left":
            self.swipe_requested.emit(cx + dx, cy, cx - dx, cy, 260, self._pointer_source)
        elif direction == "right":
            self.swipe_requested.emit(cx - dx, cy, cx + dx, cy, 260, self._pointer_source)

    def _confirm_power(self) -> None:
        reply = QMessageBox.question(
            self,
            "Send Power Key",
            "Send KEYCODE_POWER (26) to the Q96 Max?\n\n"
            "This toggles display sleep/wake on the TV Box.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.key_requested.emit("power")

    def _on_send_text(self) -> None:
        raw = self.text_input.text()
        try:
            validated = validate_remote_text(raw)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Text Input", str(exc))
            return
        self.text_requested.emit(validated)

    def set_feedback(self, text: str, *, error: bool = False) -> None:
        self.feedback_label.setText(text)
        color = "#FCA5A5" if error else "#93C5FD"
        self.feedback_label.setStyleSheet(
            f"background-color: #141C2F; border: 1px solid #24304D; border-radius: 9px; "
            f"padding: 7px 12px; color: {color}; font-size: 12px; font-weight: 600;"
        )
