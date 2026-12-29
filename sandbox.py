import hashlib
import os
import random
import zipfile
from typing import Tuple


class SandboxGenerator:
    """
    Генератор тестовой среды («Песочница»).
    Создаёт структуру папок бухгалтера за выбранный месяц с архивами,
    имитирующими документы и изображения, и намеренно вносит дефект в один архив.
    """

    @staticmethod
    def create_demo_environment(
        base_dir: str, month: int, year: int, algorithm: str = "sha256"
    ) -> Tuple[str, str]:
        """
        Создаёт папку Demo_Backups внутри base_dir и наполняет её 5 датами.
        Возвращает: (путь_к_папке_стенда, дата_повреждённого_архива).
        """
        sandbox_root = os.path.join(base_dir, f"Demo_Backups_{month:02d}_{year}")
        os.makedirs(sandbox_root, exist_ok=True)

        days = [1, 5, 12, 18, 25]
        corrupted_day_str = f"{days[2]:02d}{month:02d}{year}"  # 12-е число сделаем «битым»

        for day in days:
            date_str = f"{day:02d}{month:02d}{year}"
            day_folder = os.path.join(sandbox_root, date_str)
            os.makedirs(day_folder, exist_ok=True)

            zip_name = f"{date_str}.zip"
            zip_path = os.path.join(day_folder, zip_name)
            info_path = os.path.join(day_folder, "info.txt")

            # Создаём ZIP-архив с имитацией бухгалтерских документов и сканов
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(
                    f"otchet_{date_str}.txt",
                    f"Бухгалтерская сводка за {day:02d}.{month:02d}.{year}\nСумма операций: {random.randint(10000, 999999)} руб.",
                )
                # Имитация бинарного изображения (скан накладной)
                fake_image_bytes = os.urandom(4096)
                zf.writestr(f"scan_nakladnaya_{day}.png", fake_image_bytes)

            # Считаем эталонный хеш
            hasher = hashlib.new(algorithm.lower())
            with open(zip_path, "rb") as f:
                hasher.update(f.read())
            valid_hash = hasher.hexdigest()

            # Записываем info.txt строго в формате программы бухгалтера
            with open(info_path, "w", encoding="utf-8") as f:
                f.write(f"Название: {zip_name}\n")
                f.write(f"Хеш-функция: {valid_hash}\n")
                f.write("Сформировано автоматически модулем резервного копирования\n")

            # Для 12-го числа имитируем повреждение/подмену файла после создания info.txt
            if date_str == corrupted_day_str:
                with open(zip_path, "ab") as f:
                    f.write(b"\x00CORRUPTED_BYTE")

        return sandbox_root, corrupted_day_str