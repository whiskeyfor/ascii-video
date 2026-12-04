#!/usr/bin/env python3
"""Точка входа без установки пакета:  python run.py clip.mp4 --charset matrix

Дублирует `python -m asciivideo` — удобно, когда репозиторий просто склонирован
и хочется запустить сразу, не заходя в пакет.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from asciivideo.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
