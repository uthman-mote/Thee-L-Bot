from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .excel_tools import read_workbook_sheet, save_workbook_sheet


class WorkbookEditorDialog(QDialog):
    def __init__(self, path: Path, parent=None) -> None:
        super().__init__(parent)
        self.path = path
        self.sheet_name = "Data"
        initial_rows: list[list[object]] = []
        if path.exists():
            self.sheet_name, initial_rows = read_workbook_sheet(path)

        self.setWindowTitle(f"Edit workbook — {path.name}")
        self.resize(900, 600)
        self.table = QTableWidget(max(20, len(initial_rows)), 8, self)
        self.table.setHorizontalHeaderLabels(
            [f"Column {index}" for index in range(1, 9)]
        )
        for row_index, row in enumerate(initial_rows):
            for column_index, value in enumerate(row):
                if value is not None:
                    self.table.setItem(
                        row_index, column_index, QTableWidgetItem(str(value))
                    )

        add_row = QPushButton("Add row")
        add_row.clicked.connect(
            lambda: self.table.insertRow(self.table.rowCount())
        )
        add_column = QPushButton("Add column")
        add_column.clicked.connect(self._add_column)
        save = QPushButton("Save workbook")
        save.clicked.connect(self._save)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)

        controls = QHBoxLayout()
        controls.addWidget(add_row)
        controls.addWidget(add_column)
        controls.addStretch()
        controls.addWidget(save)
        controls.addWidget(cancel)
        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        layout.addLayout(controls)

    def _add_column(self) -> None:
        column = self.table.columnCount()
        self.table.insertColumn(column)
        self.table.setHorizontalHeaderItem(
            column, QTableWidgetItem(f"Column {column + 1}")
        )

    def _save(self) -> None:
        rows: list[list[object]] = []
        for row_index in range(self.table.rowCount()):
            row: list[object] = []
            for column_index in range(self.table.columnCount()):
                item = self.table.item(row_index, column_index)
                row.append(item.text() if item is not None else None)
            rows.append(row)
        try:
            save_workbook_sheet(self.path, self.sheet_name, rows)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Workbook error", str(exc))
            return
        self.accept()
