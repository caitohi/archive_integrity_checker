#юнит-тесты и интеграционные тесты

import cProfile
import hashlib
import io
import os
import pstats
import shutil
import tempfile
import time
import unittest
import zipfile

from hasher import HashEngine
from models import ArchiveTask, CheckStatus
from parser import InfoParser
from scanner import BackupScanner


class TestArchiveIntegritySystem(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="qa_test_")
        self.engine = HashEngine(chunk_size=65536)
        self.scanner = BackupScanner(self.engine)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # --- 1. Тесты парсера info.txt (Белый и Чёрный ящик) ---
    def test_parser_valid_utf8_and_cp1251(self):
        p1 = os.path.join(self.temp_dir, "info_utf.txt")
        with open(p1, "w", encoding="utf-8") as f:
            f.write("Название: 01122026.zip\nХеш-функция: A1B2C3D4E5F6\n")
        res1 = InfoParser.parse_file(p1)
        self.assertEqual(res1.archive_name, "01122026.zip")
        self.assertEqual(res1.expected_hash, "a1b2c3d4e5f6")

        p2 = os.path.join(self.temp_dir, "info_win.txt")
        with open(p2, "w", encoding="cp1251") as f:
            f.write("название : 02122026.zip\nхеш-функция : 1234567890abcdef\n")
        res2 = InfoParser.parse_file(p2)
        self.assertEqual(res2.archive_name, "02122026.zip")

    def test_parser_invalid_structure_and_missing(self):
        with self.assertRaises(FileNotFoundError):
            InfoParser.parse_file(os.path.join(self.temp_dir, "no_file.txt"))

        bad_p = os.path.join(self.temp_dir, "bad.txt")
        with open(bad_p, "w", encoding="utf-8") as f:
            f.write("Просто текст без нужных полей\n")
        with self.assertRaises(ValueError):
            InfoParser.parse_file(bad_p)

    # --- 2. Тесты движка хеширования (Автоподбор + Кэш + Fallback) ---
    def test_hash_autodetect_and_algorithm_switch(self):
        f1 = os.path.join(self.temp_dir, "a.bin")
        f2 = os.path.join(self.temp_dir, "b.bin")
        with open(f1, "wb") as f:
            f.write(b"data_1")
        with open(f2, "wb") as f:
            f.write(b"data_2")

        h_sha256 = hashlib.sha256(b"data_1").hexdigest()
        h_md5 = hashlib.md5(b"data_2").hexdigest()

        # Первый файл -> подбирает SHA256 и запоминает
        ok1, algo1, _ = self.engine.verify_with_autodetect(f1, h_sha256)
        self.assertTrue(ok1)
        self.assertEqual(algo1, "SHA256")
        self.assertEqual(self.engine.preferred_algorithm, "sha256")

        # Второй файл -> другой алгоритм MD5, срабатывает fallback и переключение
        ok2, algo2, _ = self.engine.verify_with_autodetect(f2, h_md5)
        self.assertTrue(ok2)
        self.assertEqual(algo2, "MD5")
        self.assertEqual(self.engine.preferred_algorithm, "md5")

    # --- 3. Граничные значения и интеграция (Scanner + Parser + HashEngine) ---
    def test_scanner_boundary_dates_and_errors(self):
        # Создаём корректную папку 01122026 и папку с несовпадением имени 02122026
        for d, wrong_name, missing_info in [
            ("01122026", False, False),
            ("02122026", True, False),
            ("03122026", False, True),
        ]:
            sub = os.path.join(self.temp_dir, d)
            os.makedirs(sub)
            zpath = os.path.join(sub, f"{d}.zip")
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("doc.txt", "test")
            digest = hashlib.sha256(open(zpath, "rb").read()).hexdigest()
            if not missing_info:
                with open(os.path.join(sub, "info.txt"), "w", encoding="utf-8") as f:
                    f.write(f"Название: {'other.zip' if wrong_name else d + '.zip'}\n")
                    f.write(f"Хеш-функция: {digest}\n")

        tasks = self.scanner.collect_tasks(self.temp_dir, month=12, year=2026)
        self.assertEqual(len(tasks), 3)
        results = self.scanner.verify_tasks(tasks)
        self.assertEqual(results[0].status, CheckStatus.OK)
        self.assertEqual(results[1].status, CheckStatus.NAME_MISMATCH)
        self.assertEqual(results[2].status, CheckStatus.MISSING_INFO)

# замер оптимизации и cProfile

def run_benchmark_and_profile():
    print("\n" + "=" * 65)
    print("ПРОФИЛИРОВАНИЕ И ЗАМЕР ОПТИМИЗАЦИИ КЛЮЧЕВОГО СЦЕНАРИЯ")
    print("=" * 65)

    temp_dir = tempfile.mkdtemp(prefix="bench_")
    try:
        # Создаём 10 тестовых архивов по 5 МБ (итого 50 МБ) с алгоритмом BLAKE2b
        # (он стоит последним в списке, чтобы показать эффект кэширования алгоритма)
        tasks = []
        for i in range(1, 11):
            date_str = f"{i:02d}122026"
            sub = os.path.join(temp_dir, date_str)
            os.makedirs(sub)
            zpath = os.path.join(sub, f"{date_str}.zip")
            with open(zpath, "wb") as f:
                f.write(os.urandom(5 * 1024 * 1024))
            digest = hashlib.blake2b(open(zpath, "rb").read()).hexdigest()
            ipath = os.path.join(sub, "info.txt")
            with open(ipath, "w", encoding="utf-8") as f:
                f.write(f"Название: {date_str}.zip\nХеш-функция: {digest}\n")
            tasks.append(ArchiveTask(date_str, sub, zpath, ipath))

        # 1. BASELINE (до оптимизации): мелкий буфер 4 КБ + сброс кэша алгоритма на каждом файле
        engine_slow = HashEngine(chunk_size=4096)
        t0 = time.perf_counter()
        for task in tasks:
            engine_slow.reset_cache()
            parsed = InfoParser.parse_file(task.info_path)
            engine_slow.verify_with_autodetect(task.archive_path, parsed.expected_hash)
        baseline_ms = (time.perf_counter() - t0) * 1000

        # 2. OPTIMIZED (после оптимизации): буфер 1 МБ + фильтрация по длине + запоминание алгоритма
        pr = cProfile.Profile()
        scanner_fast = BackupScanner(HashEngine(chunk_size=1024 * 1024))
        t1 = time.perf_counter()
        pr.enable()
        scanner_fast.verify_tasks(tasks)
        pr.disable()
        optimized_ms = (time.perf_counter() - t1) * 1000

        speedup_pct = ((baseline_ms - optimized_ms) / baseline_ms) * 100

        print(f"Объём тестовой выборки: 10 архивов по 5 МБ (всего 50 МБ)")
        print(f"Время ДО оптимизации (буфер 4 КБ, без кэша алгоритма):   {baseline_ms:.2f} мс")
        print(f"Время ПОСЛЕ оптимизации (буфер 1 МБ + кэш алгоритма):   {optimized_ms:.2f} мс")
        print(f"Ускорение выполнения:                                   {speedup_pct:.1f}%\n")

        s = io.StringIO()
        ps = pstats.Stats(pr, stream=s).sort_stats("tottime")
        ps.print_stats(6)
        print("Топ функций по cProfile (после оптимизации):")
        print(s.getvalue())
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestArchiveIntegritySystem)
    runner = unittest.TextTestRunner(verbosity=2)
    runner.run(suite)
    run_benchmark_and_profile()