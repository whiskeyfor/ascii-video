"""asciivideo — видео в цветную ASCII-анимацию с сохранением звука."""

from .converter import Result, VideoInfo, convert, probe
from .renderer import AsciiRenderer, Style

__version__ = "1.0.0"
__all__ = ["convert", "probe", "Style", "AsciiRenderer", "Result", "VideoInfo", "__version__"]
