from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .automation import open_vscode
from .excel_tools import LiveExcelController
from .remote import FirebaseRemoteControl
from .session import SessionController
from .worker import AutomationWorker
from .workbook_dialog import WorkbookEditorDialog


class MainWindow(QMainWindow):
    session_state_changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Thee-L-Bot")
        self.resize(760, 420)
        self.session = SessionController()
        self.source_folder = Path.cwd()
        self.thread: QThread | None = None
        self.worker: AutomationWorker | None = None
        self.excel_app = None
        self.excel_workbook = None

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addWidget(QLabel("Thee-L-Bot"))

        source_row = QHBoxLayout()
        self.source_input = QLineEdit(str(self.source_folder))
        source_row.addWidget(self.source_input)
        browse_source = QPushButton("Browse")
        browse_source.clicked.connect(self.browse_source)
        source_row.addWidget(browse_source)
        layout.addLayout(source_row)

        action_row = QHBoxLayout()
        self.open_vscode_button = QPushButton("Open VS Code")
        self.open_vscode_button.clicked.connect(self.open_vscode)
        action_row.addWidget(self.open_vscode_button)
        self.start_button = QPushButton("Dry-run")
        self.start_button.clicked.connect(self.start_dry_run)
        action_row.addWidget(self.start_button)
        self.type_button = QPushButton("Type Locally")
        self.type_button.clicked.connect(self.start_typing)
        action_row.addWidget(self.type_button)
        self.pause_button = QPushButton("Pause")
        self.pause_button.clicked.connect(self.session.pause)
        action_row.addWidget(self.pause_button)
        self.resume_button = QPushButton("Resume")
        self.resume_button.clicked.connect(self.session.resume)
        action_row.addWidget(self.resume_button)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.session.stop)
        action_row.addWidget(self.stop_button)
        layout.addLayout(action_row)

        excel_row = QHBoxLayout()
        excel_output = QPushButton("Create Local Workbook")
        excel_output.clicked.connect(self.create_workbook)
        excel_row.addWidget(excel_output)
        edit_workbook = QPushButton("Edit Workbook (No Excel Needed)")
        edit_workbook.clicked.connect(self.edit_workbook)
        excel_row.addWidget(edit_workbook)
        live_excel = QPushButton("Open Spreadsheet")
        live_excel.clicked.connect(self.open_live_excel)
        excel_row.addWidget(live_excel)
        layout.addLayout(excel_row)

        self.status_label = QLabel("Status: idle")
        layout.addWidget(self.status_label)
        self.setCentralWidget(root)

        self.session_state_changed.connect(self.update_status)
        self.session.add_listener(self.session_state_changed.emit)
        self.remote = FirebaseRemoteControl(self.handle_remote_command)
        if self.remote.start():
            self.status_label.setText("Status: idle | Remote control enabled")

    def update_status(self, state) -> None:
        self.status_label.setText(
            f"Status: {state.status} | {state.completed_characters}/{state.total_characters}"
        )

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

    def open_vscode(self) -> None:
        folder = Path(self.source_input.text())
        if not open_vscode(folder):
            QMessageBox.warning(self, "VS Code", "Could not open the workspace")

    def start_dry_run(self) -> None:
        self._start_worker(dry_run=True)

    def start_typing(self) -> None:
        source_file, _ = QFileDialog.getOpenFileName(
            self,
            "Select one source file to type",
            self.source_input.text(),
            "Source files (*.py *.js *.ts *.tsx *.jsx *.java *.c *.cpp *.h *.cs *.go *.rs *.html *.css *.json *.yaml *.yml);;All files (*)",
        )
        if not source_file:
            return
        answer = QMessageBox.warning(
            self,
            "Confirm keyboard automation",
            "After you continue, switch to the intended VS Code editor within "
            "5 seconds. Typing is allowed only while VS Code is the foreground "
            "application and stops as soon as focus leaves VS Code.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._start_worker(dry_run=False, typing_file=Path(source_file))

    def _start_worker(
        self,
        dry_run: bool,
        typing_file: Path | None = None,
    ) -> None:
        if self.thread is not None and self.thread.isRunning():
            QMessageBox.information(self, "Automation", "A task is already running")
            return
        folder = Path(self.source_input.text())
        if dry_run and not folder.is_dir():
            QMessageBox.warning(self, "Source", "Select a valid source folder")
            return
        self.thread = QThread(self)
        self.worker = AutomationWorker(
            folder,
            self.session,
            dry_run=dry_run,
            typing_file=typing_file,
        )
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.worker.failed.connect(self.show_failure)
        self.worker.progress.connect(self.status_label.setText)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.failed.connect(self.worker.deleteLater)
        self.thread.finished.connect(
            lambda thread=self.thread: self._on_worker_thread_finished(thread)
        )
        self.start_button.setEnabled(False)
        self.type_button.setEnabled(False)
        self.thread.start()

    def _on_worker_thread_finished(self, thread: QThread) -> None:
        if self.thread is thread:
            self.thread = None
            self.worker = None
            self.start_button.setEnabled(True)
            self.type_button.setEnabled(True)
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
            self._show_workbook_editor(path)
