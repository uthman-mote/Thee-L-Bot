from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from .automation import KeyboardTyper, discover_text_files
from .session import SessionController


class AutomationWorker(QObject):
    progress = Signal(str)
    finished = Signal()
    failed = Signal(str)

    def __init__(
        self,
        source_folder: Path,
        session: SessionController,
        dry_run: bool,
    ) -> None:
        super().__init__()
        self.source_folder = source_folder
        self.session = session
        self.dry_run = dry_run

    @Slot()
    def run(self) -> None:
        try:
            self.session.reset_stop()
            self.session.set_status("running")
            files = discover_text_files(self.source_folder)
            if not files:
                raise RuntimeError("No supported source text files found")
            typer = KeyboardTyper()
            for path in files:
                if self.session.should_stop():
                    break
                text = path.read_text(encoding="utf-8")
                self.progress.emit(f"Preparing {path.name}")
                if self.dry_run:
                    self.progress.emit(
                        f"DRY-RUN: {len(text)} characters from {path.name}"
                    )
                    continue
                if not typer.type_text(text, self.session, str(path)):
                    break
            self.session.set_status("finished")
            self.finished.emit()
        except Exception as exc:
            self.session.set_status("failed")
            self.failed.emit(str(exc))
