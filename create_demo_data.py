import hashlib
import os
import random
import zipfile

ROOT_FOLDER = os.path.join(os.getcwd(), "Архивы_Бухгалтерии")
os.makedirs(ROOT_FOLDER, exist_ok=True)

# Полный набор сценариев за Ноябрь 2026 (предыдущий месяц)
SCENARIOS = [
    # 1-3 ноября: SHA-256 (автоподбор и работа из кэша)
    ("01112026", "sha256", "ok"),
    ("02112026", "sha256", "ok"),
    ("03112026", "sha256", "ok"),

    # 4-7 ноября: смена алгоритмов (MD5, SHA-1, SHA-512, BLAKE2b)
    ("04112026", "md5", "ok"),
    ("05112026", "sha1", "ok"),
    ("06112026", "sha512", "ok"),
    ("07112026", "blake2b", "ok"),

    # 8-10 ноября: обработка ошибок (битый архив, неверное имя, нет info.txt)
    ("08112026", "sha256", "corrupt_zip"),
    ("09112026", "sha256", "wrong_name"),
    ("10112026", "sha256", "no_info"),
]

for date_str, algo, mode in SCENARIOS:
    day_dir = os.path.join(ROOT_FOLDER, date_str)
    os.makedirs(day_dir, exist_ok=True)

    zip_name = f"{date_str}.zip"
    zip_path = os.path.join(day_dir, zip_name)
    info_path = os.path.join(day_dir, "info.txt")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            f"reestr_{date_str}.txt",
            f"Реестр платёжных поручений за {date_str}\nИтого: {random.randint(50000, 950000)} руб.\n".encode("utf-8"),
        )
        # Добавляем реалистичный размер сканов (1.5 - 4 МБ)
        zf.writestr(f"akt_sverki_{date_str}.png", os.urandom(random.randint(1500, 4000) * 1024))

    h = hashlib.new(algo)
    with open(zip_path, "rb") as f:
        h.update(f.read())
    digest = h.hexdigest()

    if mode != "no_info":
        recorded_name = "99992026.zip" if mode == "wrong_name" else zip_name
        with open(info_path, "w", encoding="utf-8") as f:
            f.write(f"Название: {recorded_name}\n")
            f.write(f"Хеш-функция: {digest}\n")

    if mode == "corrupt_zip":
        with open(zip_path, "ab") as f:
            f.write(b"\x00MODIFIED_BYTE")

print(f"Готово! Создано {len(SCENARIOS)} папок за Ноябрь 2026 в:\n{ROOT_FOLDER}")