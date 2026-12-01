from pathlib import Path

from src.excel_tools import build_workbook


def test_build_workbook(tmp_path: Path) -> None:
    output = tmp_path / "report.xlsx"
    build_workbook(output, {"Summary": [["Name", "Amount"], ["Alpha", 10]]})
    assert output.exists()
