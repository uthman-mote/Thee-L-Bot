from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .config import get_config_dir, load_json, save_json


@dataclass
class SessionState:
    status: str = "idle"
    current_file: str = ""
    completed_characters: int = 0
    total_characters: int = 0
    progress_unit: str = "characters"
    updated_at: float = 0.0

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "current_file": self.current_file,
            "completed_characters": self.completed_characters,
            "total_characters": self.total_characters,
            "progress_unit": self.progress_unit,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, value: dict) -> "SessionState":
        return cls(
            status=str(value.get("status", "idle")),
            current_file=str(value.get("current_file", "")),
            completed_characters=int(value.get("completed_characters", 0)),
            total_characters=int(value.get("total_characters", 0)),
            progress_unit=str(value.get("progress_unit", "characters")),
            updated_at=float(value.get("updated_at", 0.0)),
        )


class SessionController:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._pause_event = threading.Event()
        self._stop_event = threading.Event()
        self._listeners: list[Callable[[SessionState], None]] = []
        self._checkpoint_path = get_config_dir() / "session.json"
        self.state = self.load()

    @property
    def paused(self) -> bool:
        return self._pause_event.is_set()

    def add_listener(self, callback: Callable[[SessionState], None]) -> None:
        self._listeners.append(callback)

    def _emit(self) -> None:
        for callback in list(self._listeners):
            callback(self.state)

    def set_status(self, status: str) -> None:
        with self._lock:
            self.state.status = status
            self.state.updated_at = time.time()
        self.save()
        self._emit()

    def update_progress(
        self,
        current_file: str,
        completed: int,
        total: int,
        unit: str = "characters",
    ) -> None:
        with self._lock:
            self.state.current_file = current_file
            self.state.completed_characters = completed
            self.state.total_characters = total
            self.state.progress_unit = unit
            self.state.updated_at = time.time()
        self.save()
        self._emit()

    def pause(self) -> None:
        self._pause_event.set()
        self.set_status("paused")

    def resume(self) -> None:
        self._pause_event.clear()
        self.set_status("running")

    def stop(self) -> None:
        self._stop_event.set()
        self.set_status("stopped")

    def reset_stop(self) -> None:
        self._stop_event.clear()

    def wait_if_paused(self) -> bool:
        while self._pause_event.is_set():
            if self._stop_event.is_set():
                return False
            time.sleep(0.05)
        return not self._stop_event.is_set()

    def should_stop(self) -> bool:
        return self._stop_event.is_set()

    def save(self) -> None:
        save_json(self._checkpoint_path, self.state.as_dict())

    def load(self) -> SessionState:
        value = load_json(self._checkpoint_path, SessionState().as_dict())
        return SessionState.from_dict(value)
