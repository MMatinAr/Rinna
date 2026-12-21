"""Shared CSV/XLSX export helpers for report endpoints."""

import csv
import io
from decimal import Decimal

from django.http import HttpResponse
from openpyxl import Workbook
from rest_framework.exceptions import ValidationError


def parse_export_format(query_params):
    """Return None, "csv" or "xlsx" for the optional ?export= parameter."""
    export = query_params.get("export")
    if not export:
        return None
    value = export.strip().lower()
    if value not in {"csv", "xlsx"}:
        raise ValidationError({"export": "فقط خروجی csv یا xlsx پشتیبانی می‌شود."})
    return value


def csv_cell(value):
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        value = value.isoformat()
    text = str(value)
    # Neutralize spreadsheet formulas that start with these characters.
    if isinstance(value, str) and text[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return f"'{text}"
    return text


def csv_response(*, filename, headers, rows):
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([csv_cell(value) for value in row])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def xlsx_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return value
    # openpyxl writes Decimal values as exact numeric cells; converting to float
    # would introduce binary rounding on large money amounts.
    if isinstance(value, (Decimal, int, float)):
        return value
    return csv_cell(str(value))


def xlsx_response(*, filename, headers, rows, title="گزارش"):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title
    sheet.append(headers)
    for row in rows:
        sheet.append([xlsx_cell(value) for value in row])
    buffer = io.BytesIO()
    workbook.save(buffer)
    response = HttpResponse(
        buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def export_response(export, *, base_filename, headers, rows):
    if export == "csv":
        return csv_response(
            filename=f"{base_filename}.csv", headers=headers, rows=rows
        )
    return xlsx_response(
        filename=f"{base_filename}.xlsx", headers=headers, rows=rows
    )
