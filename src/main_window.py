from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .automation import discover_text_files, open_vscode, validate_project_paths
from .config import get_config_dir, load_json, save_json
from .excel_tools import LiveExcelController
from .remote import FirebaseRemoteControl
from .session import SessionController
from .worker import AutomationWorker
from .workbook_dialog import WorkbookEditorDialog


_DEFAULT_SETTINGS = {"typing_wpm": 30, "startup_delay_seconds": 5}
_SPEED_OPTIONS = ((15, "Slow  |  15 WPM"), (30, "Steady  |  30 WPM"), (60, "Fast  |  60 WPM"))


class MainWindow(QMainWindow):
    session_state_changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Thee-L-Bot  |  v0.2.0")
        self.resize(1280, 780)
        self.setMinimumSize(980, 650)

        self.session = SessionController()
        self.source_folder: Path | None = None
        self.thread: QThread | None = None
        self.worker: AutomationWorker | None = None
        self.excel_app = None
        self.excel_workbook = None
        self.settings_path = get_config_dir() / "settings.json"
        self.settings = load_json(self.settings_path, _DEFAULT_SETTINGS)
        self.typing_wpm = self._validated_setting("typing_wpm", {15, 30, 60}, 30)
        self.startup_delay_seconds = self._validated_setting(
            "startup_delay_seconds", None, 5, minimum=0, maximum=60
        )
        self.mode = "workspace_project"
        self.target_folder: Path | None = None

        self._build_ui()
        self._apply_styles()
        self._set_page("workspace")
        self._refresh_queue()

        self.session_state_changed.connect(self.update_status)
        self.session.add_listener(self.session_state_changed.emit)
        self.remote = FirebaseRemoteControl(self.handle_remote_command)
        if self.remote.start():
            self.remote_state_label.setText("Enabled by your local configuration")

        self.pause_shortcut = QShortcut(QKeySequence("F8"), self)
        self.pause_shortcut.activated.connect(self.toggle_pause)
        self.stop_shortcut = QShortcut(QKeySequence("Esc"), self)
        self.stop_shortcut.activated.connect(self.session.stop)

    def _validated_setting(
        self,
        key: str,
        allowed: set[int] | None,
        default: int,
        minimum: int | None = None,
        maximum: int | None = None,
    ) -> int:
        value = self.settings.get(key, default)
        if not isinstance(value, int) or isinstance(value, bool):
            return default
        if allowed is not None and value not in allowed:
            return default
        if minimum is not None and value < minimum:
            return default
        if maximum is not None and value > maximum:
            return default
        return value

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("appRoot")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self._build_brand_bar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 14, 24, 12)
        self.page_title = QLabel("Settings")
        self.page_title.setObjectName("pageTitle")
        self.status_badge = QLabel("Idle")
        self.status_badge.setObjectName("statusBadge")
        header_layout.addWidget(self.page_title)
        header_layout.addStretch()
        header_layout.addWidget(self.status_badge)
        content_layout.addWidget(header)

        self.page_stack = QStackedWidget()
        self.pages = {
            "workspace": self._build_workspace_page(),
            "queue": self._build_queue_page(),
            "settings": self._build_settings_page(),
            "monitor": self._build_monitor_page(),
            "excel": self._build_excel_page(),
        }
        for page in self.pages.values():
            self.page_stack.addWidget(page)
        content_layout.addWidget(self.page_stack, 1)

        body.addWidget(content, 1)
        root_layout.addLayout(body, 1)
        root_layout.addWidget(self._build_action_bar())
        self.setCentralWidget(root)

    def _build_brand_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("brandBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 3, 14, 3)
        name = QLabel("Thee-L-Bot")
        name.setObjectName("brandName")
        version = QLabel("v0.2.0")
        version.setObjectName("brandVersion")
        layout.addWidget(name)
        layout.addWidget(version)
        layout.addStretch()
        return bar

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(212)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 14, 12, 16)
        layout.setSpacing(7)

        layout.addWidget(self._section_label("NAVIGATION"))
        self.nav_buttons: dict[str, QPushButton] = {}
        for label, page in (
            ("Workspace", "workspace"),
            ("Build Queue", "queue"),
            ("Settings", "settings"),
            ("Live Monitor", "monitor"),
        ):
            button = QPushButton(label)
            button.setObjectName("sidebarButton")
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked=False, target=page: self._set_page(target)
            )
            self.nav_buttons[page] = button
            layout.addWidget(button)

        layout.addSpacing(18)
        layout.addWidget(self._section_label("MODE"))
        self.mode_buttons: dict[str, QPushButton] = {}
        for label, mode in (
            ("Full VS Code Project", "workspace_project"),
            ("Single File", "single_file"),
            ("Excel Studio", "excel_studio"),
        ):
            button = QPushButton(label)
            button.setObjectName("modeButton")
            button.setCheckable(True)
            button.setChecked(mode == self.mode)
            button.clicked.connect(
                lambda checked=False, selected=mode: self.set_mode(selected)
            )
            self.mode_buttons[mode] = button
            layout.addWidget(button)

        layout.addStretch()
        local_note = QLabel("FREE LOCAL USE\nNo account or device allowlist")
        local_note.setObjectName("sidebarNote")
        local_note.setWordWrap(True)
        layout.addWidget(local_note)
        return sidebar

    @staticmethod
    def _section_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("sectionLabel")
        return label

    @staticmethod
    def _page() -> tuple[QWidget, QVBoxLayout]:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(24, 8, 24, 24)
        layout.setSpacing(16)
        return widget, layout

    @staticmethod
    def _card(title: str, description: str = "") -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("surfaceCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        layout.addWidget(heading)
        if description:
            detail = QLabel(description)
            detail.setObjectName("mutedText")
            detail.setWordWrap(True)
            layout.addWidget(detail)
        return card, layout

    @staticmethod
    def _setting_row(
        layout: QVBoxLayout,
        title: str,
        description: str,
        control: QWidget,
    ) -> None:
        row = QWidget()
        row.setObjectName("settingRow")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 4, 0, 4)
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("settingTitle")
        description_label = QLabel(description)
        description_label.setObjectName("mutedText")
        description_label.setWordWrap(True)
        text_layout.addWidget(title_label)
        text_layout.addWidget(description_label)
        row_layout.addLayout(text_layout, 1)
        control.setMinimumWidth(176)
        row_layout.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(row)

    def _build_workspace_page(self) -> QWidget:
        page, layout = self._page()
        intro = QLabel(
            "Build a separate local project from a source folder, preview the file queue, "
            "or open either folder in VS Code."
        )
        intro.setObjectName("mutedText")
        layout.addWidget(intro)

        card, card_layout = self._card(
            "Workspace",
            "Local files stay on this computer unless you explicitly enable an optional integration.",
        )
        source_row = QHBoxLayout()
        self.source_input = QLineEdit()
        self.source_input.setPlaceholderText("Select a project folder")
        browse = QPushButton("Browse")
        browse.clicked.connect(self.browse_source)
        source_row.addWidget(self.source_input, 1)
        source_row.addWidget(browse)
        card_layout.addLayout(source_row)

        target_row = QHBoxLayout()
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("Choose a separate output folder")
        browse_target = QPushButton("Output Folder")
        browse_target.clicked.connect(self.browse_target)
        target_row.addWidget(self.target_input, 1)
        target_row.addWidget(browse_target)
        card_layout.addLayout(target_row)

        actions = QHBoxLayout()
        self.open_vscode_button = QPushButton("Open Source in VS Code")
        self.open_vscode_button.clicked.connect(self.open_vscode)
        self.open_target_button = QPushButton("Open Built Project")
        self.open_target_button.clicked.connect(self.open_built_project)
        refresh = QPushButton("Refresh Build Queue")
        refresh.clicked.connect(self._refresh_queue)
        actions.addWidget(self.open_vscode_button)
        actions.addWidget(self.open_target_button)
        actions.addWidget(refresh)
        actions.addStretch()
        card_layout.addLayout(actions)
        layout.addWidget(card)

        info, info_layout = self._card("Safe project builds")
        build_safety = QLabel(
            "Build Project copies supported source files into the separate output folder. "
            "The source stays unchanged; existing target files are never overwritten. "
            "Use Preview Build to inspect the queue without writing files."
        )
        build_safety.setWordWrap(True)
        info_layout.addWidget(build_safety)
        self.preview_button = QPushButton("Preview Build")
        self.preview_button.clicked.connect(self.start_dry_run)
        info_layout.addWidget(self.preview_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(info)
        layout.addStretch()
        return page

    def _build_queue_page(self) -> QWidget:
        page, layout = self._page()
        top = QHBoxLayout()
        queue_title = QLabel("Files in the selected workspace")
        queue_title.setObjectName("mutedText")
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._refresh_queue)
        top.addWidget(queue_title)
        top.addStretch()
        top.addWidget(refresh)
        layout.addLayout(top)

        card, card_layout = self._card(
            "Build Queue",
            "The project builder includes code and common project configuration files. "
            "Select a file and use Type One File only when you want to send it to the focused VS Code editor.",
        )
        self.file_list = QListWidget()
        self.file_list.itemDoubleClicked.connect(lambda _item: self.start_typing())
        card_layout.addWidget(self.file_list, 1)
        self.queue_summary = QLabel("No files loaded")
        self.queue_summary.setObjectName("mutedText")
        card_layout.addWidget(self.queue_summary)
        layout.addWidget(card, 1)
        return page

    def _build_settings_page(self) -> QWidget:
        page, layout = self._page()
        top_row = QHBoxLayout()
        typing_card, typing_layout = self._card("Typing & Pacing")

        self.speed_combo = QComboBox()
        for words_per_minute, label in _SPEED_OPTIONS:
            self.speed_combo.addItem(label, words_per_minute)
        index = self.speed_combo.findData(self.typing_wpm)
        self.speed_combo.setCurrentIndex(max(0, index))
        self.speed_combo.currentIndexChanged.connect(self._save_settings)
        self._setting_row(
            typing_layout,
            "Typing Speed",
            "Approximate pace for live input; 5 characters count as one word.",
            self.speed_combo,
        )

        self.startup_delay_spin = QSpinBox()
        self.startup_delay_spin.setRange(0, 60)
        self.startup_delay_spin.setSuffix(" s")
        self.startup_delay_spin.setValue(self.startup_delay_seconds)
        self.startup_delay_spin.valueChanged.connect(self._save_settings)
        self._setting_row(
            typing_layout,
            "Startup Delay",
            "Countdown before live typing begins so you can focus VS Code.",
            self.startup_delay_spin,
        )
        self._setting_row(
            typing_layout,
            "VS Code Focus Guard",
            "Always required for live keyboard input.",
            self._value_label("ON"),
        )

        privacy_card, privacy_layout = self._card("Behavior & Privacy")
        self._setting_row(
            privacy_layout,
            "License or Device Whitelist",
            "No paid activation, account, license key, or device registration.",
            self._value_label("Not required"),
        )
        self._setting_row(
            privacy_layout,
            "Telemetry",
            "Usage and source files are not sent to an analytics service.",
            self._value_label("Off"),
        )
        self.remote_state_label = self._value_label("Off by default")
        self._setting_row(
            privacy_layout,
            "Optional Firebase Remote Control",
            "Uses your own local configuration; it is not required for local features.",
            self.remote_state_label,
        )

        top_row.addWidget(typing_card, 1)
        top_row.addWidget(privacy_card, 1)
        layout.addLayout(top_row)

        system_card, system_layout = self._card("VS Code & System")
        self._setting_row(
            system_layout,
            "Focus Protection",
            "Live typing stops when focus leaves VS Code; this safeguard cannot be disabled.",
            self._value_label("Always on"),
        )
        self._setting_row(
            system_layout,
            "Workbook Support",
            "Create and edit local .xlsx workbooks without a Microsoft Excel subscription.",
            self._value_label("Built in"),
        )
        layout.addWidget(system_card)
        layout.addStretch()
        return page

    def _build_monitor_page(self) -> QWidget:
        page, layout = self._page()
        card, card_layout = self._card("Live Monitor", "Current local automation session.")
        self.monitor_status = QLabel("Idle")
        self.monitor_status.setObjectName("monitorStatus")
        card_layout.addWidget(self.monitor_status)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        card_layout.addWidget(self.progress_bar)
        self.monitor_file = QLabel("No active file")
        self.monitor_file.setObjectName("mutedText")
        card_layout.addWidget(self.monitor_file)
        self.monitor_count = QLabel("0 / 0 characters")
        self.monitor_count.setObjectName("mutedText")
        card_layout.addWidget(self.monitor_count)
        layout.addWidget(card)

        activity, activity_layout = self._card("Activity")
        self.activity_label = QLabel("Ready")
        self.activity_label.setWordWrap(True)
        activity_layout.addWidget(self.activity_label)
        layout.addWidget(activity)
        layout.addStretch()
        return page

    def _build_excel_page(self) -> QWidget:
        page, layout = self._page()
        intro = QLabel("Create or edit spreadsheets locally. Microsoft Excel is optional.")
        intro.setObjectName("mutedText")
        layout.addWidget(intro)
        card, card_layout = self._card("Excel Studio")
        create = QPushButton("Create Local Workbook")
        create.clicked.connect(self.create_workbook)
        edit = QPushButton("Edit Workbook (No Excel Needed)")
        edit.clicked.connect(self.edit_workbook)
        live = QPushButton("Open in Microsoft Excel")
        live.clicked.connect(self.open_live_excel)
        card_layout.addWidget(create)
        card_layout.addWidget(edit)
        card_layout.addWidget(live)
        layout.addWidget(card)
        layout.addStretch()
        return page

    def _build_action_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("actionBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(220, 10, 20, 10)
        self.action_status = QLabel("Ready")
        self.action_status.setObjectName("mutedText")
        self.start_button = QPushButton("Build Project")
        self.start_button.setObjectName("primaryButton")
        self.start_button.clicked.connect(self.start_selected_mode)
        self.type_button = QPushButton("Type One File")
        self.type_button.clicked.connect(self.start_typing)
        self.pause_button = QPushButton("Pause (F8)")
        self.pause_button.clicked.connect(self.toggle_pause)
        self.stop_button = QPushButton("Stop (Esc)")
        self.stop_button.setObjectName("stopButton")
        self.stop_button.clicked.connect(self.session.stop)
        layout.addWidget(self.action_status, 1)
        layout.addWidget(self.start_button)
        layout.addWidget(self.type_button)
        layout.addWidget(self.pause_button)
        layout.addWidget(self.stop_button)
        return bar

    @staticmethod
    def _value_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("valueLabel")
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return label

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow {
                background: #101216;
                color: #e7eaf0;
                font-family: "Segoe UI";
                font-size: 13px;
            }
            QWidget {
                background: #101216;
                color: #e7eaf0;
                font-family: "Segoe UI";
                font-size: 13px;
            }
            QWidget#appRoot { background: #101216; }
            QLabel { background: transparent; }
            QWidget#settingRow { background: transparent; }
            QFrame#brandBar { background: #861c9f; border: 0; }
            QLabel#brandName { color: white; font-size: 14px; font-weight: 700; }
            QLabel#brandVersion {
                color: #f0d7f6; background: rgba(0, 0, 0, 35);
                border-radius: 9px; padding: 3px 9px; font-size: 11px;
            }
            QFrame#sidebar {
                background: #171a20;
                border-right: 1px solid #282d36;
            }
            QLabel#sectionLabel {
                color: #818a98; font-size: 10px; font-weight: 700;
                padding: 7px 8px 2px;
            }
            QPushButton#sidebarButton, QPushButton#modeButton {
                color: #c5cad3; text-align: left; padding: 9px 11px;
                background: transparent; border: 1px solid transparent;
                border-radius: 6px;
            }
            QPushButton#sidebarButton:hover, QPushButton#modeButton:hover {
                background: #20252d;
            }
            QPushButton#sidebarButton:checked, QPushButton#modeButton:checked {
                color: #f4f7fc; background: #1b2533;
                border: 1px solid #3478f6;
            }
            QLabel#sidebarNote { color: #8d96a3; font-size: 11px; padding: 8px; }
            QLabel#pageTitle { color: #f2f4f8; font-size: 18px; font-weight: 600; }
            QLabel#statusBadge {
                color: #d3dae5; background: #20252c; border: 1px solid #303741;
                border-radius: 6px; padding: 5px 12px;
            }
            QFrame#surfaceCard {
                background: #15191f; border: 1px solid #292f38; border-radius: 9px;
            }
            QLabel#cardTitle { color: #eef1f6; font-size: 14px; font-weight: 600; }
            QLabel#settingTitle { color: #e1e5ec; font-weight: 600; }
            QLabel#mutedText { color: #969fac; }
            QLabel#valueLabel { color: #8fb3ff; font-weight: 600; }
            QLabel#monitorStatus { color: #f1f3f7; font-size: 20px; font-weight: 600; }
            QLineEdit, QComboBox, QSpinBox, QListWidget {
                background: #11151a; color: #e7eaf0;
                border: 1px solid #303741; border-radius: 6px; padding: 8px;
                selection-background-color: #2868e8;
            }
            QListWidget::item { padding: 8px; border-radius: 4px; }
            QListWidget::item:selected { background: #1c2a3e; }
            QPushButton {
                color: #e4e8ef; background: #20252c;
                border: 1px solid #333a45; border-radius: 6px;
                padding: 8px 13px;
            }
            QPushButton:hover { background: #2a3039; }
            QPushButton:disabled { color: #707782; background: #1a1d22; }
            QPushButton#primaryButton {
                background: #2869e8; border-color: #2869e8; color: white;
                font-weight: 600; padding-left: 18px; padding-right: 18px;
            }
            QPushButton#primaryButton:hover { background: #397bf4; }
            QPushButton#stopButton { color: #ffd9d9; background: #4a252a; border-color: #67343a; }
            QFrame#actionBar { background: #171a20; border-top: 1px solid #292f38; }
            QProgressBar {
                background: #232831; border: 0; border-radius: 5px; max-height: 10px;
            }
            QProgressBar::chunk { background: #3478f6; border-radius: 5px; }
            """
        )

    def _set_page(self, page: str) -> None:
        if page not in self.pages:
            return
        self.page_stack.setCurrentWidget(self.pages[page])
        self.page_title.setText(
            {
                "workspace": "Workspace",
                "queue": "Build Queue",
                "settings": "Settings",
                "monitor": "Live Monitor",
                "excel": "Excel Studio",
            }[page]
        )
        for key, button in self.nav_buttons.items():
            button.setChecked(key == page)

    def set_mode(self, mode: str) -> None:
        if mode not in self.mode_buttons:
            return
        self.mode = mode
        for key, button in self.mode_buttons.items():
            button.setChecked(key == mode)
        self.start_button.setText(
            {
                "workspace_project": "Build Project",
                "single_file": "Type Selected File",
                "excel_studio": "Open Excel Studio",
            }[mode]
        )
        self._set_page(
            {
                "workspace_project": "workspace",
                "single_file": "queue",
                "excel_studio": "excel",
            }[mode]
        )

    def start_selected_mode(self) -> None:
        if self.mode == "workspace_project":
            self.start_project_build()
        elif self.mode == "single_file":
            self.start_typing()
        else:
            self._set_page("excel")

    def _save_settings(self, *_args) -> None:
        if not hasattr(self, "speed_combo"):
            return
        self.typing_wpm = int(self.speed_combo.currentData())
        self.startup_delay_seconds = self.startup_delay_spin.value()
        try:
            save_json(
                self.settings_path,
                {
                    "typing_wpm": self.typing_wpm,
                    "startup_delay_seconds": self.startup_delay_seconds,
                },
            )
        except OSError as exc:
            QMessageBox.critical(self, "Settings error", f"Could not save settings: {exc}")

    def _refresh_queue(self) -> None:
        if not hasattr(self, "file_list"):
            return
        self.file_list.clear()
        source_text = self.source_input.text().strip()
        if not source_text:
            self.queue_summary.setText("Choose a source project folder")
            return
        folder = Path(source_text).expanduser()
        files = discover_text_files(folder)
        for path in files:
            try:
                display = str(path.relative_to(folder.resolve()))
            except ValueError:
                display = str(path)
            item = QListWidgetItem(display)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.file_list.addItem(item)
        self.queue_summary.setText(f"{len(files)} supported source file(s)")

    def update_status(self, state) -> None:
        self.status_badge.setText(state.status.capitalize())
        self.monitor_status.setText(state.status.capitalize())
        self.monitor_file.setText(state.current_file or "No active file")
        unit = state.progress_unit
        self.monitor_count.setText(
            f"{state.completed_characters:,} / {state.total_characters:,} {unit}"
        )
        if state.total_characters > 0:
            percent = round(100 * state.completed_characters / state.total_characters)
            self.progress_bar.setValue(max(0, min(100, percent)))
        else:
            self.progress_bar.setValue(0)
        self.action_status.setText(
            f"{state.status.capitalize()}  |  "
            f"{state.completed_characters:,}/{state.total_characters:,} {unit}"
        )
        self.pause_button.setText("Resume (F8)" if self.session.paused else "Pause (F8)")

    def _set_activity(self, message: str) -> None:
        self.activity_label.setText(message)
        self.action_status.setText(message)

    def toggle_pause(self) -> None:
        if self.session.paused:
            self.session.resume()
        else:
            self.session.pause()

    def handle_remote_command(self, command: str, args: dict) -> None:
        if command == "pause":
            self.session.pause()
        elif command == "resume":
            self.session.resume()
        elif command == "stop":
            self.session.stop()
        elif command == "status":
            self.update_status(self.session.state)
        elif command == "start":
            self.start_dry_run()

    def browse_source(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select source folder")
        if folder:
            self.source_folder = Path(folder)
            self.source_input.setText(folder)
            self.target_folder = self.source_folder.with_name(
                f"{self.source_folder.name}-built"
            )
            self.target_input.setText(str(self.target_folder))
            self._refresh_queue()

    def browse_target(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select or create the separate output folder"
        )
        if folder:
            self.target_folder = Path(folder)
            self.target_input.setText(folder)

    def open_vscode(self) -> None:
        source_text = self.source_input.text().strip()
        if not source_text:
            QMessageBox.warning(self, "VS Code", "Choose a source folder first")
            return
        folder = Path(source_text).expanduser()
        if not open_vscode(folder):
            QMessageBox.warning(self, "VS Code", "Could not open the workspace")

    def open_built_project(self) -> None:
        target_text = self.target_input.text().strip()
        if not target_text:
            QMessageBox.warning(self, "Built project", "Choose an output folder first.")
            return
        folder = Path(target_text).expanduser()
        if not folder.is_dir():
            QMessageBox.warning(
                self, "Built project", "Build the project before opening its output folder."
            )
            return
        if not open_vscode(folder):
            QMessageBox.warning(self, "VS Code", "Could not open the built project")

    def start_dry_run(self) -> None:
        if not self.source_input.text().strip():
            QMessageBox.warning(self, "Source", "Choose a source project folder first")
            return
        self._start_worker(dry_run=True)

    def start_project_build(self) -> None:
        source_text = self.source_input.text().strip()
        target_text = self.target_input.text().strip()
        if not source_text or not target_text:
            QMessageBox.warning(
                self, "Project folders", "Choose both a source and output folder."
            )
            return
        source = Path(source_text).expanduser()
        target = Path(target_text).expanduser()
        try:
            source, target, files = validate_project_paths(source, target)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Project folders", str(exc))
            return
        answer = QMessageBox.warning(
            self,
            "Build project copy",
            f"Build {len(files)} supported file(s) into:\n{target}\n\n"
            "The source is left unchanged. Existing files are never overwritten; "
            "a matching partial build can be resumed.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._start_worker(dry_run=False, target_folder=target)

    def start_typing(self) -> None:
        source_file = None
        selected = self.file_list.currentItem()
        if selected is not None:
            source_file = Path(selected.data(Qt.ItemDataRole.UserRole))
        if source_file is None:
            filename, _ = QFileDialog.getOpenFileName(
                self,
                "Select one source file to type",
                self.source_input.text() or str(self.source_folder or Path.home()),
                "Source files (*.py *.js *.ts *.tsx *.jsx *.java *.c *.cpp *.h *.cs *.go *.rs *.html *.css *.json *.yaml *.yml);;All files (*)",
            )
            if not filename:
                return
            source_file = Path(filename)
        answer = QMessageBox.warning(
            self,
            "Confirm keyboard automation",
            "Switch to the intended VS Code editor during the countdown. Typing is "
            "allowed only while VS Code is the foreground application and stops "
            "as soon as focus leaves VS Code.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._start_worker(dry_run=False, typing_file=source_file)

    def _start_worker(
        self,
        dry_run: bool,
        typing_file: Path | None = None,
        target_folder: Path | None = None,
    ) -> None:
        if self.thread is not None and self.thread.isRunning():
            QMessageBox.information(self, "Automation", "A task is already running")
            return
        source_text = self.source_input.text().strip()
        if not source_text and (dry_run or target_folder is not None):
            QMessageBox.warning(self, "Source", "Choose a source project folder")
            return
        folder = Path(source_text or Path.home()).expanduser()
        if (dry_run or target_folder is not None) and not folder.is_dir():
            QMessageBox.warning(self, "Source", "Select a valid source folder")
            return
        if not dry_run and (typing_file is None or not typing_file.is_file()):
            QMessageBox.warning(self, "Source", "Choose one existing source file to type")
            return

        self.thread = QThread(self)
        self.worker = AutomationWorker(
            folder,
            self.session,
            dry_run=dry_run,
            typing_file=typing_file,
            typing_wpm=self.typing_wpm,
            startup_delay_seconds=self.startup_delay_seconds,
            target_folder=target_folder,
        )
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.worker.failed.connect(self.show_failure)
        self.worker.progress.connect(self._set_activity)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.failed.connect(self.worker.deleteLater)
        self.thread.finished.connect(
            lambda thread=self.thread: self._on_worker_thread_finished(thread)
        )
        self.start_button.setEnabled(False)
        self.type_button.setEnabled(False)
        self.preview_button.setEnabled(False)
        self._set_page("monitor")
        self.thread.start()

    def _on_worker_thread_finished(self, thread: QThread) -> None:
        if self.thread is thread:
            self.thread = None
            self.worker = None
            self.start_button.setEnabled(True)
            self.type_button.setEnabled(True)
            self.preview_button.setEnabled(True)
        thread.deleteLater()

    def show_failure(self, message: str) -> None:
        QMessageBox.critical(self, "Automation error", message)

    def create_workbook(self) -> None:
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Create workbook",
            str(Path.home() / "local-output.xlsx"),
            "Excel Workbook (*.xlsx)",
        )
        if not destination:
            return
        path = Path(destination)
        if path.suffix.lower() != ".xlsx":
            path = path.with_suffix(".xlsx")
        self._show_workbook_editor(path)

    def edit_workbook(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Open workbook",
            str(Path.home()),
            "Excel Workbook (*.xlsx)",
        )
        if filename:
            self._show_workbook_editor(Path(filename))

    def _show_workbook_editor(self, path: Path) -> None:
        try:
            WorkbookEditorDialog(path, self).exec()
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Workbook error", str(exc))

    def open_live_excel(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Open spreadsheet",
            str(Path.home()),
            "Excel Workbook (*.xlsx)",
        )
        if not filename:
            return
        path = Path(filename)
        controller = LiveExcelController()
        if not controller.available():
            QMessageBox.information(
                self,
                "Spreadsheet editor",
                "Microsoft Excel integration is unavailable. The workbook will "
                "open in the built-in local editor instead.",
            )
            self._show_workbook_editor(path)
            return
        try:
            self.excel_app, self.excel_workbook = controller.open_or_create(path)
        except Exception as exc:
            QMessageBox.information(
                self,
                "Spreadsheet editor",
                f"Could not start Microsoft Excel ({exc}). Opening the local editor instead.",
            )

    def closeEvent(self, event) -> None:
        self.remote.stop()
        if self.thread is not None and self.thread.isRunning():
            self.session.stop()
            self.thread.quit()
            self.thread.wait(2000)
        super().closeEvent(event)
