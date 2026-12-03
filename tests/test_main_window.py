import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json

import pytest
from PySide6.QtWidgets import QApplication

from src.main_window import MainWindow


@pytest.fixture
def main_window(tmp_path, monkeypatch):
    monkeypatch.setattr("src.main_window.get_config_dir", lambda: tmp_path)
    monkeypatch.setattr("src.session.get_config_dir", lambda: tmp_path)
    monkeypatch.setenv("REMOTE_CONTROL_ENABLED", "false")
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    yield window
    window.close()
    app.processEvents()


def test_settings_are_saved_and_modes_open_their_pages(main_window, tmp_path):
    main_window.speed_combo.setCurrentIndex(main_window.speed_combo.findData(60))
    main_window.startup_delay_spin.setValue(12)

    saved = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert saved == {"typing_wpm": 60, "startup_delay_seconds": 12}

    main_window.set_mode("single_file")
    assert main_window.page_stack.currentWidget() is main_window.pages["queue"]

    main_window.set_mode("excel_studio")
    assert main_window.page_stack.currentWidget() is main_window.pages["excel"]


def test_project_mode_has_a_build_action_and_distinct_output_folder(
    main_window, tmp_path
):
    called = []
    main_window.start_project_build = lambda: called.append(True)
    main_window.source_input.setText(str(tmp_path / "source"))
    main_window.target_input.setText(str(tmp_path / "output"))

    assert main_window.start_button.text() == "Build Project"
    assert main_window.source_input.text() != main_window.target_input.text()

    main_window.start_selected_mode()

    assert called == [True]
