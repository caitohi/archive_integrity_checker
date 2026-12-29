import os
import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class ParsedInfo:
    archive_name: str
    expected_hash: str


class InfoParser:
    """Извлекает имя архива и эталонный хеш из сопроводительного файла info.txt."""

    NAME_PATTERN = re.compile(r"^\s*Название\s*:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
    HASH_PATTERN = re.compile(r"^\s*Хеш-функция\s*:\s*([0-9a-fA-F]+)\s*$", re.IGNORECASE | re.MULTILINE)

    @classmethod
    def parse_file(cls, info_path: str) -> ParsedInfo:
        if not os.path.isfile(info_path):
            raise FileNotFoundError(f"Файл не найден: {info_path}")

        content = cls._read_with_fallback_encoding(info_path)

        name_match = cls.NAME_PATTERN.search(content)
        hash_match = cls.HASH_PATTERN.search(content)

        if not name_match or not hash_match:
            raise ValueError("В info.txt не найдены обязательные поля 'Название:' или 'Хеш-функция:'")

        archive_name = name_match.group(1).strip()
        expected_hash = hash_match.group(1).strip().lower()

        if not archive_name or not expected_hash:
            raise ValueError("Поля 'Название' или 'Хеш-функция' пусты")

        return ParsedInfo(archive_name=archive_name, expected_hash=expected_hash)

    @staticmethod
    def _read_with_fallback_encoding(file_path: str) -> str:
        for encoding in ("utf-8-sig", "utf-8", "cp1251"):
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        raise UnicodeDecodeError("unknown", b"", 0, 1, "Не удалось определить кодировку info.txt")