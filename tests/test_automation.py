from pathlib import Path

import pytest

from src.automation import KeyboardTyper, build_project, discover_text_files
from src.session import SessionController
from src.worker import AutomationWorker


class FakeKeyboard:
    def __init__(self) -> None:
        self.events: list[tuple[str, object]] = []

    def type(self, value: str) -> None:
        self.events.append(("type", value))

    def press(self, key: object) -> None:
        self.events.append(("press", key))

    def release(self, key: object) -> None:
        self.events.append(("release", key))


def create_session(tmp_path: Path, monkeypatch) -> SessionController:
    monkeypatch.setattr("src.session.get_config_dir", lambda: tmp_path)
    return SessionController()


def test_typing_is_blocked_without_vscode_focus(tmp_path, monkeypatch) -> None:
    keyboard = FakeKeyboard()
    session = create_session(tmp_path, monkeypatch)
    typer = KeyboardTyper(
        controller=keyboard,
        min_delay=0.001,
        max_delay=0.001,
        focus_check=lambda: False,
    )

    with pytest.raises(RuntimeError, match="not the foreground application"):
        typer.type_text("unsafe", session)

    assert keyboard.events == []


def test_typing_sends_text_when_vscode_has_focus(tmp_path, monkeypatch) -> None:
    keyboard = FakeKeyboard()
    session = create_session(tmp_path, monkeypatch)
    typer = KeyboardTyper(
        controller=keyboard,
        min_delay=0.001,
        max_delay=0.001,
        focus_check=lambda: True,
    )

    assert typer.type_text("ok", session)
    assert keyboard.events == [("type", "o"), ("type", "k")]


def test_project_build_copies_supported_files_and_can_resume(tmp_path, monkeypatch) -> None:
    source = tmp_path / "source"
    target = tmp_path / "output"
    (source / "src").mkdir(parents=True)
    (source / "node_modules" / "ignored").mkdir(parents=True)
    (source / "src" / "main.py").write_text("print('hello')\n", encoding="utf-8")
    (source / "README.md").write_text("# Sample\n", encoding="utf-8")
    (source / ".env.example").write_text("TOKEN=\n", encoding="utf-8")
    (source / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    (source / "node_modules" / "ignored" / "lib.js").write_text(
        "ignored", encoding="utf-8"
    )
    (source / "image.png").write_bytes(b"binary")
    target.mkdir()
    session = create_session(tmp_path / "config", monkeypatch)

    assert [path.relative_to(source).as_posix() for path in discover_text_files(source)] == [
        ".env.example",
        "README.md",
        "src/main.py",
    ]
    assert build_project(source, target, session)
    assert build_project(source, target, session)
    assert (target / "src" / "main.py").read_text(encoding="utf-8") == "print('hello')\n"
    assert (target / "README.md").read_text(encoding="utf-8") == "# Sample\n"
    assert not (target / ".env").exists()
    assert (source / "src" / "main.py").read_text(encoding="utf-8") == "print('hello')\n"


def test_project_build_never_overwrites_existing_target_files(
    tmp_path, monkeypatch
) -> None:
    source = tmp_path / "source"
    target = tmp_path / "output"
    source.mkdir()
    target.mkdir()
    (source / "main.py").write_text("source\n", encoding="utf-8")
    (target / "main.py").write_text("user change\n", encoding="utf-8")
    session = create_session(tmp_path / "config", monkeypatch)

    with pytest.raises(ValueError, match="will not be overwritten"):
        build_project(source, target, session)

    assert (target / "main.py").read_text(encoding="utf-8") == "user change\n"


def test_project_build_rejects_target_inside_source(tmp_path, monkeypatch) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "main.py").write_text("pass\n", encoding="utf-8")
    session = create_session(tmp_path / "config", monkeypatch)

    with pytest.raises(ValueError, match="separate"):
        build_project(source, source / "output", session)


def test_worker_builds_project_and_reports_file_progress(tmp_path, monkeypatch) -> None:
    source = tmp_path / "source"
    target = tmp_path / "output"
    source.mkdir()
    (source / "main.py").write_text("print('done')\n", encoding="utf-8")
    session = create_session(tmp_path / "config", monkeypatch)
    worker = AutomationWorker(
        source,
        session,
        dry_run=False,
        target_folder=target,
    )
    finished = []
    failures = []
    worker.finished.connect(lambda: finished.append(True))
    worker.failed.connect(failures.append)

    worker.run()

    assert finished == [True]
    assert failures == []
    assert session.state.status == "finished"
    assert session.state.progress_unit == "files"
    assert session.state.completed_characters == 1
    assert (target / "main.py").read_text(encoding="utf-8") == "print('done')\n"
