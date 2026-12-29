import hashlib
import os
import zipfile

BASE_DIR = os.path.join(os.getcwd(), "Test_Stend_12_2026")
os.makedirs(BASE_DIR, exist_ok=True)

# Сценарий проверки:
# 01122026 — SHA256 (первый файл -> программа подберёт SHA256 и запомнит его)
# 02122026 — SHA256 (сработает мгновенно из кэша приоритетного алгоритма)
# 03122026 — SHA256 (тоже мгновенно из кэша)
# 04122026 — MD5    (смена алгоритма -> программа переберёт и переключится на MD5)
# 05122026 — SHA1   (снова смена -> переключится на SHA1)
# 06122026 — SHA512 (переключится на SHA512)
# 07122026 — BLAKE2b (переключится на BLAKE2b)
# 08122026 — SHA256, но архив испорчен (проверка отлова подмены байта)

SCENARIOS = [
    ("01122026", "sha256", False),
    ("02122026", "sha256", False),
    ("03122026", "sha256", False),
    ("04122026", "md5", False),
    ("05122026", "sha1", False),
    ("06122026", "sha512", False),
    ("07122026", "blake2b", False),
    ("08122026", "sha256", True),
]

for date_str, algo, corrupt in SCENARIOS:
    folder = os.path.join(BASE_DIR, date_str)
    os.makedirs(folder, exist_ok=True)

    zip_name = f"{date_str}.zip"
    zip_path = os.path.join(folder, zip_name)
    info_path = os.path.join(folder, "info.txt")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"buh_otchet_{date_str}.txt", f"Данные бухгалтерии за {date_str}\n".encode("utf-8"))
        zf.writestr(f"scan_{date_str}.jpg", os.urandom(2048))

    h = hashlib.new(algo)
    with open(zip_path, "rb") as f:
        h.update(f.read())
    digest = h.hexdigest()

    with open(info_path, "w", encoding="utf-8") as f:
        f.write(f"Название: {zip_name}\n")
        f.write(f"Хеш-функция: {digest}\n")

    if corrupt:
        with open(zip_path, "ab") as f:
            f.write(b"HACKED")

print(f"Готово! Папка создана: {BASE_DIR}")
