"""Быстрые тесты без ffmpeg: проверяем геометрию, ASCII и цвет."""

from __future__ import annotations

import numpy as np

from asciivideo import AsciiRenderer, Style
from asciivideo.charsets import resolve_charset


def make_frame(w: int = 320, h: int = 240) -> np.ndarray:
    """Простой кадр: слева чёрное, справа белое, сверху красная полоса."""
    frame = np.zeros((h, w, 3), dtype=np.uint8)      # BGR
    frame[:, w // 2:] = 255                          # белая половина
    frame[: h // 6, :] = (0, 0, 255)                 # красная полоса
    return frame


def test_grid_is_proportional():
    r = AsciiRenderer(Style(cols=80, out_width=720))
    r.setup(320, 240)
    cols, rows = r.grid
    assert cols == 80
    # 4:3 кадр при cell_aspect 2.1 -> примерно 80/1.33/2.1 ≈ 28 строк
    assert 24 <= rows <= 32


def test_canvas_is_even_for_h264():
    r = AsciiRenderer(Style(cols=63, out_width=701))
    r.setup(321, 241)
    w, h = r.canvas_size
    assert w % 2 == 0 and h % 2 == 0


def test_render_shapes_and_color():
    r = AsciiRenderer(Style(cols=40, out_width=400, background="black"))
    frame = make_frame()
    r.setup(frame.shape[1], frame.shape[0])
    img, lines = r.render(frame)
    assert img.dtype == np.uint8
    assert img.shape[:2] == (r.canvas_size[1], r.canvas_size[0])
    assert len(lines) == r.grid[1]
    assert all(len(line) == r.grid[0] for line in lines)
    # правая (белая) половина должна быть заметно ярче левой (чёрной)
    half = img.shape[1] // 2
    assert img[:, half:].mean() > img[:, :half].mean() + 5
    # красная полоса сверху должна дать красный цвет символов
    top = img[: img.shape[0] // 6, half:]
    mean_rgb = top.reshape(-1, 3).mean(axis=0)
    assert mean_rgb[0] > mean_rgb[2]  # R > B


def test_mono_mode_is_gray():
    r = AsciiRenderer(Style(cols=40, out_width=400, color=False))
    frame = make_frame()
    r.setup(frame.shape[1], frame.shape[0])
    img, _ = r.render(frame)
    flat = img.reshape(-1, 3)
    nonzero = flat[flat.sum(axis=1) > 30]
    assert len(nonzero) > 0
    diff = np.abs(nonzero.max(axis=1).astype(int) - nonzero.min(axis=1).astype(int))
    assert diff.max() <= 2  # серый = R≈G≈B


def test_charset_resolution():
    assert resolve_charset("blocks") == " ░▒▓█"
    assert resolve_charset("katakana") == resolve_charset("matrix")
    assert resolve_charset(" .oO@") == " .oO@"      # свой набор проходит как есть
    assert resolve_charset(None) == " .:-=+*#%@"


def test_to_ascii_is_deterministic():
    r = AsciiRenderer(Style(cols=30, out_width=300))
    frame = make_frame()
    r.setup(frame.shape[1], frame.shape[0])
    assert r.to_ascii(frame) == r.to_ascii(frame)


def test_crop_math():
    from asciivideo.converter import _apply_crop

    frame = np.zeros((100, 200, 3), dtype=np.uint8)
    frame[10:60, 20:120] = 255
    out = _apply_crop(frame, (20, 10, 100, 50))
    assert out.shape == (50, 100, 3)
    assert out.mean() == 255  # вырезали ровно белую область

    # выход за границы не падает, а обрезается по размеру кадра
    out2 = _apply_crop(frame, (150, 80, 999, 999))
    assert out2.shape[0] <= 20 and out2.shape[1] <= 50
    assert out2.size > 0


def test_find_ffmpeg_skips_broken_system_binary(tmp_path, monkeypatch):
    """Сломанный системный ffmpeg (битые .so) не должен ломать программу."""
    from asciivideo import ffmpeg_tools

    broken = tmp_path / "ffmpeg"
    broken.write_text(
        "#!/bin/sh\n"
        'echo "ffmpeg: error while loading shared libraries: libsdno.so.7" >&2\n'
        "exit 127\n"
    )
    broken.chmod(0o755)

    monkeypatch.setattr(ffmpeg_tools.shutil, "which", lambda name: str(broken))
    monkeypatch.setattr(ffmpeg_tools, "_found", None, raising=False)

    assert ffmpeg_tools._works(str(broken)) is False
    # должен откатиться на бинарник из imageio-ffmpeg
    exe = ffmpeg_tools.find_ffmpeg(refresh=True)
    assert exe != str(broken)
    assert ffmpeg_tools._works(exe) is True

    doctor = "\n".join(ffmpeg_tools.ffmpeg_doctor())
    assert "✕" in doctor and "✓" in doctor
