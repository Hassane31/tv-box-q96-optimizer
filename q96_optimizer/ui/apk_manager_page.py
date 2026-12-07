"""APK Installer & App Launcher page (Module 1)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..apk_service import ApkService, ApkValidationResult
from ..models import AppInfo
from .icons import make_icon


class ApkManagerPage(QWidget):
    """Browse local APKs, validate, install/update via ADB, and launch installed apps."""

    install_requested = Signal(str, bool)  # (apk_path, replace_existing)
    refresh_apps_requested = Signal()
    launch_app_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._validation: ApkValidationResult | None = None
        self._apps: list[AppInfo] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 24)
        root.setSpacing(14)

        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title = QLabel("APK Installer & Launcher")
        title.setProperty("role", "title")
        subtitle = QLabel(
            "Validate local APK files on Kali Linux, install or update over Wireless ADB, and launch apps on Q96 Max"
        )
        subtitle.setProperty("role", "subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        root.addLayout(title_box)

        # APK File Selection & Install Card
        apk_card = QFrame()
        apk_card.setProperty("card", True)
        apk_layout = QVBoxLayout(apk_card)
        apk_layout.setContentsMargins(18, 16, 18, 16)
        apk_layout.setSpacing(12)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(10)
        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("Select an .apk file from Kali Linux...")
        self.path_input.setReadOnly(True)

        self.browse_btn = QPushButton("Browse APK...")
        self.browse_btn.setProperty("variant", "secondary")
        self.browse_btn.setIcon(make_icon("apk", "#93C5FD", 16))
        self.browse_btn.clicked.connect(self._on_browse)

        pick_row.addWidget(self.path_input, stretch=1)
        pick_row.addWidget(self.browse_btn)
        apk_layout.addLayout(pick_row)

        info_row = QHBoxLayout()
        info_row.setSpacing(16)
        self.file_name_label = QLabel("File: None selected")
        self.file_name_label.setStyleSheet("font-weight: 600; color: #E2E8F0;")
        self.file_size_label = QLabel("Size: --")
        self.file_size_label.setStyleSheet("color: #94A3B8;")
        self.validation_label = QLabel("Select an APK to validate manifest and archive integrity.")
        self.validation_label.setStyleSheet("color: #94A3B8;")
        self.validation_label.setWordWrap(True)

        info_row.addWidget(self.file_name_label)
        info_row.addWidget(self.file_size_label)
        info_row.addStretch()
        apk_layout.addLayout(info_row)
        apk_layout.addWidget(self.validation_label)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        self.install_btn = QPushButton("Install APK")
        self.install_btn.setProperty("variant", "primary")
        self.install_btn.setIcon(make_icon("apk", "#FFFFFF", 16))
        self.install_btn.setEnabled(False)
        self.install_btn.clicked.connect(lambda: self._confirm_install(replace_existing=False))

        self.update_btn = QPushButton("Update Existing (adb install -r)")
        self.update_btn.setProperty("variant", "secondary")
        self.update_btn.setEnabled(False)
        self.update_btn.clicked.connect(lambda: self._confirm_install(replace_existing=True))

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedWidth(180)
        self.progress_bar.setVisible(False)

        action_row.addWidget(self.install_btn)
        action_row.addWidget(self.update_btn)
        action_row.addStretch()
        action_row.addWidget(self.progress_bar)
        apk_layout.addLayout(action_row)

        self.install_output = QPlainTextEdit()
        self.install_output.setReadOnly(True)
        self.install_output.setMaximumHeight(95)
        self.install_output.setPlaceholderText("Real ADB installation output will appear here...")
        self.install_output.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Fira Code', monospace; font-size: 12px;"
        )
        apk_layout.addWidget(self.install_output)
        root.addWidget(apk_card)

        # Installed Third-Party Packages + Launcher Card
        launch_card = QFrame()
        launch_card.setProperty("card", True)
        launch_layout = QVBoxLayout(launch_card)
        launch_layout.setContentsMargins(18, 16, 18, 16)
        launch_layout.setSpacing(10)

        l_hdr = QHBoxLayout()
        l_title = QLabel("Installed Third-Party Packages & App Launcher")
        l_title.setProperty("role", "section")

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search installed packages...")
        self.search_input.setMaximumWidth(280)
        self.search_input.textChanged.connect(self._populate_table)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setProperty("variant", "secondary")
        self.refresh_btn.setIcon(make_icon("refresh", "#93C5FD", 15))
        self.refresh_btn.clicked.connect(self.refresh_apps_requested.emit)

        self.launch_btn = QPushButton("Launch Selected App")
        self.launch_btn.setProperty("variant", "primary")
        self.launch_btn.setIcon(make_icon("play", "#FFFFFF", 15))
        self.launch_btn.setEnabled(False)
        self.launch_btn.clicked.connect(self._on_launch_clicked)

        l_hdr.addWidget(l_title)
        l_hdr.addStretch()
        l_hdr.addWidget(self.search_input)
        l_hdr.addWidget(self.refresh_btn)
        l_hdr.addWidget(self.launch_btn)
        launch_layout.addLayout(l_hdr)

        self.apps_table = QTableWidget(0, 3)
        self.apps_table.setHorizontalHeaderLabels(["Package Name", "Status", "Notes"])
        self.apps_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.apps_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.apps_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.apps_table.verticalHeader().setVisible(False)
        self.apps_table.itemSelectionChanged.connect(self._on_selection_changed)
        self.apps_table.itemDoubleClicked.connect(lambda _item: self._on_launch_clicked())

        hdr = self.apps_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        launch_layout.addWidget(self.apps_table, stretch=1)

        root.addWidget(launch_card, stretch=1)

    def _on_browse(self) -> None:
        start_dir = str(Path.home())
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Android APK File",
            start_dir,
            "Android Packages (*.apk);;All Files (*)",
        )
        if file_path:
            self.load_apk_path(file_path)

    def load_apk_path(self, file_path: str) -> None:
        """Validate and display metadata for a chosen APK path."""
        self.path_input.setText(file_path)
        try:
            res = ApkService.validate_apk(file_path)
        except ValueError as exc:
            self._validation = None
            self.file_name_label.setText(f"File: {Path(file_path).name}")
            self.file_size_label.setText("Size: --")
            self.validation_label.setText(f"Validation failed: {exc}")
            self.validation_label.setStyleSheet("color: #FCA5A5; font-weight: 600;")
            self.install_btn.setEnabled(False)
            self.update_btn.setEnabled(False)
            return

        self._validation = res
        self.file_name_label.setText(f"File: {res.filename}")
        self.file_size_label.setText(f"Size: {res.size_human} ({res.size_bytes:,} bytes)")
        if res.valid:
            self.validation_label.setText(res.message)
            self.validation_label.setStyleSheet("color: #6EE7B7; font-weight: 600;")
            self.install_btn.setEnabled(True)
            self.update_btn.setEnabled(True)
        else:
            self.validation_label.setText(res.message)
            self.validation_label.setStyleSheet("color: #FCA5A5; font-weight: 600;")
            self.install_btn.setEnabled(False)
            self.update_btn.setEnabled(False)

    def _confirm_install(self, *, replace_existing: bool) -> None:
        if not self._validation or not self._validation.valid:
            return
        mode = "Update existing app (`adb install -r`)" if replace_existing else "Install APK (`adb install`)"
        reply = QMessageBox.question(
            self,
            "Confirm APK Installation",
            f"Proceed with {mode} on your Q96 Max?\n\n"
            f"File: {self._validation.filename}\n"
            f"Size: {self._validation.size_human}\n"
            f"Path: {self._validation.path}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.install_requested.emit(str(self._validation.path), replace_existing)

    def set_install_progress(self, active: bool, message: str = "") -> None:
        self.progress_bar.setVisible(active)
        if active:
            self.progress_bar.setRange(0, 0)  # indeterminate pulsing while streaming over Wi-Fi
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(100)
        if message:
            self.install_output.appendPlainText(message)

    def set_apps(self, apps: list[AppInfo]) -> None:
        self._apps = apps
        self._populate_table()

    def _populate_table(self) -> None:
        query = self.search_input.text().strip().lower()
        filtered = [a for a in self._apps if not query or query in a.package_name.lower()]
        self.apps_table.setRowCount(len(filtered))

        for row, app in enumerate(filtered):
            pkg_item = QTableWidgetItem(app.package_name)
            pkg_item.setData(Qt.ItemDataRole.UserRole, app.package_name)
            self.apps_table.setItem(row, 0, pkg_item)

            state_item = QTableWidgetItem("Running" if app.is_running else "Idle")
            state_item.setForeground(QColor("#34D399") if app.is_running else QColor("#94A3B8"))
            self.apps_table.setItem(row, 1, state_item)

            notes: list[str] = []
            if app.is_default_launcher:
                notes.append("Default Home Launcher")
            if app.is_input_method:
                notes.append("Active IME")
            if app.apk_path:
                notes.append(app.apk_path)
            note_item = QTableWidgetItem(" • ".join(notes) if notes else "Third-party package")
            note_item.setForeground(QColor("#94A3B8"))
            self.apps_table.setItem(row, 2, note_item)

        self._on_selection_changed()

    def _on_selection_changed(self) -> None:
        has_sel = bool(self.apps_table.selectedItems())
        self.launch_btn.setEnabled(has_sel)

    def _on_launch_clicked(self) -> None:
        row = self.apps_table.currentRow()
        if row < 0:
            return
        item = self.apps_table.item(row, 0)
        if not item:
            return
        pkg = item.data(Qt.ItemDataRole.UserRole)
        if pkg:
            self.launch_app_requested.emit(str(pkg))

    def set_busy(self, busy: bool) -> None:
        self.browse_btn.setEnabled(not busy)
        self.refresh_btn.setEnabled(not busy)
        if busy:
            self.install_btn.setEnabled(False)
            self.update_btn.setEnabled(False)
            self.launch_btn.setEnabled(False)
        else:
            valid = bool(self._validation and self._validation.valid)
            self.install_btn.setEnabled(valid)
            self.update_btn.setEnabled(valid)
            self._on_selection_changed()
