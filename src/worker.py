from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from .automation import (
    KeyboardTyper,
    VSCodeFocusGuard,
    build_project,
    discover_text_files,
)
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
        typing_wpm: int = 30,
        startup_delay_seconds: int = 5,
        target_folder: Path | None = None,
    ) -> None:
        super().__init__()
        self.source_folder = source_folder
        self.target_folder = target_folder
        self.session = session
        self.dry_run = dry_run
        self.typing_file = typing_file
        self.typing_wpm = max(1, typing_wpm)
        self.startup_delay_seconds = max(0, startup_delay_seconds)

    @Slot()
    def run(self) -> None:
        try:
            self.session.reset_stop()
            self.session.set_status("running")
            if self.dry_run:
                files = discover_text_files(self.source_folder)
                self.session.update_progress("", 0, len(files), unit="files")
                if not files:
                    raise RuntimeError("No supported source project files found")
                for index, path in enumerate(files, start=1):
                    if not self.session.wait_if_paused():
                        break
                    self.progress.emit(f"Previewed {path.name} ({index}/{len(files)})")
                    self.session.update_progress(
                        str(path.relative_to(self.source_folder.resolve())),
                        index,
                        len(files),
                        unit="files",
                    )
                self.session.set_status(
                    "stopped" if self.session.should_stop() else "finished"
                )
                self.finished.emit()
                return
            if self.target_folder is not None:
                complete = build_project(
                    self.source_folder,
                    self.target_folder,
                    self.session,
                    self.progress.emit,
                )
                self.session.set_status(
                    "finished" if complete else "stopped"
                )
                self.finished.emit()
                return
            elif self.typing_file is not None and self.typing_file.is_file():
                files = [self.typing_file]
            else:
                raise RuntimeError("Choose one existing source file to type")
            seconds_per_character = 60 / (self.typing_wpm * 5)
            typer = KeyboardTyper(
                min_delay=seconds_per_character * 0.7,
                max_delay=seconds_per_character * 1.3,
                focus_check=VSCodeFocusGuard().is_focused,
            )
            for path in files:
                if self.session.should_stop():
                    break
                text = path.read_text(encoding="utf-8")
                self.progress.emit(f"Preparing {path.name}")
                for seconds in range(self.startup_delay_seconds, 0, -1):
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
