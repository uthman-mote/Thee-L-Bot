from __future__ import annotations

from pathlib import Path
import re

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl import load_workbook


def build_workbook(output: Path, sheets: dict[str, list[list[object]]]) -> Path:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for sheet_name, rows in sheets.items():
        sheet = workbook.create_sheet(title=sheet_name[:31])
        for row_index, row in enumerate(rows, start=1):
            for column_index, value in enumerate(row, start=1):
                cell = sheet.cell(row=row_index, column=column_index, value=value)
                if row_index == 1:
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = PatternFill("solid", fgColor="4472C4")
                    cell.alignment = Alignment(horizontal="center")
        for column in range(1, max((len(row) for row in rows), default=1) + 1):
            sheet.column_dimensions[get_column_letter(column)].width = 18
    output.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output)
    return output


def add_chart(
    workbook_path: Path,
    sheet_name: str,
    chart_type: str,
    title: str,
    data_min_row: int,
    data_max_row: int,
) -> Path:
    from openpyxl import load_workbook

    workbook = load_workbook(workbook_path)
    sheet = workbook[sheet_name]
    chart_class = {"bar": BarChart, "line": LineChart, "pie": PieChart}.get(
        chart_type, BarChart
    )
    chart = chart_class()
    chart.title = title
    chart.height = 7
    chart.width = 12
    chart.add_data(
        Reference(
            sheet,
            min_col=1,
            max_col=sheet.max_column,
            min_row=data_min_row,
            max_row=data_max_row,
        ),
        titles_from_data=True,
    )
    sheet.add_chart(chart, "E2")
    workbook.save(workbook_path)
    return workbook_path


def read_workbook_sheet(workbook_path: Path) -> tuple[str, list[list[object]]]:
    workbook = load_workbook(workbook_path, data_only=False)
    try:
        sheet = workbook.active
        rows = [
            [sheet.cell(row=row, column=column).value for column in range(1, sheet.max_column + 1)]
            for row in range(1, sheet.max_row + 1)
        ]
        return sheet.title, rows
    finally:
        workbook.close()


def _parse_workbook_value(value: object) -> object:
    if not isinstance(value, str):
        return value
    text = value.strip()
    if not text:
        return None
    if text.startswith("="):
        return text
    if re.fullmatch(r"-?\d+", text):
        try:
            return int(text)
        except ValueError:
            return text
    try:
        return float(text)
    except ValueError:
        return value


def save_workbook_sheet(
    workbook_path: Path,
    sheet_name: str,
    rows: list[list[object]],
) -> Path:
    if workbook_path.exists():
        workbook = load_workbook(workbook_path)
        sheet = workbook[sheet_name] if sheet_name in workbook.sheetnames else workbook.create_sheet(sheet_name)
    else:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = sheet_name[:31] or "Data"

    if sheet.max_row:
        sheet.delete_rows(1, sheet.max_row)
    for row_index, row in enumerate(rows, start=1):
        for column_index, value in enumerate(row, start=1):
            parsed = _parse_workbook_value(value)
            if parsed is None:
                continue
            cell = sheet.cell(row=row_index, column=column_index, value=parsed)
            if row_index == 1:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="4472C4")
                cell.alignment = Alignment(horizontal="center")
    for column in range(1, max((len(row) for row in rows), default=1) + 1):
        sheet.column_dimensions[get_column_letter(column)].width = 18

    workbook_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(workbook_path)
    workbook.close()
    return workbook_path


class LiveExcelController:
    """Windows-only COM controller. It is enabled only when pywin32/xlwings is available."""

    def __init__(self) -> None:
        self._xlwings = None
        self._pythoncom = None

    def available(self) -> bool:
        if __import__("sys").platform != "win32":
            return False
        try:
            import xlwings  # noqa: F401
            import pythoncom  # noqa: F401
            return True
        except ImportError:
            return False

    def open_or_create(self, path: Path | None = None):
        if not self.available():
            raise RuntimeError("Live Excel requires Windows, pywin32, and xlwings")
        import xlwings as xw

        app = xw.App(visible=True)
        if path and path.exists():
            workbook = app.books.open(str(path))
        else:
            workbook = app.books.add()
        return app, workbook
