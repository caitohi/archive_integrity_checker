import hashlib
from typing import List, Optional, Tuple


class HashEngine:
    """
    Вычисляет криптографические хеши файлов потоково (чанками).
    Поддерживает автоопределение алгоритма на первом файле с запоминанием
    и резервный перебор при несовпадении.
    """

    SUPPORTED_ALGORITHMS: List[str] = [
        "sha256",
        "md5",
        "sha1",
        "sha512",
        "sha384",
        "blake2b",
        "blake2s",
    ]

    # Карта длины hex-строки для быстрой фильтрации кандидатов
    HEX_LENGTH_MAP = {
        32: ["md5"],
        40: ["sha1"],
        64: ["sha256", "blake2s"],
        96: ["sha384"],
        128: ["sha512", "blake2b"],
    }

    def __init__(self, chunk_size: int = 1024 * 1024):
        self.chunk_size = chunk_size
        self.preferred_algorithm: Optional[str] = None

    def reset_cache(self) -> None:
        self.preferred_algorithm = None

    def compute_hash(self, file_path: str, algorithm: str) -> str:
        algo_lower = algorithm.lower()
        if algo_lower not in self.SUPPORTED_ALGORITHMS:
            raise ValueError(f"Неподдерживаемый алгоритм: {algorithm}")

        hasher = hashlib.new(algo_lower)
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(self.chunk_size)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest().lower()

    def verify_with_autodetect(self, file_path: str, expected_hash: str) -> Tuple[bool, str, str]:
        """
        Проверяет файл по эталонному хешу.
        Возвращает: (совпало_ли, использованный_алгоритм, фактический_хеш).
        """
        target = expected_hash.strip().lower()
        candidates = self._build_candidate_order(len(target))

        # 1. Если алгоритм уже запомнен с прошлых файлов и подходит по длине — проверяем его первым
        if self.preferred_algorithm and self.preferred_algorithm in candidates:
            actual = self.compute_hash(file_path, self.preferred_algorithm)
            if actual == target:
                return True, self.preferred_algorithm.upper(), actual
            # Если не совпало, исключаем его из повторной проверки и пробуем остальные
            candidates = [a for a in candidates if a != self.preferred_algorithm]

        # 2. Перебор оставшихся алгоритмов-кандидатов
        first_actual = ""
        first_algo = candidates[0] if candidates else "UNKNOWN"

        for idx, algo in enumerate(candidates):
            actual = self.compute_hash(file_path, algo)
            if idx == 0:
                first_actual = actual
                first_algo = algo
            if actual == target:
                self.preferred_algorithm = algo  # Запоминаем найденный алгоритм для следующих файлов
                return True, algo.upper(), actual

        # 3. Если ничего не подошло — возвращаем результат по приоритетному алгоритму для отчёта
        if self.preferred_algorithm:
            fallback_actual = self.compute_hash(file_path, self.preferred_algorithm)
            return False, self.preferred_algorithm.upper(), fallback_actual

        return False, first_algo.upper(), first_actual

    def _build_candidate_order(self, hex_len: int) -> List[str]:
        """Формирует список алгоритмов: сначала подходящие по длине хеша, затем остальные."""
        by_len = self.HEX_LENGTH_MAP.get(hex_len, [])
        rest = [a for a in self.SUPPORTED_ALGORITHMS if a not in by_len]
        return by_len + rest