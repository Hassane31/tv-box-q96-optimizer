"""Application Manager page: third-party package inspection and safe Force Stop."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..models import AppInfo
from .icons import make_icon


class AppManagerPage(QWidget):
    """Lists installed third-party packages and lets the user safely force-stop selected ones."""

    refresh_requested = Signal()
    force_stop_requested = Signal(list)
    launch_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._apps: list[AppInfo] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 24)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title = QLabel("Application Manager")
        title.setProperty("role", "title")
        subtitle = QLabel(
            "Third-party packages installed on Q96 Max (system packages are excluded and protected)"
        )
        subtitle.setProperty("role", "subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        self.refresh_btn = QPushButton("Reload Packages")
        self.refresh_btn.setProperty("variant", "secondary")
        self.refresh_btn.setIcon(make_icon("refresh", "#93C5FD", 16))
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.refresh_btn)
        root.addLayout(header)

        # Search + action bar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter by package name (e.g. iptv, player, tv)...")
        self.search_input.textChanged.connect(self._apply_filter)

        self.select_all_btn = QPushButton("Select Visible")
        self.select_all_btn.clicked.connect(self._select_visible)

        self.clear_sel_btn = QPushButton("Clear Selection")
        self.clear_sel_btn.clicked.connect(self._clear_selection)

        self.launch_btn = QPushButton("Launch Selected")
        self.launch_btn.setProperty("variant", "secondary")
        self.launch_btn.setIcon(make_icon("play", "#93C5FD", 15))
        self.launch_btn.setEnabled(False)
        self.launch_btn.clicked.connect(self._on_launch_clicked)

        self.force_stop_btn = QPushButton("Force Stop Selected (0)")
        self.force_stop_btn.setProperty("variant", "danger")
        self.force_stop_btn.setIcon(make_icon("power", "#FCA5A5", 16))
        self.force_stop_btn.setEnabled(False)
        self.force_stop_btn.clicked.connect(self._on_force_stop_clicked)

        toolbar.addWidget(self.search_input, stretch=1)
        toolbar.addWidget(self.select_all_btn)
        toolbar.addWidget(self.clear_sel_btn)
        toolbar.addWidget(self.launch_btn)
        toolbar.addWidget(self.force_stop_btn)
        root.addLayout(toolbar)

        # Table card
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Select", "Package Name", "State", "Notes / APK Path"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(False)
        self.table.itemChanged.connect(self._on_item_changed)

        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, stretch=1)

        # Safety footer banner
        footer = QFrame()
        footer.setProperty("cardAlt", True)
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(14, 10, 14, 10)
        self.summary_label = QLabel(
            "0 third-party apps loaded. Critical Android & Amlogic system packages are never listed or force-stopped."
        )
        self.summary_label.setProperty("role", "muted")
        self.summary_label.setWordWrap(True)
        f_layout.addWidget(self.summary_label)
        root.addWidget(footer)

    def set_apps(self, apps: list[AppInfo]) -> None:
        self._apps = apps
        self._populate_table()

    def _populate_table(self) -> None:
        query = self.search_input.text().strip().lower()
        filtered = [a for a in self._apps if not query or query in a.package_name.lower()]

        self.table.blockSignals(True)
        self.table.setRowCount(len(filtered))

        running_count = sum(1 for a in self._apps if a.is_running)
        for row, app in enumerate(filtered):
            chk_item = QTableWidgetItem()
            chk_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk_item.setCheckState(Qt.CheckState.Unchecked)
            chk_item.setData(Qt.ItemDataRole.UserRole, app)
            self.table.setItem(row, 0, chk_item)

            pkg_item = QTableWidgetItem(app.package_name)
            self.table.setItem(row, 1, pkg_item)

            state_text = "Running" if app.is_running else "Stopped / Idle"
            state_item = QTableWidgetItem(state_text)
            state_item.setForeground(
                QColor("#34D399") if app.is_running else QColor("#94A3B8")
            )
            self.table.setItem(row, 2, state_item)

            notes: list[str] = []
            if app.is_default_launcher:
                notes.append("Default Home Launcher")
            if app.is_input_method:
                notes.append("Active Keyboard/IME")
            if app.apk_path:
                notes.append(app.apk_path)
            note_item = QTableWidgetItem(" • ".join(notes) if notes else "Third-party app")
            if app.is_default_launcher or app.is_input_method:
                note_item.setForeground(QColor("#FBBF24"))
            else:
                note_item.setForeground(QColor("#94A3B8"))
            self.table.setItem(row, 3, note_item)

        self.table.blockSignals(False)
        self._update_selection_count()
        self.summary_label.setText(
            f"{len(self._apps)} third-party apps found ({running_count} currently running). "
            "System packages are strictly protected."
        )

    def _apply_filter(self) -> None:
        self._populate_table()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 0:
            self._update_selection_count()

    def _selected_apps(self) -> list[AppInfo]:
        selected: list[AppInfo] = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                app = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(app, AppInfo):
                    selected.append(app)
        return selected

    def _update_selection_count(self) -> None:
        count = len(self._selected_apps())
        self.force_stop_btn.setText(f"Force Stop Selected ({count})")
        self.force_stop_btn.setEnabled(count > 0)
        self.launch_btn.setEnabled(count == 1)

    def _on_launch_clicked(self) -> None:
        selected = self._selected_apps()
        if len(selected) == 1:
            self.launch_requested.emit(selected[0].package_name)

    def _select_visible(self) -> None:
        self.table.blockSignals(True)
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                item.setCheckState(Qt.CheckState.Checked)
        self.table.blockSignals(False)
        self._update_selection_count()

    def _clear_selection(self) -> None:
        self.table.blockSignals(True)
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                item.setCheckState(Qt.CheckState.Unchecked)
        self.table.blockSignals(False)
        self._update_selection_count()

    def _on_force_stop_clicked(self) -> None:
        selected = self._selected_apps()
        if not selected:
            return

        pkg_lines = "\n".join(
            f"  • {a.package_name}"
            + ("  [Default Home Launcher!]" if a.is_default_launcher else "")
            + ("  [Active Input Method!]" if a.is_input_method else "")
            for a in selected
        )
        warning_extra = ""
        if any(a.is_default_launcher or a.is_input_method for a in selected):
            warning_extra = (
                "\n\nWARNING: Your selection includes your active TV Launcher or Keyboard. "
                "Stopping it may briefly interrupt navigation until Android restarts it."
            )

        reply = QMessageBox.question(
            self,
            "Confirm Force Stop",
            f"Force-stop {len(selected)} selected third-party application(s)?\n\n"
            f"{pkg_lines}{warning_extra}\n\n"
            "Note: Force-stopping releases RAM temporarily, but Android may restart needed services.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.force_stop_requested.emit([a.package_name for a in selected])

    def set_busy(self, busy: bool) -> None:
        self.refresh_btn.setEnabled(not busy)
        if busy:
            self.force_stop_btn.setEnabled(False)
            self.launch_btn.setEnabled(False)
        else:
            self._update_selection_count()
