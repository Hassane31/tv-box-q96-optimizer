"""Reusable modern UI widgets, cards, formatting helpers, and memory gauge."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget


def format_kb(kb: int) -> str:
    """Format kilobytes into human-readable MB / GB."""
    if kb < 0:
        return "0 MB"
    mb = kb / 1024.0
    if mb >= 1024.0:
        return f"{mb / 1024.0:.2f} GB ({int(round(mb))} MB)"
    return f"{mb:.0f} MB"


def format_kb_compact(kb: int) -> str:
    """Compact MB/GB formatting for cards and charts."""
    if kb < 0:
        return "0 MB"
    mb = kb / 1024.0
    if mb >= 1024.0:
        return f"{mb / 1024.0:.2f} GB"
    return f"{mb:.0f} MB"


class StatCard(QFrame):
    """Clean metric card with title, primary value, and subtitle caption."""

    def __init__(
        self,
        title: str,
        value: str = "--",
        subtitle: str = "",
        accent_color: str = "#3B82F6",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        dot = QFrame()
        dot.setFixedSize(9, 9)
        dot.setStyleSheet(f"background-color: {accent_color}; border-radius: 4px;")

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("color: #94A3B8; font-size: 12px; font-weight: 600;")

        header.addWidget(dot)
        header.addWidget(self.title_label)
        header.addStretch()

        self.value_label = QLabel(value)
        self.value_label.setProperty("role", "metric")
        self.value_label.setWordWrap(True)

        self.sub_label = QLabel(subtitle)
        self.sub_label.setProperty("role", "muted")
        self.sub_label.setWordWrap(True)

        layout.addLayout(header)
        layout.addWidget(self.value_label)
        layout.addWidget(self.sub_label)

    def set_data(self, value: str, subtitle: str | None = None) -> None:
        self.value_label.setText(value)
        if subtitle is not None:
            self.sub_label.setText(subtitle)


class StatusPill(QFrame):
    """Top-bar connection status pill."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(12, 6, 12, 6)
        self._layout.setSpacing(8)

        self._dot = QFrame()
        self._dot.setFixedSize(9, 9)
        self._text = QLabel("Checking ADB...")
        self._text.setStyleSheet("font-size: 12px; font-weight: 600;")

        self._layout.addWidget(self._dot)
        self._layout.addWidget(self._text)
        self.set_status(False, "Checking ADB...")

    def set_status(self, connected: bool, text: str, warning: bool = False) -> None:
        self._text.setText(text)
        if connected:
            bg = "rgba(16, 185, 129, 0.14)"
            border = "rgba(16, 185, 129, 0.45)"
            dot_col = "#10B981"
            txt_col = "#6EE7B7"
        elif warning:
            bg = "rgba(245, 158, 11, 0.14)"
            border = "rgba(245, 158, 11, 0.45)"
            dot_col = "#F59E0B"
            txt_col = "#FCD34D"
        else:
            bg = "rgba(239, 68, 68, 0.14)"
            border = "rgba(239, 68, 68, 0.45)"
            dot_col = "#EF4444"
            txt_col = "#FCA5A5"

        self.setStyleSheet(
            f"background-color: {bg}; border: 1px solid {border}; border-radius: 14px;"
        )
        self._dot.setStyleSheet(f"background-color: {dot_col}; border-radius: 4px;")
        self._text.setStyleSheet(f"color: {txt_col}; font-size: 12px; font-weight: 600;")


class CircularMemoryGauge(QWidget):
    """Custom QPainter circular ring gauge showing RAM usage percentage."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._percent = 0.0
        self._center_sub = "Waiting..."
        self.setMinimumSize(190, 190)
        self.setMaximumSize(240, 240)

    def set_usage(self, percent: float, subtitle: str) -> None:
        self._percent = max(0.0, min(100.0, percent))
        self._center_sub = subtitle
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = min(self.width(), self.height())
        margin = 16
        rect = QRectF(
            (self.width() - side) / 2 + margin,
            (self.height() - side) / 2 + margin,
            side - 2 * margin,
            side - 2 * margin,
        )

        track_pen = QPen(QColor("#1E293B"), 14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 0, 360 * 16)

        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        if self._percent >= 88.0:
            gradient.setColorAt(0.0, QColor("#F59E0B"))
            gradient.setColorAt(1.0, QColor("#EF4444"))
        else:
            gradient.setColorAt(0.0, QColor("#3B82F6"))
            gradient.setColorAt(1.0, QColor("#8B5CF6"))

        arc_pen = QPen(gradient, 14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(arc_pen)
        span_angle = int(-self._percent / 100.0 * 360.0 * 16)
        painter.drawArc(rect, 90 * 16, span_angle)

        painter.setPen(QColor("#F8FAFC"))
        pct_font = QFont(self.font())
        pct_font.setPointSize(22)
        pct_font.setBold(True)
        painter.setFont(pct_font)
        painter.drawText(rect.adjusted(0, -14, 0, -14), Qt.AlignmentFlag.AlignCenter, f"{self._percent:.1f}%")

        painter.setPen(QColor("#94A3B8"))
        sub_font = QFont(self.font())
        sub_font.setPointSize(10)
        sub_font.setBold(False)
        painter.setFont(sub_font)
        painter.drawText(rect.adjusted(10, 26, -10, 26), Qt.AlignmentFlag.AlignCenter, self._center_sub)
