import csv
import json
import os
from dataclasses import asdict
from typing import Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from models import CheckStatus, VerificationResult

class ReportExporter:
    """Управляет сохранением настроек пользователя и экспортом отчётов проверки."""

    CONFIG_FILE = "config.json"

    @classmethod
    def load_last_directory(cls) -> str:
        if not os.path.isfile(cls.CONFIG_FILE):
            return ""
        try:
            with open(cls.CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return str(data.get("last_root_dir", ""))
        except Exception:
            return ""

    @classmethod
    def save_last_directory(cls, directory: str) -> None:
        try:
            with open(cls.CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"last_root_dir": directory}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @staticmethod
    def _headers() -> List[str]:
        return [
            "Дата папки",
            "Имя архива",
            "Статус",
            "Алгоритм",
            "Эталонный хеш",
            "Фактический хеш",
            "Размер (МБ)",
            "Время (мс)",
            "Комментарий",
            "Время проверки",
        ]

    @classmethod
    def export_csv(cls, results: List[VerificationResult], output_path: str) -> None:
        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(cls._headers())
            for item in results:
                writer.writerow([
                    item.date_str,
                    item.archive_name,
                    item.status.value,
                    item.algorithm,
                    item.expected_hash,
                    item.actual_hash,
                    item.file_size_mb,
                    item.elapsed_ms,
                    item.details,
                    item.checked_at,
                ])

    @staticmethod
    def export_json(results: List[VerificationResult], output_path: str) -> None:
        payload: List[Dict] = []
        for item in results:
            row = asdict(item)
            row["status"] = item.status.value
            row["is_success"] = item.is_success
            payload.append(row)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    @classmethod
    def export_xlsx(cls, results: List[VerificationResult], output_path: str) -> None:
        wb = Workbook()
        ws = wb.active
        ws.title = "Отчёт проверки"

        headers = cls._headers()
        ws.append(headers)

        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        thin_side = Side(style="thin", color="CBD5E1")
        cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = cell_border
        ws.row_dimensions[1].height = 26

        fill_ok = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
        fill_err = PatternFill(start_color="FEF2F2", end_color="FEF2F2", fill_type="solid")
        fill_warn = PatternFill(start_color="FFFBEB", end_color="FFFBEB", fill_type="solid")

        for row_idx, item in enumerate(results, start=2):
            row_values = [
                item.date_str,
                item.archive_name,
                item.status.value,
                item.algorithm,
                item.expected_hash,
                item.actual_hash,
                item.file_size_mb,
                item.elapsed_ms,
                item.details,
                item.checked_at,
            ]
            ws.append(row_values)

            if item.status == CheckStatus.OK:
                row_fill = fill_ok
            elif item.status == CheckStatus.HASH_MISMATCH:
                row_fill = fill_err
            else:
                row_fill = fill_warn

            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.fill = row_fill
                cell.border = cell_border
                cell.font = Font(name="Calibri", size=10)
                if col_idx in (1, 2, 4, 10):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx in (7, 8):
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        # Автоподбор ширины столбцов (с ограничением для длинных SHA-512 хешей)
        for col_idx in range(1, len(headers) + 1):
            col_letter = get_column_letter(col_idx)
            max_len = max(
                len(str(ws.cell(row=r, column=col_idx).value or ""))
                for r in range(1, len(results) + 2)
            )
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 13), 42)

        ws.freeze_panes = "A2"
        wb.save(output_path)