"""Dark theme palette and Qt stylesheet with blue & purple accents."""

from __future__ import annotations

PALETTE = {
    "bg_root": "#0A0E17",
    "bg_sidebar": "#0F1524",
    "bg_card": "#141C2F",
    "bg_card_alt": "#19233A",
    "bg_input": "#0E1422",
    "border": "#24304D",
    "border_accent": "#4F46E5",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "blue": "#3B82F6",
    "blue_hover": "#60A5FA",
    "purple": "#8B5CF6",
    "purple_hover": "#A78BFA",
    "green": "#10B981",
    "amber": "#F59E0B",
    "red": "#EF4444",
}

STYLESHEET = """
QMainWindow, QWidget#RootWindow {
    background-color: #0A0E17;
    color: #F1F5F9;
    font-family: "Inter", "Segoe UI", "Ubuntu", "Cantarell", sans-serif;
    font-size: 13px;
}

QFrame#Sidebar {
    background-color: #0F1524;
    border-right: 1px solid #1E293B;
}

QFrame#TopBar {
    background-color: #0F1524;
    border-bottom: 1px solid #1E293B;
}

QScrollArea {
    background-color: transparent;
    border: none;
}

QScrollArea > QWidget > QWidget {
    background-color: transparent;
}

QFrame[card="true"] {
    background-color: #141C2F;
    border: 1px solid #24304D;
    border-radius: 14px;
}

QFrame[cardAlt="true"] {
    background-color: #19233A;
    border: 1px solid #2B395B;
    border-radius: 12px;
}

QLabel {
    color: #F1F5F9;
    background: transparent;
}

QLabel[role="title"] {
    font-size: 21px;
    font-weight: 700;
    color: #F8FAFC;
}

QLabel[role="subtitle"] {
    font-size: 13px;
    color: #94A3B8;
}

QLabel[role="section"] {
    font-size: 15px;
    font-weight: 600;
    color: #E2E8F0;
}

QLabel[role="metric"] {
    font-size: 24px;
    font-weight: 700;
    color: #F8FAFC;
}

QLabel[role="muted"] {
    font-size: 12px;
    color: #94A3B8;
}

QPushButton {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 13px;
}

QPushButton:hover {
    background-color: #27354F;
    border-color: #475569;
}

QPushButton:pressed {
    background-color: #162033;
}

QPushButton:disabled {
    background-color: #141B29;
    color: #475569;
    border-color: #1E293B;
}

QPushButton[variant="primary"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #8B5CF6);
    color: #FFFFFF;
    border: none;
}

QPushButton[variant="primary"]:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #7C3AED);
}

QPushButton[variant="primary"]:disabled {
    background: #1E293B;
    color: #64748B;
}

QPushButton[variant="secondary"] {
    background-color: rgba(59, 130, 246, 0.14);
    color: #93C5FD;
    border: 1px solid rgba(59, 130, 246, 0.4);
}

QPushButton[variant="secondary"]:hover {
    background-color: rgba(59, 130, 246, 0.24);
    border-color: #60A5FA;
}

QPushButton[variant="danger"] {
    background-color: rgba(239, 68, 68, 0.14);
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.45);
}

QPushButton[variant="danger"]:hover {
    background-color: rgba(239, 68, 68, 0.26);
    border-color: #EF4444;
    color: #FFFFFF;
}

QPushButton[nav="true"] {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 11px 14px;
    text-align: left;
    color: #94A3B8;
    font-weight: 500;
    font-size: 13px;
}

QPushButton[nav="true"]:hover {
    background-color: rgba(59, 130, 246, 0.10);
    color: #E2E8F0;
}

QPushButton[nav="true"][active="true"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(59, 130, 246, 0.24), stop:1 rgba(139, 92, 246, 0.24));
    border: 1px solid rgba(99, 102, 241, 0.55);
    color: #FFFFFF;
    font-weight: 600;
}

QLineEdit {
    background-color: #0E1422;
    color: #F1F5F9;
    border: 1px solid #283553;
    border-radius: 9px;
    padding: 8px 12px;
    selection-background-color: #3B82F6;
}

QLineEdit:focus {
    border-color: #6366F1;
}

QTableWidget, QListWidget, QPlainTextEdit {
    background-color: #0E1422;
    color: #E2E8F0;
    border: 1px solid #24304D;
    border-radius: 10px;
    gridline-color: #1E293B;
    outline: 0;
}

QTableWidget::item {
    padding: 8px 10px;
    border-bottom: 1px solid #182235;
}

QTableWidget::item:selected {
    background-color: rgba(99, 102, 241, 0.24);
    color: #FFFFFF;
}

QHeaderView::section {
    background-color: #141C2F;
    color: #94A3B8;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #24304D;
    font-weight: 600;
    font-size: 12px;
}

QProgressBar {
    background-color: #0E1422;
    border: 1px solid #24304D;
    border-radius: 7px;
    height: 12px;
    text-align: center;
    color: transparent;
}

QProgressBar::chunk {
    border-radius: 6px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #8B5CF6);
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #283553;
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: #3B4E7A;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QMessageBox {
    background-color: #141C2F;
    color: #F1F5F9;
}

QMessageBox QLabel {
    color: #E2E8F0;
}
"""
