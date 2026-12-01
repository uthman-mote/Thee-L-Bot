from __future__ import annotations

import random
import re
import os
import subprocess
import time
from pathlib import Path
from typing import Callable

from pynput.keyboard import Controller, Key

from .session import SessionController


SPECIAL_KEYS = {"\n": Key.enter, "\t": Key.tab}
VSCODE_PROCESS_NAMES = {
    "code.exe",
    "code - insiders.exe",
    "code - oss.exe",
    "codium.exe",
}


class VSCodeFocusGuard:
    def is_focused(self) -> bool:
        if os.name != "nt":
            return False

        try:
            import pywintypes
            import win32api
            import win32con
            import win32gui
            import win32process
        except ImportError:
            return False

        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return False
            _, process_id = win32process.GetWindowThreadProcessId(hwnd)
            access = win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_VM_READ
            process = win32api.OpenProcess(access, False, process_id)
            try:
                executable = win32process.GetModuleFileNameEx(process, 0)
            finally:
                win32api.CloseHandle(process)
        except (OSError, pywintypes.error):
            return False
        return Path(executable).name.casefold() in VSCODE_PROCESS_NAMES


class KeyboardTyper:
    def __init__(
        self,
        controller: Controller | None = None,
        min_delay: float = 0.02,
        max_delay: float = 0.08,
        typo_rate: float = 0.0,
        focus_check: Callable[[], bool] | None = None,
    ) -> None:
        self.controller = controller or Controller()
        self.min_delay = max(0.001, min_delay)
        self.max_delay = max(self.min_delay, max_delay)
        self.typo_rate = min(0.20, max(0.0, typo_rate))
        self.focus_check = focus_check or VSCodeFocusGuard().is_focused

    def delay(self) -> float:
        return random.uniform(self.min_delay, self.max_delay)

    def _ensure_vscode_focused(self) -> None:
        if not self.focus_check():
            raise RuntimeError(
                "Typing stopped because Visual Studio Code is not the foreground "
                "application. Focus the intended VS Code editor and start again."
            )

    def type_text(
        self,
        text: str,
        session: SessionController,
        current_file: str = "",
    ) -> bool:
        for index, character in enumerate(text):
            if not session.wait_if_paused():
                return False
            self._ensure_vscode_focused()
            if character in SPECIAL_KEYS:
                self.controller.press(SPECIAL_KEYS[character])
                self.controller.release(SPECIAL_KEYS[character])
            else:
                self.controller.type(character)

            if (
                character.isalpha()
                and random.random() < self.typo_rate
                and character.isascii()
            ):
                self._ensure_vscode_focused()
                wrong = random.choice("abcdefghijklmnopqrstuvwxyz")
                self.controller.type(wrong)
                time.sleep(self.delay())
                self._ensure_vscode_focused()
                self.controller.press(Key.backspace)
                self.controller.release(Key.backspace)

            if index % 20 == 0:
                session.update_progress(current_file, index + 1, len(text))
            time.sleep(self.delay())
        session.update_progress(current_file, len(text), len(text))
        return True


def open_vscode(workspace: Path) -> bool:
    workspace = workspace.resolve()
    if not workspace.exists():
        return False
    try:
        result = subprocess.run(
            ["code", str(workspace)],
            check=False,
            capture_output=True,
            timeout=15,
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def create_files(workspace: Path, files: dict[str, str]) -> list[Path]:
    workspace = workspace.resolve()
    created: list[Path] = []
    for relative_name, content in files.items():
        relative = Path(relative_name)
        if relative.is_absolute() or ".." in relative.parts:
            continue
        target = workspace / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created.append(target)
    return created


CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".cpp", ".h",
    ".cs", ".go", ".rs", ".html", ".css", ".json", ".yaml", ".yml",
}


def discover_text_files(root: Path) -> list[Path]:
    root = root.resolve()
    ignored = {".git", ".venv", "node_modules", "__pycache__", "dist", "build"}
    if not root.is_dir():
        return []
    result: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file() or any(part in ignored for part in path.parts):
            continue
        if path.suffix.lower() in CODE_EXTENSIONS:
            result.append(path)
    return sorted(result)


def strip_markdown_fence(text: str) -> str:
    return re.sub(r"^```[^\n]*\n|\n```$", "", text.strip(), flags=re.MULTILINE)
