from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from .automation import KeyboardTyper, VSCodeFocusGuard, discover_text_files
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
        typing_file: Path | None = None,
    ) -> None:
        super().__init__()
        self.source_folder = source_folder
        self.session = session
        self.dry_run = dry_run
        self.typing_file = typing_file

    @Slot()
    def run(self) -> None:
        try:
            self.session.reset_stop()
            self.session.set_status("running")
            if self.dry_run:
                files = discover_text_files(self.source_folder)
            elif self.typing_file is not None and self.typing_file.is_file():
                files = [self.typing_file]
            else:
                raise RuntimeError("Choose one existing source file to type")
            if not files:
                raise RuntimeError("No supported source text files found")
            typer = KeyboardTyper(focus_check=VSCodeFocusGuard().is_focused)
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
                for seconds in range(5, 0, -1):
                    if not self.session.wait_if_paused():
                        break
                    self.progress.emit(
                        f"Focus the intended VS Code editor; typing starts in {seconds}s"
                    )
                    time.sleep(1)
                if self.session.should_stop():
                    break
                if not typer.type_text(text, self.session, str(path)):
                    break
            self.session.set_status(
                "stopped" if self.session.should_stop() else "finished"
            )
            self.finished.emit()
        except Exception as exc:
            self.session.set_status("failed")
            self.failed.emit(str(exc))
