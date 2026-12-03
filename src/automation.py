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
    ".hpp", ".cc", ".cs", ".go", ".rs", ".html", ".css", ".scss",
    ".json", ".yaml", ".yml", ".toml", ".xml", ".sql", ".sh", ".ps1",
    ".rb", ".php", ".kt", ".swift",
}
PROJECT_CONFIG_FILES = {
    ".editorconfig",
    ".env.example",
    ".gitignore",
    "cargo.lock",
    "cargo.toml",
    "cmakelists.txt",
    "docker-compose.yml",
    "docker-compose.yaml",
    "dockerfile",
    "gemfile",
    "go.mod",
    "go.sum",
    "license",
    "license.md",
    "license.txt",
    "makefile",
    "package-lock.json",
    "package.json",
    "pom.xml",
    "pyproject.toml",
    "readme",
    "readme.md",
    "readme.txt",
    "requirements.txt",
    "setup.cfg",
    "setup.py",
    "settings.gradle",
    "tsconfig.json",
}
EXCLUDED_DIRS = {
    ".git",
    ".idea",
    ".mypy_cache",
    ".next",
    ".nuxt",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "target",
    "venv",
}
EXCLUDED_SUFFIXES = {
    ".7z", ".a", ".avi", ".bak", ".bin", ".bmp", ".class", ".dll",
    ".doc", ".docx", ".dmg", ".exe", ".flac", ".gif", ".ico", ".iso",
    ".jpeg", ".jpg", ".lib", ".mkv", ".mov", ".mp3", ".mp4", ".msi",
    ".obj", ".ogg", ".otf", ".out", ".pdf", ".png", ".ppt", ".pptx",
    ".psd", ".pyc", ".pyd", ".pyo", ".rar", ".so", ".svg", ".tar",
    ".tif", ".tiff", ".tmp", ".ttf", ".wav", ".webp", ".woff", ".woff2",
    ".xls", ".xlsx", ".xz", ".zip",
}
EXCLUDED_FILENAMES = {
    ".ds_store",
    ".env",
    ".env.local",
    ".env.production",
    ".npmrc",
    ".pypirc",
    "desktop.ini",
    "thumbs.db",
}
MODEL_DIR_NAMES = {
    "config", "configs", "dto", "entities", "include", "interface",
    "interfaces", "model", "models", "schema", "schemas", "types",
}
ENTRY_POINT_NAMES = {"app", "asgi", "cli", "index", "main", "manage", "run", "server", "wsgi"}
TEST_DIR_NAMES = {"__tests__", "spec", "specs", "test", "tests"}


def discover_text_files(root: Path) -> list[Path]:
    root = root.resolve()
    if not root.is_dir():
        return []
    result: list[Path] = []
    for current, directories, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        directories[:] = sorted(
            name
            for name in directories
            if name.casefold() not in EXCLUDED_DIRS
            and not (current_path / name).is_symlink()
        )
        for name in filenames:
            path = current_path / name
            if path.is_symlink() or not path.is_file():
                continue
            filename = path.name.casefold()
            if filename in EXCLUDED_FILENAMES:
                continue
            if (
                path.suffix.lower() not in CODE_EXTENSIONS
                and filename not in PROJECT_CONFIG_FILES
            ):
                continue
            if path.suffix.lower() in EXCLUDED_SUFFIXES:
                continue
            result.append(path)

    def build_order(path: Path) -> tuple[int, str]:
        relative = path.relative_to(root)
        parts = {part.casefold() for part in relative.parts[:-1]}
        stem = path.stem.casefold()
        if len(relative.parts) == 1 and path.name.casefold() in PROJECT_CONFIG_FILES:
            priority = 0
        elif path.suffix.casefold() in {".h", ".hpp", ".cc", ".c"} or parts & MODEL_DIR_NAMES:
            priority = 1
        elif parts & TEST_DIR_NAMES or stem.startswith("test_"):
            priority = 4
        elif stem in ENTRY_POINT_NAMES:
            priority = 3
        else:
            priority = 2
        return priority, relative.as_posix().casefold()

    return sorted(result, key=build_order)


def validate_project_paths(source: Path, target: Path) -> tuple[Path, Path, list[Path]]:
    source = source.expanduser().resolve()
    target = target.expanduser().resolve()
    if not source.is_dir():
        raise ValueError(f"Source project folder does not exist: {source}")
    if source == target or source in target.parents or target in source.parents:
        raise ValueError("Choose a target folder separate from the source project.")
    if target.exists() and not target.is_dir():
        raise ValueError(f"Target path is not a folder: {target}")
    files = discover_text_files(source)
    if not files:
        raise ValueError(f"No supported project files found in {source}")
    return source, target, files


def _files_match(first: Path, second: Path) -> bool:
    with first.open("rb") as left, second.open("rb") as right:
        while True:
            left_chunk = left.read(1024 * 1024)
            right_chunk = right.read(1024 * 1024)
            if left_chunk != right_chunk:
                return False
            if not left_chunk:
                return True


def build_project(
    source: Path,
    target: Path,
    session: SessionController,
    progress: Callable[[str], None] | None = None,
) -> bool:
    source, target, files = validate_project_paths(source, target)
    target.mkdir(parents=True, exist_ok=True)
    expected = {path.relative_to(source): path for path in files}

    for existing in target.rglob("*"):
        if existing.is_symlink():
            raise ValueError(f"Target contains a symbolic link: {existing}")
        if not existing.is_file():
            continue
        relative = existing.relative_to(target)
        original = expected.get(relative)
        if original is None:
            raise ValueError(f"Target contains an unrelated file: {existing}")
        if not _files_match(original, existing):
            raise ValueError(
                f"Target file differs from its source and will not be overwritten: {existing}"
            )

    total = len(files)
    session.update_progress("", 0, total, unit="files")
    for index, path in enumerate(files, start=1):
        if not session.wait_if_paused():
            return False
        relative = path.relative_to(source)
        destination = target / relative
        if destination.exists():
            session.update_progress(str(relative), index, total, unit="files")
            if progress is not None:
                progress(f"Already built {relative} ({index}/{total})")
            continue

        destination.parent.mkdir(parents=True, exist_ok=True)
        created = False
        copied = False
        try:
            with path.open("rb") as source_stream:
                with destination.open("xb") as target_stream:
                    created = True
                    while True:
                        if not session.wait_if_paused():
                            break
                        chunk = source_stream.read(1024 * 1024)
                        if not chunk:
                            copied = True
                            break
                        target_stream.write(chunk)
        finally:
            if created and not copied:
                destination.unlink(missing_ok=True)

        if not copied:
            return False
        session.update_progress(str(relative), index, total, unit="files")
        if progress is not None:
            progress(f"Built {relative} ({index}/{total})")
    return True


def strip_markdown_fence(text: str) -> str:
    return re.sub(r"^```[^\n]*\n|\n```$", "", text.strip(), flags=re.MULTILINE)
