"""Однократная загрузка весов Qwen из официального публичного репозитория."""

import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

URL = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf"
HASH = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
MODEL = Path(__file__).resolve().parents[1] / ".venv" / "qwen.gguf"


def verify(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == HASH


def main():
    if not MODEL.parent.is_dir():
        sys.exit("Сначала создайте окружение .venv.")
    if not MODEL.exists():
        part = MODEL.with_suffix(".gguf.part")
        with (
            urllib.request.urlopen(URL, timeout=120) as source,
            part.open("wb") as target,
        ):
            shutil.copyfileobj(source, target)
        if not verify(part):
            sys.exit("SHA-256 не совпадает. Модель не установлена.")
        part.rename(MODEL)
    if not verify(MODEL):
        sys.exit("Установленный файл отличается от проверенного. Проверьте путь.")
    print("SHA-256 Qwen совпадает.")


if __name__ == "__main__":
    main()
