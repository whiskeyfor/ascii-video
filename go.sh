#!/usr/bin/env bash
# Одна команда: конвертировать видео в ASCII.
#   ./go.sh myvideo.mp4
# Если запустить без аргумента — конвертирует samples/doves.mp4 для проверки.
set -e
cd "$(dirname "$0")"

SRC="${1:-samples/doves.mp4}"

# 1. окружение
if [ ! -x ".venv/bin/python" ]; then
  echo "Первый запуск: создаю окружение и ставлю зависимости (2-4 минуты)..."
  python3 -m venv .venv
  ./.venv/bin/pip install --quiet --upgrade pip
  ./.venv/bin/pip install --quiet -r requirements.txt
  echo "Готово."
  echo
fi

# 2. проверка ffmpeg (один раз за запуск, молча)
./.venv/bin/python -m asciivideo --check-ffmpeg "$SRC" >/dev/null 2>&1 || true

# 3. конверт
mkdir -p output
OUT="output/$(basename "${SRC%.*}")_ascii.mp4"

./.venv/bin/python -m asciivideo "$SRC" \
  --charset blocks --cols 130 --width 1000 \
  --sharpen 0.35 --contrast 1.15 --brightness 1.06 \
  -o "$OUT"

echo
echo "=============================================="
echo "  Файл готов: $(pwd)/$OUT"
echo "=============================================="
