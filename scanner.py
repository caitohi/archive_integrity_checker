import os
import re
import time
from typing import Callable, List, Optional, Set

from hasher import HashEngine
from models import ArchiveTask, CheckStatus, VerificationResult
from parser import InfoParser


class BackupScanner:
    """Сканирует корневую директорию с папками вида ДДММГГГГ и выполняет проверку."""

    DATE_FOLDER_PATTERN = re.compile(r"^(\d{2})(\d{2})(\d{4})$")

    def __init__(self, hash_engine: Optional[HashEngine] = None):
        self.hash_engine = hash_engine or HashEngine()

    def collect_tasks(
        self,
        root_dir: str,
        month: Optional[int] = None,
        year: Optional[int] = None,
        specific_dates: Optional[Set[str]] = None,
    ) -> List[ArchiveTask]:
        """
        Собирает список задач на проверку.
        Либо по (month, year), либо по множеству конкретных дат specific_dates (формат ДДММГГГГ).
        """
        if not os.path.isdir(root_dir):
            raise FileNotFoundError(f"Директория не существует: {root_dir}")

        tasks: List[ArchiveTask] = []

        for entry in os.scandir(root_dir):
            if not entry.is_dir():
                continue

            match = self.DATE_FOLDER_PATTERN.match(entry.name)
            if not match:
                continue

            day_s, month_s, year_s = match.groups()
            date_str = entry.name

            if specific_dates is not None:
                if date_str not in specific_dates:
                    continue
            else:
                if month is not None and int(month_s) != month:
                    continue
                if year is not None and int(year_s) != year:
                    continue

            archive_path = os.path.join(entry.path, f"{date_str}.zip")
            info_path = os.path.join(entry.path, "info.txt")
            tasks.append(
                ArchiveTask(
                    date_str=date_str,
                    folder_path=entry.path,
                    archive_path=archive_path,
                    info_path=info_path,
                )
            )

        # Сортируем хронологически: ГГГГ-ММ-ДД
        tasks.sort(key=lambda t: (t.date_str[4:8], t.date_str[2:4], t.date_str[0:2]))
        return tasks

    def verify_tasks(
        self,
        tasks: List[ArchiveTask],
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> List[VerificationResult]:
        """Последовательно проверяет список задач с уведомлением прогресса."""
        self.hash_engine.reset_cache()
        results: List[VerificationResult] = []
        total = len(tasks)

        for index, task in enumerate(tasks, start=1):
            if progress_callback:
                progress_callback(index, total, task.date_str)
            result = self.verify_single(task)
            results.append(result)

        return results

    def verify_single(self, task: ArchiveTask) -> VerificationResult:
        start_time = time.perf_counter()
        expected_zip_name = f"{task.date_str}.zip"

        if not os.path.isfile(task.archive_path):
            return VerificationResult(
                date_str=task.date_str,
                archive_name=expected_zip_name,
                status=CheckStatus.MISSING_ARCHIVE,
                details=f"Ожидался файл {expected_zip_name}",
            )

        file_size_mb = round(os.path.getsize(task.archive_path) / (1024 * 1024), 2)

        if not os.path.isfile(task.info_path):
            return VerificationResult(
                date_str=task.date_str,
                archive_name=expected_zip_name,
                status=CheckStatus.MISSING_INFO,
                file_size_mb=file_size_mb,
                details="Не найден сопроводительный файл info.txt",
            )

        try:
            parsed = InfoParser.parse_file(task.info_path)
        except Exception as exc:
            return VerificationResult(
                date_str=task.date_str,
                archive_name=expected_zip_name,
                status=CheckStatus.INVALID_INFO,
                file_size_mb=file_size_mb,
                details=str(exc),
            )

        if parsed.archive_name.lower() != expected_zip_name.lower():
            return VerificationResult(
                date_str=task.date_str,
                archive_name=expected_zip_name,
                status=CheckStatus.NAME_MISMATCH,
                expected_hash=parsed.expected_hash,
                file_size_mb=file_size_mb,
                details=f"В info.txt указано '{parsed.archive_name}' вместо '{expected_zip_name}'",
            )

        try:
            is_valid, algo, actual_hash = self.hash_engine.verify_with_autodetect(
                task.archive_path, parsed.expected_hash
            )
        except Exception as exc:
            return VerificationResult(
                date_str=task.date_str,
                archive_name=expected_zip_name,
                status=CheckStatus.READ_ERROR,
                expected_hash=parsed.expected_hash,
                file_size_mb=file_size_mb,
                details=f"Ошибка при расчёте хеша: {exc}",
            )

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        status = CheckStatus.OK if is_valid else CheckStatus.HASH_MISMATCH
        details = "Хеш-сумма совпадает с эталоном" if is_valid else "Внимание: содержимое архива изменено или повреждено!"

        return VerificationResult(
            date_str=task.date_str,
            archive_name=expected_zip_name,
            status=status,
            algorithm=algo,
            expected_hash=parsed.expected_hash,
            actual_hash=actual_hash,
            file_size_mb=file_size_mb,
            elapsed_ms=elapsed_ms,
            details=details,
        )