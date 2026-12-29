import calendar
import os
import re
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional, Set

from models import CheckStatus, VerificationResult
from reporter import ReportExporter
from sandbox import SandboxGenerator
from scanner import BackupScanner


MONTHS_RU = [
    (1, "Январь"),
    (2, "Февраль"),
    (3, "Март"),
    (4, "Апрель"),
    (5, "Май"),
    (6, "Июнь"),
    (7, "Июль"),
    (8, "Август"),
    (9, "Сентябрь"),
    (10, "Октябрь"),
    (11, "Ноябрь"),
    (12, "Декабрь"),
]


class IntegrityCheckerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Контроль целостности резервных архивов")
        self.geometry("1040x660")
        self.minsize(920, 580)
        self.configure(bg="#F4F6F9")

        self.scanner = BackupScanner()
        self.current_results: List[VerificationResult] = []

        self._setup_styles()
        self._init_default_values()
        self._build_ui()

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background="#F4F6F9")
        style.configure("Card.TFrame", background="#FFFFFF", relief="flat")
        style.configure("TLabel", background="#F4F6F9", foreground="#1E293B", font=("Segoe UI", 10))
        style.configure("Card.TLabel", background="#FFFFFF", foreground="#1E293B", font=("Segoe UI", 10))
        style.configure("Header.TLabel", background="#F4F6F9", foreground="#0F172A", font=("Segoe UI", 15, "bold"))
        style.configure("SubHeader.TLabel", background="#FFFFFF", foreground="#334155", font=("Segoe UI", 10, "bold"))

        style.configure(
            "Primary.TButton",
            font=("Segoe UI", 10, "bold"),
            foreground="#FFFFFF",
            background="#2563EB",
            padding=(14, 7),
        )
        style.map("Primary.TButton", background=[("active", "#1D4ED8"), ("disabled", "#94A3B8")])

        style.configure("Secondary.TButton", font=("Segoe UI", 10), padding=(10, 6))

        style.configure(
            "Treeview",
            background="#FFFFFF",
            foreground="#1E293B",
            fieldbackground="#FFFFFF",
            rowheight=28,
            font=("Segoe UI", 9),
        )
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#E2E8F0", foreground="#0F172A")

    def _init_default_values(self):
        self.root_dir_var = tk.StringVar(value=ReportExporter.load_last_directory())

        now = datetime.now()
        if now.month == 1:
            default_month, default_year = 12, now.year - 1
        else:
            default_month, default_year = now.month - 1, now.year

        self.mode_var = tk.StringVar(value="month")
        self.month_var = tk.StringVar(value=dict(MONTHS_RU)[default_month])
        self.year_var = tk.StringVar(value=str(default_year))
        self.specific_days_var = tk.StringVar(value="")
        self.status_text_var = tk.StringVar(value="Выберите папку с архивами и нажмите «Начать проверку».")

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill=tk.BOTH, expand=True)

        header_frame = ttk.Frame(container)
        header_frame.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(header_frame, text="Система контроля целостности резервных архивов", style="Header.TLabel").pack(
            side=tk.LEFT
        )

        settings_card = ttk.Frame(container, style="Card.TFrame", padding=14)
        settings_card.pack(fill=tk.X, pady=(0, 12))

        dir_row = ttk.Frame(settings_card, style="Card.TFrame")
        dir_row.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(dir_row, text="Папка с архивами:", style="SubHeader.TLabel", width=18).pack(side=tk.LEFT)
        dir_entry = ttk.Entry(dir_row, textvariable=self.root_dir_var, font=("Segoe UI", 10))
        dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        ttk.Button(dir_row, text="Обзор...", style="Secondary.TButton", command=self._choose_directory).pack(
            side=tk.LEFT
        )

        period_row = ttk.Frame(settings_card, style="Card.TFrame")
        period_row.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(period_row, text="Период проверки:", style="SubHeader.TLabel", width=18).pack(side=tk.LEFT)

        rb_month = tk.Radiobutton(
            period_row,
            text="За месяц:",
            variable=self.mode_var,
            value="month",
            bg="#FFFFFF",
            font=("Segoe UI", 10),
            command=self._toggle_mode_widgets,
        )
        rb_month.pack(side=tk.LEFT, padx=(0, 4))

        self.month_combo = ttk.Combobox(
            period_row,
            textvariable=self.month_var,
            values=[name for _, name in MONTHS_RU],
            state="readonly",
            width=13,
            font=("Segoe UI", 10),
        )
        self.month_combo.pack(side=tk.LEFT, padx=(0, 6))

        self.year_spin = ttk.Spinbox(
            period_row, from_=2000, to=2100, textvariable=self.year_var, width=6, font=("Segoe UI", 10)
        )
        self.year_spin.pack(side=tk.LEFT, padx=(0, 20))

        rb_days = tk.Radiobutton(
            period_row,
            text="Отдельные даты (ДДММГГГГ или числа месяца):",
            variable=self.mode_var,
            value="days",
            bg="#FFFFFF",
            font=("Segoe UI", 10),
            command=self._toggle_mode_widgets,
        )
        rb_days.pack(side=tk.LEFT, padx=(0, 6))

        self.days_entry = ttk.Entry(period_row, textvariable=self.specific_days_var, width=24, font=("Segoe UI", 10))
        self.days_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        actions_row = ttk.Frame(settings_card, style="Card.TFrame")
        actions_row.pack(fill=tk.X)

        self.run_btn = ttk.Button(
            actions_row, text="▶ Начать проверку", style="Primary.TButton", command=self._start_verification
        )
        self.run_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.export_csv_btn = ttk.Button(
            actions_row, text="Сохранить отчёт (CSV)", style="Secondary.TButton", command=self._export_csv, state=tk.DISABLED
        )
        self.export_csv_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.export_json_btn = ttk.Button(
            actions_row,
            text="Сохранить отчёт (JSON)",
            style="Secondary.TButton",
            command=self._export_json,
            state=tk.DISABLED,
        )
        self.export_json_btn.pack(side=tk.LEFT)

        self.export_xlsx_btn = ttk.Button(
         actions_row,
         text="Сохранить отчёт (Excel)",
         style="Secondary.TButton",
         command=self._export_xlsx,
         state=tk.DISABLED,
        )
        self.export_xlsx_btn.pack(side=tk.LEFT, padx=(8, 0))


        ttk.Button(
            actions_row,
            text="🧪 Песочница (тестовый стенд)",
            style="Secondary.TButton",
            command=self._generate_sandbox,
        ).pack(side=tk.RIGHT)

        progress_frame = ttk.Frame(container)
        progress_frame.pack(fill=tk.X, pady=(0, 8))

        self.progress_bar = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress_bar.pack(fill=tk.X, pady=(0, 4))

        ttk.Label(progress_frame, textvariable=self.status_text_var).pack(side=tk.LEFT)

        table_card = ttk.Frame(container, style="Card.TFrame", padding=8)
        table_card.pack(fill=tk.BOTH, expand=True)

        columns = ("date", "archive", "status", "algo", "size", "time", "details")
        self.tree = ttk.Treeview(table_card, columns=columns, show="headings", selectmode="browse")

        self.tree.heading("date", text="Дата папки")
        self.tree.heading("archive", text="Архив")
        self.tree.heading("status", text="Статус проверки")
        self.tree.heading("algo", text="Алгоритм")
        self.tree.heading("size", text="Размер (МБ)")
        self.tree.heading("time", text="Время (мс)")
        self.tree.heading("details", text="Примечание")

        self.tree.column("date", width=95, anchor=tk.CENTER)
        self.tree.column("archive", width=115, anchor=tk.CENTER)
        self.tree.column("status", width=210, anchor=tk.W)
        self.tree.column("algo", width=85, anchor=tk.CENTER)
        self.tree.column("size", width=90, anchor=tk.E)
        self.tree.column("time", width=85, anchor=tk.E)
        self.tree.column("details", width=310, anchor=tk.W)

        self.tree.tag_configure("ok", background="#ECFDF5", foreground="#065F46")
        self.tree.tag_configure("error", background="#FEF2F2", foreground="#991B1B")
        self.tree.tag_configure("warn", background="#FFFBEB", foreground="#92400E")

        scrollbar = ttk.Scrollbar(table_card, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", self._show_row_details)
        self._toggle_mode_widgets()

    def _toggle_mode_widgets(self):
        if self.mode_var.get() == "month":
            self.month_combo.configure(state="readonly")
            self.year_spin.configure(state="normal")
            self.days_entry.configure(state="disabled")
        else:
            self.month_combo.configure(state="readonly")
            self.year_spin.configure(state="normal")
            self.days_entry.configure(state="normal")

    def _choose_directory(self):
        selected = filedialog.askdirectory(title="Выберите корневую папку с архивами")
        if selected:
            self.root_dir_var.set(selected)
            ReportExporter.save_last_directory(selected)

    def _get_selected_month_num(self) -> int:
        name_to_num = {name: num for num, name in MONTHS_RU}
        return name_to_num.get(self.month_var.get(), 1)

    def _parse_specific_dates(self, raw_text: str, month: int, year: int) -> Set[str]:
        tokens = [t.strip() for t in re.split(r"[,;\s]+", raw_text.strip()) if t.strip()]
        if not tokens:
            raise ValueError("Укажите хотя бы одну дату или число месяца (например: 05122026 или 5, 12).")

        max_day = calendar.monthrange(year, month)[1]
        result_dates: Set[str] = set()

        for token in tokens:
            digits_only = re.sub(r"\D", "", token)
            if len(digits_only) == 8:
                result_dates.add(digits_only)
            elif len(digits_only) in (1, 2):
                day_num = int(digits_only)
                if not (1 <= day_num <= max_day):
                    raise ValueError(f"Некорректное число месяца: {token}")
                result_dates.add(f"{day_num:02d}{month:02d}{year}")
            else:
                raise ValueError(f"Не распознан формат даты: '{token}'. Используйте ДДММГГГГ или число дня.")

        return result_dates

    def _start_verification(self):
        root_dir = self.root_dir_var.get().strip()
        if not root_dir or not os.path.isdir(root_dir):
            messagebox.showwarning("Папка не выбрана", "Укажите существующую директорию с архивами.")
            return

        ReportExporter.save_last_directory(root_dir)

        try:
            year = int(self.year_var.get())
            month = self._get_selected_month_num()
            specific_dates: Optional[Set[str]] = None

            if self.mode_var.get() == "days":
                specific_dates = self._parse_specific_dates(self.specific_days_var.get(), month, year)
                tasks = self.scanner.collect_tasks(root_dir, specific_dates=specific_dates)
            else:
                tasks = self.scanner.collect_tasks(root_dir, month=month, year=year)
        except ValueError as exc:
            messagebox.showerror("Ошибка параметров", str(exc))
            return

        if not tasks:
            messagebox.showinfo("Архивы не найдены", "По заданным критериям не найдено ни одной папки формата ДДММГГГГ.")
            return

        self.tree.delete(*self.tree.get_children())
        self.current_results.clear()
        self.run_btn.configure(state=tk.DISABLED)
        self.export_csv_btn.configure(state=tk.DISABLED)
        self.export_json_btn.configure(state=tk.DISABLED)
        self.export_xlsx_btn.configure(state=tk.DISABLED)
        self.progress_bar["value"] = 0
        self.progress_bar["maximum"] = len(tasks)

        threading.Thread(target=self._run_worker, args=(tasks,), daemon=True).start()

    def _run_worker(self, tasks):
        def on_progress(idx: int, total: int, date_str: str):
            self.after(0, lambda: self._update_progress(idx, total, date_str))

        results = self.scanner.verify_tasks(tasks, progress_callback=on_progress)
        self.after(0, lambda: self._finish_verification(results))

    def _update_progress(self, idx: int, total: int, date_str: str):
        self.progress_bar["value"] = idx
        self.status_text_var.set(f"Проверка {idx} из {total}: папка {date_str}...")
    def _finish_verification(self, results: List[VerificationResult]):
        self.current_results = results
        ok_count = sum(1 for r in results if r.is_success)
        err_count = len(results) - ok_count

        for res in results:
            if res.status == CheckStatus.OK:
                tag = "ok"
                prefix = "✅ "
            elif res.status == CheckStatus.HASH_MISMATCH:
                tag = "error"
                prefix = "❌ "
            else:
                tag = "warn"
                prefix = "⚠️ "

            self.tree.insert(
                "",
                tk.END,
                values=(
                    res.date_str,
                    res.archive_name,
                    prefix + res.status.value,
                    res.algorithm,
                    f"{res.file_size_mb:.2f}",
                    f"{res.elapsed_ms:.1f}",
                    res.details,
                ),
                tags=(tag,),
            )

        self.status_text_var.set(
            f"Готово! Проверено архивов: {len(results)} | Успешно: {ok_count} | С ошибками/расхождениями: {err_count}"
        )
        self.run_btn.configure(state=tk.NORMAL)
        if results:
            self.export_csv_btn.configure(state=tk.NORMAL)
            self.export_json_btn.configure(state=tk.NORMAL)
            self.export_xlsx_btn.configure(state=tk.NORMAL)


    def _show_row_details(self, _event):
        selected = self.tree.selection()
        if not selected:
            return
        idx = self.tree.index(selected[0])
        if 0 <= idx < len(self.current_results):
            res = self.current_results[idx]
            info = (
                f"Дата папки: {res.date_str}\n"
                f"Архив: {res.archive_name}\n"
                f"Статус: {res.status.value}\n"
                f"Алгоритм: {res.algorithm}\n"
                f"Размер: {res.file_size_mb} МБ\n"
                f"Эталонный хеш:\n{res.expected_hash}\n\n"
                f"Фактический хеш:\n{res.actual_hash}\n\n"
                f"Примечание: {res.details}"
            )
            messagebox.showinfo(f"Детали проверки — {res.date_str}", info)

    def _generate_sandbox(self):
        base_dir = self.root_dir_var.get().strip() or os.getcwd()
        if not os.path.isdir(base_dir):
            base_dir = os.getcwd()

        month = self._get_selected_month_num()
        year = int(self.year_var.get())
        demo_path, broken_date = SandboxGenerator.create_demo_environment(base_dir, month, year, algorithm="sha256")

        self.root_dir_var.set(demo_path)
        ReportExporter.save_last_directory(demo_path)
        messagebox.showinfo(
            "Тестовый стенд создан",
            f"Создана демонстрационная папка:\n{demo_path}\n\n"
            f"Сгенерировано 5 архивов (SHA-256). В архиве за {broken_date} специально повреждён байт.\n"
            f"Нажмите «Начать проверку», чтобы увидеть работу программы.",
        )

    def _export_csv(self):
        if not self.current_results:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV файлы", "*.csv")],
            initialfile=f"otchet_proverki_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
        )
        if path:
            ReportExporter.export_csv(self.current_results, path)
            messagebox.showinfo("Экспорт завершён", f"Отчёт сохранён:\n{path}")

    def _export_json(self):
        if not self.current_results:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON файлы", "*.json")],
            initialfile=f"otchet_proverki_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
        )
        if path:
            ReportExporter.export_json(self.current_results, path)
            messagebox.showinfo("Экспорт завершён", f"Отчёт сохранён:\n{path}")

    def _export_xlsx(self):
        if not self.current_results:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Файлы Excel", "*.xlsx")],
            initialfile=f"otchet_proverki_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        )
        if path:
            ReportExporter.export_xlsx(self.current_results, path)
            messagebox.showinfo("Экспорт завершён", f"Отчёт Excel сохранён:\n{path}")
        


if __name__ == "__main__":
    app = IntegrityCheckerApp()
    app.mainloop()
