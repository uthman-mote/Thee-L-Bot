from pathlib import Path

import pytest

from src.automation import KeyboardTyper
from src.session import SessionController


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
