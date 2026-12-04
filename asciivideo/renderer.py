"""Ядро: превращение кадра видео в цветной ASCII-текст и в картинку.

Как это работает
----------------
1. Кадр уменьшается до сетки ``cols x rows`` (по одной "клетке" на символ).
2. Яркость каждой клетки (после гаммы) превращается в индекс символа набора.
3. Цвет каждой клетки — это усреднённый цвет её пикселей (RGB), поэтому
   ASCII сохраняет цвет оригинала, а не становится чёрно-белым.
4. Символы рисуются на изображении-кадре выбранным моношрифтом, цветом клетки.
   Пустые клетки дают чёрный (или белый) фон — так получается контрастная,
   читаемая ASCII-картинка.

Всё считается векторно через NumPy, поэтому 60 fps на среднем ноутбуке
обрабатываются без проблем.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .charsets import resolve_charset

# Пропорции моноширинного шрифта: высота строки / ширина символа.
# Нужны, чтобы символы не были сплющены или растянуты.
DEFAULT_CELL_ASPECT = 2.1


@dataclass
class Style:
    """Параметры внешнего вида ASCII-кадра."""

    charset: str = "standard"
    cols: int = 160          # сколько символов по ширине (0 = авто по output_width)
    out_width: int = 1280    # ширина итогового видео в пикселях
    background: str = "black"  # "black" | "white" | "#0b0b12"
    color: bool = True       # цветные символы (иначе монохром)
    mono_color: str = "#e8e8e8"
    contrast: float = 1.0    # >1 — контрастнее, <1 — мягче
    brightness: float = 1.0  # >1 — светлее
    gamma: float = 1.0       # >1 — светлее в тенях
    saturation: float = 1.0  # насыщенность цвета символов
    sharpen: float = 0.0     # усиление краёв (0..1), помогает "проявить" контур
    invert: bool = False     # для светлого фона / негатива
    min_lum: float = 0.04    # ярче этого порога — не рисуем символ (меньше "грязи")
    auto_levels: bool = False  # авто-растяжка яркости по перцентилям (для тёмных видео)
    cell_aspect: float = DEFAULT_CELL_ASPECT
    font_path: str | None = None
    font_bold: bool = True

    # вычисляется в подготовке
    symbols: str = field(default="", init=False, repr=False)


class AsciiRenderer:
    """Готовит кадры: кадр BGR (OpenCV) -> изображение RGB + текст."""

    def __init__(self, style: Style):
        self.style = style
        self.symbols = resolve_charset(style.charset)
        if len(self.symbols) < 2:
            self.symbols = " .#"
        self.style.symbols = self.symbols

        self.cols = int(style.cols)
        self._font: ImageFont.FreeTypeFont | None = None
        self._font_size = 16
        self._cell_w = 8
        self._cell_h = 16
        self._rows = 1
        self.bg_rgb = _parse_color(style.background, default=(0, 0, 0))

        # таблица "яркость -> символ" (по ЦИ, быстрее чем np.interp на кадр)
        self._lut = np.array(
            [self.symbols[min(len(self.symbols) - 1, int(v * len(self.symbols)))]
             for v in np.linspace(0, 0.999999, 256)],
            dtype="<U1",
        )
        self.mono_rgb = np.array(_parse_color(style.mono_color, (232, 232, 232)), dtype=np.float32)

        # предзаполненные глифы: символ -> (x, y, rgb) для быстрой отрисовки
        self._glyphs: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        # сглаженные границы авто-уровней, чтобы картинка не мерцала от кадра к кадру
        self._lo = 0.0
        self._hi = 1.0

    # ------------------------------------------------------------------ setup
    def setup(self, frame_w: int, frame_h: int) -> None:
        """Посчитать геометрию сетки под исходный кадр. Вызывать один раз."""
        s = self.style
        if self.cols <= 0:  # авто-подбор ширины сетки
            self.cols = max(16, int(s.out_width / 9))

        src_aspect = frame_w / max(1, frame_h)
        rows = int(round(self.cols / src_aspect / s.cell_aspect))
        self._rows = max(1, rows)

        # размер символа в пикселях — подгоняем так, чтобы кадр занял out_width
        self._cell_w = max(2, int(round(s.out_width / self.cols)))
        self._cell_h = max(2, int(round(self._cell_w * s.cell_aspect)))
        # h264 (yuv420p) требует чётных размеров кадра — подгоняем клетку только
        # если итоговая ширина/высота выходят нечётными
        if (self.cols * self._cell_w) % 2:
            self._cell_w += 1
        if (self._rows * self._cell_h) % 2:
            self._cell_h += 1
        # блочные элементы должны касаться друг друга (заливка), обычные
        # символы — с небольшим зазором, иначе строки визуально слипаются
        block_only = all(ch in " ░▒▓█▁▂▃▄▅▆▇" or not ch.strip() for ch in self.symbols)
        fill = 1.0 if block_only else 0.9
        self._font_size = max(4, int(round(self._cell_h * fill)))
        self._font = _load_font(s.font_path, self._font_size, bold=s.font_bold)
        self._build_glyphs()

    @property
    def grid(self) -> tuple[int, int]:
        """(cols, rows) — размер текстовой сетки."""
        return self.cols, self._rows

    @property
    def canvas_size(self) -> tuple[int, int]:
        """(ширина, высота) итогового кадра в пикселях."""
        return self.cols * self._cell_w, self._rows * self._cell_h

    def _build_glyphs(self) -> None:
        """Сжигаем в кадр изображение каждого символа — 1 раз, а не на кадр."""
        self._glyphs.clear()
        fw, fh = self._cell_w, self._cell_h
        for ch in set(self.symbols):
            if not ch.strip():
                continue
            img = Image.new("L", (fw, fh), 0)
            draw = ImageDraw.Draw(img)
            try:
                # центрируем символ в клетке
                bbox = draw.textbbox((0, 0), ch, font=self._font)
                w = bbox[2] - bbox[0]
                h = bbox[3] - bbox[1]
                x = (fw - w) / 2 - bbox[0]
                y = (fh - h) / 2 - bbox[1]
                draw.text((x, y), ch, font=self._font, fill=255)
            except Exception:
                pass
            a = np.asarray(img, dtype=np.uint8)
            ys, xs = np.nonzero(a)
            if len(xs) == 0:
                self._glyphs[ch] = (
                    np.zeros(0, np.int32),
                    np.zeros(0, np.int32),
                    np.zeros(0, np.float32),
                )
                continue
            self._glyphs[ch] = (
                ys.astype(np.int32),
                xs.astype(np.int32),
                a[ys, xs].astype(np.float32) / 255.0,
            )

    # -------------------------------------------------------------- processing
    def _prepare(self, frame_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """BGR-кадр -> (яркость 0..1 [rows, cols], RGB 0..1 [rows, cols, 3])."""
        s = self.style
        h, w = frame_bgr.shape[:2]
        img = Image.fromarray(frame_bgr[:, :, ::-1])  # BGR -> RGB
        # BOX = усреднение по пикселям клетки: честная яркость, без грязи
        small = img.resize((self.cols, self._rows), Image.BOX)
        rgb = np.asarray(small, dtype=np.float32) / 255.0

        if s.sharpen > 0:
            rgb = np.clip(rgb + s.sharpen * (rgb - _box_blur3(rgb)), 0.0, 1.0)

        lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

        if s.auto_levels:
            lum = self._auto_levels(lum)

        if s.gamma != 1.0:
            lum = np.power(np.clip(lum, 0, 1), 1.0 / max(1e-6, s.gamma))
        if s.brightness != 1.0:
            lum = lum * s.brightness
        if s.contrast != 1.0:
            lum = (lum - 0.5) * s.contrast + 0.5
        lum = np.clip(lum, 0.0, 1.0)
        if s.min_lum > 0:
            lum = np.where(lum < s.min_lum, 0.0, lum)
        if s.invert:
            lum = 1.0 - lum

        if s.saturation != 1.0:
            gray = rgb.mean(axis=2, keepdims=True)
            rgb = np.clip(gray + (rgb - gray) * s.saturation, 0.0, 1.0)
        if s.invert:
            rgb = 1.0 - rgb

        return lum, rgb

    def _auto_levels(self, lum: np.ndarray) -> np.ndarray:
        """Растягиваем яркость по перцентилям с инерцией (без мерцания)."""
        lo = float(np.percentile(lum, 2))
        hi = float(np.percentile(lum, 98))
        if hi - lo < 1e-3:
            hi = min(1.0, lo + 1e-3)
        # EMA: 0.8 старого + 0.2 нового — стабильно во времени
        self._lo = 0.8 * self._lo + 0.2 * lo
        self._hi = 0.8 * self._hi + 0.2 * hi
        span = max(1e-3, self._hi - self._lo)
        return np.clip((lum - self._lo) / span, 0.0, 1.0)

    def to_ascii(self, frame_bgr: np.ndarray) -> list[str]:
        """Кадр -> список строк ASCII (для терминала / сохранения в .txt)."""
        lum, _ = self._prepare(frame_bgr)
        glyphs = self._lut[(lum * 255).astype(np.uint8)]
        return ["".join(row) for row in glyphs]

    def render(self, frame_bgr: np.ndarray) -> tuple[np.ndarray, list[str]]:
        """Кадр -> (готовое RGB-изображение uint8, строки ASCII)."""
        lum, rgb = self._prepare(frame_bgr)
        glyphs = self._lut[(lum * 255).astype(np.uint8)]

        cw, ch = self._cell_w, self._cell_h
        out = np.empty((self._rows * ch, self.cols * cw, 3), dtype=np.float32)
        out[:] = np.asarray(self.bg_rgb, dtype=np.float32)

        if self.style.color:
            colors = np.clip(rgb * 255.0, 0, 255)
        else:
            m = float(self.mono_rgb[0])
            colors = np.broadcast_to(self.mono_rgb, (self._rows, self.cols, 3)).copy()
            colors = np.full((self._rows, self.cols, 3), m, dtype=np.float32)

        # внутриклеточное сглаживание: цвет символа = смесь цвета клетки с фоном
        flat_glyphs = glyphs.reshape(-1)
        flat_colors = colors.reshape(-1, 3)
        for idx in np.unique(flat_glyphs):
            glyph = self._glyphs.get(str(idx))
            if not glyph:
                continue
            ys, xs, alpha = glyph
            if len(xs) == 0:
                continue
            cells = np.nonzero(flat_glyphs == idx)[0]
            row = cells // self.cols
            col = cells % self.cols
            py = (row[:, None] * ch + ys[None, :]).reshape(-1)
            px = (col[:, None] * cw + xs[None, :]).reshape(-1)
            a = np.tile(alpha, len(cells))[:, None]
            c = np.repeat(flat_colors[cells], len(ys), axis=0)
            bg = np.asarray(self.bg_rgb, dtype=np.float32)[None, :]
            out[py, px] = c * a + bg * (1.0 - a)

        img = np.clip(out, 0, 255).astype(np.uint8)
        return img, ["".join(r) for r in glyphs]

    render_frame = render  # удобный алиас

    def render_text_frame(
        self,
        lines: list[str],
        color: tuple[int, int, int] = (232, 232, 232),
    ) -> np.ndarray:
        """Нарисовать произвольные строки текста тем же шрифтом (для --render-txt)."""
        w, h = self.canvas_size
        img = Image.new("RGB", (w, h), tuple(self.bg_rgb))
        draw = ImageDraw.Draw(img)
        for i, line in enumerate(lines[: self._rows]):
            draw.text((0, i * self._cell_h), line[: self.cols], font=self._font, fill=color)
        return np.asarray(img)


# --------------------------------------------------------------------- helpers
def _box_blur3(rgb: np.ndarray) -> np.ndarray:
    """3x3 box blur без зависимостей: усреднение со сдвигами."""
    p = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
    acc = np.zeros_like(rgb)
    for dy in range(3):
        for dx in range(3):
            acc += p[dy:dy + rgb.shape[0], dx:dx + rgb.shape[1]]
    return acc / 9.0


def _parse_color(value: str, default: tuple[int, int, int]) -> tuple[int, int, int]:
    """'black' | 'white' | '#rrggbb' -> (r, g, b)."""
    if not value:
        return default
    v = value.strip().lower()
    named = {
        "black": (0, 0, 0),
        "white": (255, 255, 255),
        "gray": (128, 128, 128),
        "grey": (128, 128, 128),
    }
    if v in named:
        return named[v]
    if v.startswith("#"):
        v = v[1:]
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    if len(v) == 6:
        try:
            return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
        except ValueError:
            pass
    return default


@lru_cache(maxsize=16)
def _load_font(path: str | None, size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    """Моноширинный шрифт: пользовательский, системный или встроенный."""
    candidates: list[Path] = []
    if path:
        candidates.append(Path(path))
    here = Path(__file__).resolve().parent
    names_bold = ["DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf", "CascadiaMono.ttf",
                  "consolab.ttf", "Menlo-Bold.ttf"]
    names_reg = ["DejaVuSansMono.ttf", "LiberationMono-Regular.ttf", "Consola.ttf",
                 "Menlo.ttf", "courier.ttf"]
    for n in (names_bold if bold else []) + names_reg:
        candidates.append(here / "fonts" / n)
        candidates.append(Path("/usr/share/fonts/truetype/dejavu") / n)
        candidates.append(Path("/usr/share/fonts/truetype/liberation") / n)
        candidates.append(Path("C:/Windows/Fonts") / n)
        candidates.append(Path("/System/Library/Fonts") / n)
        candidates.append(Path("/Library/Fonts") / n)

    for c in candidates:
        try:
            if c and c.exists():
                return ImageFont.truetype(str(c), size)
        except Exception:
            continue
    # Последний шанс: растровый шрифт по умолчанию (рисует, но некрасиво).
    try:
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()
