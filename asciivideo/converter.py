"""Пайплайн: читаем видео -> рендерим ASCII-кадры -> пишем видео с музыкой."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .ffmpeg_tools import VideoPipe, has_audio
from .renderer import AsciiRenderer, Style


@dataclass
class VideoInfo:
    path: str
    width: int
    height: int
    fps: float
    frames: int
    duration: float
    has_audio: bool


@dataclass
class Result:
    out_path: Path
    txt_path: Path | None
    frames: int
    fps: float
    seconds: float
    grid: tuple[int, int]
    canvas: tuple[int, int]


def probe(path: str | Path) -> VideoInfo:
    """Узнаём размер, fps и длительность исходного видео."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise SystemExit(f"Не удалось открыть видео: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if not np.isfinite(fps) or fps <= 0:
        fps = 30.0
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return VideoInfo(str(path), w, h, fps, frames, frames / fps if fps else 0.0, has_audio(path))


def convert(
    src: str | Path,
    out: str | Path,
    style: Style,
    fps: float | None = None,
    max_seconds: float | None = None,
    save_txt: bool = False,
    save_ascii_txt: bool = False,
    ascii_fps: float = 12.0,
    mute: bool = False,
    crop: tuple[int, int, int, int] | None = None,
    crf: int = 20,
    preset: str = "medium",
    progress: bool = True,
) -> Result:
    """Полный конверт одного файла видео в ASCII-видео.

    Параметры
    ---------
    src, out : пути к исходнику и результату.
    style : всё про внешний вид (набор символов, цвет, контраст, ширина...).
    fps : частота итогового видео. None = как в исходнике (анимация 1:1),
          можно замедлить, например 15, чтобы файл был легче.
    max_seconds : обрезать по времени (для быстрых тестов).
    save_txt : сохранить рядом ещё и расшифровку всего видео в текст/ANSI.
    """
    src, out = Path(src), Path(out)
    info = probe(src)
    if info.frames == 0 and info.duration == 0:
        raise SystemExit(f"Видео пустое или повреждено: {src}")

    target_fps = float(fps) if fps and fps > 0 else info.fps

    renderer = AsciiRenderer(style)
    cap = cv2.VideoCapture(str(src))
    ok, frame = cap.read()
    if not ok:
        raise SystemExit(f"Не удалось прочитать первый кадр: {src}")
    if crop:
        frame = _apply_crop(frame, crop)
    src_h, src_w = frame.shape[:2]
    renderer.setup(src_w, src_h)
    canvas_w, canvas_h = renderer.canvas_size

    total_frames = int(round(info.duration * target_fps)) if info.duration else info.frames
    if max_seconds:
        total_frames = min(total_frames, int(round(max_seconds * target_fps)))

    txt_path = None
    txt_file = None
    txt_every = max(1, int(round(target_fps / max(0.5, ascii_fps))))
    if save_txt:
        txt_path = out.with_suffix(".ansi.txt" if save_ascii_txt else ".txt")
        txt_file = open(txt_path, "w", encoding="utf-8")

    t0 = time.time()
    written = 0
    step = info.fps / target_fps  # сколько исходных кадров "съедает" один выходной
    idx = 0
    audio_src = None if mute else (src if info.has_audio else None)

    with VideoPipe(out, canvas_w, canvas_h, target_fps, audio_from=audio_src,
                   crf=crf, preset=preset) as pipe:
        while ok and written < total_frames:
            # берём кадр из исходника, ориентируясь на номер выходного кадра
            want_src_idx = int(round(written * step))
            while idx < want_src_idx:
                ok, frame = cap.read()
                idx += 1
                if not ok:
                    break
            if not ok:
                break

            img, lines = renderer.render(_apply_crop(frame, crop) if crop else frame)
            pipe.write(img)
            written += 1

            if txt_file is not None and written % txt_every == 0:
                if save_ascii_txt:  # ANSI-цвет: можно смотреть в терминале
                    txt_file.write(_ansi_frame(frame, renderer))
                else:
                    txt_file.write("\n".join(lines) + "\n\n")

            if progress and (written % 5 == 0 or written == total_frames):
                _print_progress(written, total_frames, t0)

            ok, frame = cap.read()
            idx += 1

    cap.release()
    if txt_file is not None:
        txt_file.close()

    elapsed = time.time() - t0
    if progress:
        print()
    return Result(out, txt_path, written, target_fps, elapsed,
                  renderer.grid, renderer.canvas_size)


def _apply_crop(frame: np.ndarray, crop: tuple[int, int, int, int]) -> np.ndarray:
    """Обрезка кадра: (x, y, width, height) с защитой от выхода за границы."""
    h, w = frame.shape[:2]
    x, y, cw, ch = crop
    x = max(0, min(int(x), w - 1))
    y = max(0, min(int(y), h - 1))
    cw = max(2, min(int(cw), w - x))
    ch = max(2, min(int(ch), h - y))
    return frame[y:y + ch, x:x + cw]


def _ansi_frame(frame_bgr: np.ndarray, renderer: AsciiRenderer) -> str:
    """Кадр в виде строк с ANSI truecolor — можно смотреть в терминале."""
    lum, rgb = renderer._prepare(frame_bgr)
    glyphs = renderer._lut[(lum * 255).astype(np.uint8)]
    colors = np.clip(rgb * 255, 0, 255).astype(int)
    out = []
    for r in range(glyphs.shape[0]):
        parts = []
        for c in range(glyphs.shape[1]):
            ch = glyphs[r, c]
            R, G, B = colors[r, c]
            if ch.strip():
                parts.append(f"\x1b[38;2;{R};{G};{B}m{ch}")
            else:
                parts.append(" ")
        parts.append("\x1b[0m")
        out.append("".join(parts))
    return "\n".join(out) + "\n\n"


def _print_progress(done: int, total: int, t0: float) -> None:
    if total <= 0:
        print(f"\r  кадров: {done}", end="", flush=True)
        return
    pct = done / total * 100
    elapsed = time.time() - t0
    speed = done / elapsed if elapsed > 0 else 0
    eta = (total - done) / speed if speed > 0 else 0
    bar_len = 28
    filled = int(bar_len * done / total)
    bar = "█" * filled + "░" * (bar_len - filled)
    print(
        f"\r  {bar} {pct:5.1f}%  {done}/{total} кадров  "
        f"{speed:4.1f} fps рендера  осталось ~{eta:3.0f} c",
        end="",
        flush=True,
    )
