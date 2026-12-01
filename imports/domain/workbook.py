"""Reading Excel files: values only (no formulas evaluated, macros never executed).

Header in row 1; data rows follow; fully empty rows are ignored. Every cell becomes a string:
dates as YYYY-MM-DD, times as HH:MM:SS, whole numbers without ".0".
"""

import datetime
import io

from imports.domain.definitions import EXTENSIONS, MAX_BYTES, MAX_ROWS
from shared.exceptions import DomainError

NOT_EXCEL = "Choose an Excel file (.xlsx or .xls)."
XLSX_MAGIC = b"PK\x03\x04"
XLS_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        if value.time() == datetime.time(0):
            return value.date().isoformat()
        if value.date() == datetime.date(1899, 12, 30) or value.year < 1901:
            return value.time().isoformat(timespec="seconds")
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, datetime.time):
        return value.isoformat(timespec="seconds")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _read_xlsx(data: bytes) -> list[list[str]]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        sheet = workbook.worksheets[0]
        return [[_text(v) for v in row] for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _read_xls(data: bytes) -> list[list[str]]:
    import xlrd

    book = xlrd.open_workbook(file_contents=data, on_demand=True)
    sheet = book.sheet_by_index(0)
    rows = []
    for r in range(sheet.nrows):
        row = []
        for c in range(sheet.ncols):
            cell = sheet.cell(r, c)
            if cell.ctype == xlrd.XL_CELL_DATE:
                row.append(_text(xlrd.xldate.xldate_as_datetime(cell.value, book.datemode)))
            else:
                row.append(_text(cell.value))
        rows.append(row)
    return rows


def read_workbook(name: str, data: bytes) -> tuple[list[str], list[list[str]]]:
    """(columns, data rows) or DomainError with the contract's file messages."""
    if not name.lower().endswith(EXTENSIONS):
        raise DomainError(NOT_EXCEL, "file_invalid")
    if not data:
        raise DomainError("The file is empty.", "file_empty")
    if len(data) > MAX_BYTES:
        raise DomainError("The file is larger than 10 MB.", "file_too_large")
    try:
        if data.startswith(XLSX_MAGIC):
            rows = _read_xlsx(data)
        elif data.startswith(XLS_MAGIC):
            rows = _read_xls(data)
        else:
            raise DomainError(NOT_EXCEL, "file_invalid")
    except DomainError:
        raise
    except Exception as exc:  # corrupt or unsupported workbook
        raise DomainError(NOT_EXCEL, "file_invalid") from exc
    rows = [r for r in rows if any(cell for cell in r)]
    if not rows:
        raise DomainError("The file is empty.", "file_empty")
    header, data_rows = rows[0], rows[1:]
    width = len(header)
    while width and not header[width - 1]:
        width -= 1
    columns = [h or f"Column {i + 1}" for i, h in enumerate(header[:width])]
    if not data_rows:
        raise DomainError("The file is empty.", "file_empty")
    if len(data_rows) > MAX_ROWS:
        raise DomainError("At most 5,000 rows per file.", "too_many_rows")
    cells = [(r + [""] * width)[:width] for r in data_rows]
    return columns, cells
