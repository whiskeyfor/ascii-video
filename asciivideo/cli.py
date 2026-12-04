"""CLI: python -m asciivideo video.mp4 -o ascii.mp4

Примеры:
    # базовый конверт, цвет и музыка сохраняются
    python -m asciivideo clip.mp4

    # katakana, светлее, 100 символов в ширину, 30 fps
    python -m asciivideo clip.mp4 --charset matrix --cols 100 --fps 30 --gamma 1.4

    # светлая тема на белом фоне
    python -m asciivideo clip.mp4 --invert --background white

    # посмотреть в терминале (без записи видео)
    python -m asciivideo clip.mp4 --play --cols 100

    # пакетно: все видео в папке
    python -m asciivideo clips/ -o out/ --charset dense
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .charsets import charset_names
from .converter import convert, probe
from .ffmpeg_tools import ffmpeg_doctor, ffmpeg_version, find_ffmpeg
from .player import play_video
from .renderer import Style

VIDEO_EXT = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v",
    ".gif", ".mpg", ".mpeg", ".ts", ".flv",
}


def _version() -> str:
    try:
        from importlib.metadata import version

        return version("asciivideo")
    except Exception:
        return "1.0.0"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="asciivideo",
        description="Превращает видео в цветную ASCII-анимацию со звуком.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("input", help="файл видео или папка с видео")
    p.add_argument("-o", "--output", help="куда сохранить (файл или папка)")

    g = p.add_argument_group("Внешний вид")
    g.add_argument("--charset", default="standard", choices=charset_names(),
                   help="набор символов (по умолчанию standard)")
    g.add_argument("--chars", default=None,
                   help="свой набор символов, например --chars ' .oO@'")
    g.add_argument("--cols", type=int, default=160,
                   help="символов в ширину (0 = авто по --width)")
    g.add_argument("--width", type=int, default=1280, help="ширина итогового видео, px")
    g.add_argument("--background", default="black", help="фон: black, white или #rrggbb")
    g.add_argument("--mono", action="store_true", help="без цвета (монохром)")
    g.add_argument("--mono-color", default="#e8e8e8", help="цвет символов в монохроме")
    g.add_argument("--invert", action="store_true", help="инверсия (для светлого фона)")
    g.add_argument("--contrast", type=float, default=1.0, help="контраст, 1.0 = как есть")
    g.add_argument("--brightness", type=float, default=1.0, help="яркость, 1.0 = как есть")
    g.add_argument("--gamma", type=float, default=1.0, help="гамма, >1 светлее в тенях")
    g.add_argument("--saturation", type=float, default=1.0, help="насыщенность цвета")
    g.add_argument("--sharpen", type=float, default=0.0, help="резкость контуров 0..1")
    g.add_argument("--min-lum", type=float, default=0.04,
                   help="порог: темнее этого — пусто (0 = рисовать всё)")
    g.add_argument("--auto-levels", action="store_true",
                   help="авто-растяжка яркости (спасает тёмные видео)")
    g.add_argument("--cell-aspect", type=float, default=2.1,
                   help="высота/ширина символа (2.1 для моноширинных шрифтов)")
    g.add_argument("--font", default=None, help="путь к .ttf/.otf (моноширинный)")

    g = p.add_argument_group("Видео и звук")
    g.add_argument("--fps", type=float, default=None,
                   help="fps результата (по умолчанию как в исходнике)")
    g.add_argument("--crf", type=int, default=20, help="качество h264: меньше = лучше")
    g.add_argument("--preset", default="medium",
                   help="скорость кодирования: ultrafast..veryslow")
    g.add_argument("--mute", action="store_true", help="без звука")
    g.add_argument("--seconds", type=float, default=None, help="обрезать до N секунд")
    g.add_argument("--crop", default=None, metavar="X,Y,W,H",
                   help="обрезать область кадра перед рендером (пиксели исходника)")

    g = p.add_argument_group("Доп. вывод")
    g.add_argument("--play", action="store_true", help="проиграть в терминале вместо записи")
    g.add_argument("--txt", action="store_true", help="также сохранить .txt с ASCII")
    g.add_argument("--ansi", action="store_true", help=".txt с ANSI-цветами (для терминала)")
    g.add_argument("--info", action="store_true", help="только показать информацию о файле")
    g.add_argument(
        "-V", "--version", action="version", version=f"asciivideo {_version()}"
    )
    g.add_argument(
        "--check-ffmpeg",
        action="store_true",
        help="проверить, какой ffmpeg используется и работает ли он",
    )
    return p


def style_from_args(a: argparse.Namespace) -> Style:
    return Style(
        charset=a.chars if a.chars else a.charset,
        cols=a.cols,
        out_width=a.width,
        background=a.background,
        color=not a.mono,
        mono_color=a.mono_color,
        contrast=a.contrast,
        brightness=a.brightness,
        gamma=a.gamma,
        saturation=a.saturation,
        sharpen=a.sharpen,
        invert=a.invert,
        min_lum=a.min_lum,
        auto_levels=a.auto_levels,
        cell_aspect=a.cell_aspect,
        font_path=a.font,
    )


def parse_crop(value: str | None) -> tuple[int, int, int, int] | None:
    """'230,300,720,430' -> (230, 300, 720, 430)."""
    if not value:
        return None
    try:
        x, y, w, h = (int(v.strip()) for v in value.split(","))
        return x, y, w, h
    except ValueError:
        raise SystemExit("--crop ждёт четыре числа: X,Y,W,H (например --crop 230,300,720,430)")


def collect_inputs(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(f for f in path.iterdir() if f.suffix.lower() in VIDEO_EXT)
    return [path]


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    src = Path(args.input)
    if not src.exists():
        print(f"Нет такого файла/папки: {src}", file=sys.stderr)
        return 2

    files = collect_inputs(src)
    if not files:
        print(f"В {src} не найдено видео ({', '.join(sorted(VIDEO_EXT))})", file=sys.stderr)
        return 2

    if getattr(args, "check_ffmpeg", False):
        print("ffmpeg:")
        for line in ffmpeg_doctor():
            print(f"  {line}")
        try:
            print(f"\nиспользую: {find_ffmpeg()}")
        except Exception as exc:
            print(f"\n✕ {exc}", file=sys.stderr)
            return 1
        return 0

    if args.info:
        for f in files:
            i = probe(f)
            print(f"\n{f}")
            print(f"  размер:      {i.width}x{i.height}")
            print(f"  fps:         {i.fps:.2f}")
            print(f"  кадров:      {i.frames}")
            print(f"  длительность: {i.duration:.2f} c")
            print(f"  звук:        {'есть' if i.has_audio else 'нет'}")
        print(f"\nffmpeg: {ffmpeg_version()}")
        return 0

    style = style_from_args(args)

    if args.play:
        return play_video(files[0], style, fps=args.fps, max_seconds=args.seconds)

    out_arg = Path(args.output) if args.output else None
    if out_arg and out_arg.suffix and len(files) == 1:
        out_path = out_arg
    else:
        out_dir = out_arg or Path("output")
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = None

    rc = 0
    for f in files:
        target = out_path if out_path else (out_dir / f"{f.stem}_ascii.mp4")  # type: ignore[operator]
        print(f"\n▶ {f}  →  {target}")
        try:
            res = convert(
                f, target, style,
                fps=args.fps,
                max_seconds=args.seconds,
                save_txt=args.txt or args.ansi,
                save_ascii_txt=args.ansi,
                mute=args.mute,
                crop=parse_crop(args.crop),
                crf=args.crf,
                preset=args.preset,
            )
        except Exception as exc:
            print(f"  ✕ ошибка: {exc}", file=sys.stderr)
            low = str(exc).lower()
            if "shared libraries" in low or "libsdno" in low or "cannot open shared object" in low:
                print(
                    "  Подсказка: системный ffmpeg сломан (битые библиотеки).\n"
                    "  Обнови систему или поставь рабочий:\n"
                    "    sudo pacman -S ffmpeg       # Arch / Ryoku\n"
                    "    pip install imageio-ffmpeg  # резервный вариант, работает всегда\n"
                    "  Проверить, что выбрано: python -m asciivideo --check-ffmpeg",
                    file=sys.stderr,
                )
            rc = 1
            continue
        mb = res.out_path.stat().st_size / 1e6
        print(
            f"  ✓ готово: {res.out_path}  ({mb:.2f} МБ)\n"
            f"    сетка {res.grid[0]}x{res.grid[1]} символов → "
            f"кадр {res.canvas[0]}x{res.canvas[1]} px, "
            f"{res.frames} кадров @ {res.fps:.2f} fps за {res.seconds:.1f} c"
        )
        if res.txt_path:
            print(f"    текст: {res.txt_path}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
