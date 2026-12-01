from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread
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
from .excel_tools import LiveExcelController, build_workbook
from .remote import FirebaseRemoteControl
from .session import SessionController
from .web_research import research_topic
from .worker import AutomationWorker


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Local Desktop Automation")
        self.resize(760, 420)
        self.session = SessionController()
        self.source_folder = Path.cwd()
        self.thread: QThread | None = None
        self.worker: AutomationWorker | None = None

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addWidget(QLabel("Local Desktop Automation"))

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
        live_excel = QPushButton("Open Live Excel")
        live_excel.clicked.connect(self.open_live_excel)
        excel_row.addWidget(live_excel)
        layout.addLayout(excel_row)

        self.status_label = QLabel("Status: idle")
        layout.addWidget(self.status_label)
        self.setCentralWidget(root)

        self.session.add_listener(self.update_status)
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
        self._start_worker(dry_run=False)

    def _start_worker(self, dry_run: bool) -> None:
        folder = Path(self.source_input.text())
        if not folder.is_dir():
            QMessageBox.warning(self, "Source", "Select a valid source folder")
            return
        self.thread = QThread(self)
        self.worker = AutomationWorker(folder, self.session, dry_run=dry_run)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.worker.failed.connect(self.show_failure)
        self.thread.start()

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
        try:
            build_workbook(
                Path(destination),
                {"Data": [["Name", "Value"], ["Example", 1]]},
            )
        except Exception as exc:
            QMessageBox.critical(self, "Workbook error", str(exc))

    def open_live_excel(self) -> None:
        controller = LiveExcelController()
        if not controller.available():
            QMessageBox.warning(
                self,
                "Live Excel",
                "Live Excel requires Windows, pywin32, xlwings, and Microsoft Excel.",
            )
            return
        try:
            controller.open_or_create()
        except Exception as exc:
            QMessageBox.critical(self, "Live Excel error", str(exc))
