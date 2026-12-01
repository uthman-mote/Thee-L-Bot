from pathlib import Path

from openpyxl import load_workbook

from src.excel_tools import build_workbook, read_workbook_sheet, save_workbook_sheet


def test_build_workbook(tmp_path: Path) -> None:
    output = tmp_path / "report.xlsx"
    build_workbook(output, {"Summary": [["Name", "Amount"], ["Alpha", 10]]})
    assert output.exists()


def test_save_and_read_workbook_without_excel(tmp_path: Path) -> None:
    output = tmp_path / "editable.xlsx"
    save_workbook_sheet(
        output,
        "Data",
        [["Name", "Amount"], ["Alpha", "12"], ["Total", "=SUM(B2:B2)"]],
    )

    sheet_name, rows = read_workbook_sheet(output)
    assert sheet_name == "Data"
    assert rows[1] == ["Alpha", 12]
    assert rows[2] == ["Total", "=SUM(B2:B2)"]


def test_editing_sheet_preserves_other_sheets(tmp_path: Path) -> None:
    output = tmp_path / "multi-sheet.xlsx"
    workbook = load_workbook(build_workbook(output, {"Data": [["old"]], "Keep": [["keep"]]}))
    workbook.close()

    save_workbook_sheet(output, "Data", [["new"]])

    workbook = load_workbook(output, data_only=True)
    assert workbook["Data"]["A1"].value == "new"
    assert workbook["Keep"]["A1"].value == "keep"
    workbook.close()
