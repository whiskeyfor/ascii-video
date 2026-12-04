"""Проигрывание ASCII прямо в терминале: --play

Цветной вывод через ANSI truecolor. Звук — если он есть в файле и в системе
найден ffplay, он играет параллельно.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

import cv2

from .renderer import AsciiRenderer, Style


def _supports_ansi() -> bool:
    return sys.stdout.isatty()


def play_video(
    src: str | Path,
    style: Style,
    fps: float | None = None,
    max_seconds: float | None = None,
    with_audio: bool = True,
) -> int:
    cap = cv2.VideoCapture(str(src))
    if not cap.isOpened():
        print(f"Не удалось открыть видео: {src}", file=sys.stderr)
        return 2

    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    ok, frame = cap.read()
    if not ok:
        return 2
    renderer = AsciiRenderer(style)
    renderer.setup(frame.shape[1], frame.shape[0])

    target_fps = fps or src_fps
    delay = 1.0 / target_fps

    audio_proc = None
    if with_audio and shutil.which("ffplay"):
        audio_proc = subprocess.Popen(
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(src)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    use_ansi = _supports_ansi() and style.color
    frame_idx = 0
    t0 = time.perf_counter()
    printed = 0
    try:
        sys.stdout.write("\x1b[?25l")  # спрятать курсор
        while ok:
            if max_seconds and frame_idx / target_fps > max_seconds:
                break
            lum, rgb = renderer._prepare(frame)
            glyphs = renderer._lut[(lum * 255).astype("uint8")]
            colors = (rgb * 255).astype(int) if use_ansi else None

            buf = ["\x1b[H"]  # курсор в начало
            for r in range(glyphs.shape[0]):
                if use_ansi:
                    row = []
                    for c in range(glyphs.shape[1]):
                        ch = glyphs[r, c]
                        if ch.strip():
                            R, G, B = colors[r, c]
                            row.append(f"\x1b[38;2;{R};{G};{B}m{ch}")
                        else:
                            row.append(" ")
                    row.append("\x1b[0m")
                    buf.append("".join(row))
                else:
                    buf.append("".join(glyphs[r]))
            sys.stdout.write("\n".join(buf))
            sys.stdout.flush()

            # держим реальное время
            printed += 1
            expected = t0 + (frame_idx + 1) * delay
            sleep = expected - time.perf_counter()
            if sleep > 0:
                time.sleep(sleep)

            # пропускаем кадры, если рендер не успевает
            want = int(round((time.perf_counter() - t0) * src_fps))
            while frame_idx < want:
                ok, frame = cap.read()
                frame_idx += 1
                if not ok:
                    break
            if not ok:
                break
            ok, frame = cap.read()
            frame_idx += 1
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[?25h\x1b[0m\n")
        sys.stdout.flush()
        cap.release()
        if audio_proc:
            audio_proc.terminate()
    return 0
