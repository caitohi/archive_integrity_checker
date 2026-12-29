from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class CheckStatus(Enum):
    OK = "Целостность подтверждена"
    HASH_MISMATCH = "Хеш не совпадает"
    NAME_MISMATCH = "Несоответствие имени в info.txt"
    MISSING_ARCHIVE = "Отсутствует ZIP-архив"
    MISSING_INFO = "Отсутствует info.txt"
    INVALID_INFO = "Некорректный формат info.txt"
    READ_ERROR = "Ошибка чтения файла"


@dataclass
class ArchiveTask:
    date_str: str          # Например: "01122026"
    folder_path: str       # Полный путь к папке даты
    archive_path: str      # Ожидаемый путь к 01122026.zip
    info_path: str         # Ожидаемый путь к info.txt


@dataclass
class VerificationResult:
    date_str: str
    archive_name: str
    status: CheckStatus
    algorithm: str = "-"
    expected_hash: str = "-"
    actual_hash: str = "-"
    file_size_mb: float = 0.0
    elapsed_ms: float = 0.0
    details: str = ""
    checked_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    @property
    def is_success(self) -> bool:
        return self.status == CheckStatus.OK