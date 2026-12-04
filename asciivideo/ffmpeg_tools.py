"""Поиск и обёртка над ffmpeg.

ffmpeg нужен для двух вещей: упаковать готовые сырые кадры в mp4/h264 и
перенести аудиодорожку из исходника без перекодирования. Если в системе
ffmpeg нет, используется бинарник из пакета ``imageio-ffmpeg`` — поэтому
программа работает "из коробки" после ``pip install -r requirements.txt``.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


def _works(exe: str) -> bool:
    """Проверяет, что бинарник действительно запускается.

    Системный ffmpeg может существовать как файл, но падать при запуске —
    например, в Arch после неполного обновления на месте остаётся
    /usr/bin/ffmpeg, которому не хватает libsdno.so.7. Такой ffmpeg нужно
    не использовать, а обойти.
    """
    try:
        res = subprocess.run(
            [exe, "-version"],
            capture_output=True,
            timeout=15,
        )
    except Exception:
        return False
    return res.returncode == 0 and b"ffmpeg version" in res.stdout


def _candidates():
    """Все места, где может лежать рабочий ffmpeg, по порядку приоритета."""
    system = shutil.which("ffmpeg")
    if system:
        yield system
    try:
        import imageio_ffmpeg

        yield imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass


_found: str | None = None


def find_ffmpeg(refresh: bool = False) -> str:
    """Путь к рабочему ffmpeg.

    Сначала пробуем системный, но только если он реально запускается.
    Если системный сломан (битые зависимости), молча берём бинарник из
    ``imageio-ffmpeg`` — он всегда рабочий, потому что приходит со своими
    библиотеками.
    """
    global _found
    if _found and not refresh:
        return _found

    tried = []
    for exe in _candidates():
        if not Path(exe).exists():
            continue
        tried.append(exe)
        if _works(exe):
            _found = exe
            return exe

    raise FFmpegError(
        "Не найден рабочий ffmpeg."
        + (f"\nПроверены: {', '.join(tried)} — не запускаются." if tried else "")
        + "\nЛечение:"
        "\n  Arch/Ryoku: sudo pacman -S ffmpeg"
        "\n  или:        pip install imageio-ffmpeg"
    )


def ffmpeg_doctor() -> list[str]:
    """Диагностика: что нашлось и что из этого работает."""
    lines = []
    for exe in _candidates():
        if not Path(exe).exists():
            continue
        ok = _works(exe)
        lines.append(f"{'✓' if ok else '✕'} {exe}")
        if not ok:
            probe = subprocess.run(
                [exe, "-version"], capture_output=True, text=True
            )
            err = (probe.stderr or "").strip().splitlines()
            if err:
                lines.append(f"    {err[-1]}")
    if not lines:
        lines.append("✕ ffmpeg не найден ни в системе, ни в imageio-ffmpeg")
    return lines


def ffmpeg_version(exe: str | None = None) -> str:
    exe = exe or find_ffmpeg()
    try:
        out = subprocess.run(
            [exe, "-version"], capture_output=True, text=True, check=True
        ).stdout
        return out.splitlines()[0]
    except Exception:
        return "unknown"


def has_audio(path: str | Path) -> bool:
    """Есть ли в файле аудиодорожка."""
    exe = find_ffmpeg()
    res = subprocess.run(
        [exe, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
    )
    # ffmpeg печатает информацию об потоках в stderr и завершается с кодом 1,
    # если не указан выходной файл — это нормально.
    return "Audio:" in res.stderr


class VideoPipe:
    """Открывает ffmpeg, который пишет сырые RGB-кадры из stdin в выходной файл.

    Использование::

        with VideoPipe("out.mp4", 1280, 720, 30, audio_from="in.mp4") as pipe:
            pipe.write(frame_rgb_uint8)
    """

    def __init__(
        self,
        out_path: str | Path,
        width: int,
        height: int,
        fps: float,
        audio_from: str | Path | None = None,
        crf: int = 20,
        preset: str = "medium",
        audio_bitrate: str = "192k",
        codec: str | None = None,
        pix_fmt: str | None = None,
    ) -> None:
        self.out_path = Path(out_path)
        self.width = int(width)
        self.height = int(height)
        self.fps = float(fps)
        self.exe = find_ffmpeg()
        self.proc: subprocess.Popen | None = None
        self._stderr_tail = b""

        cmd = [
            self.exe,
            "-y",
            "-hide_banner",
            "-loglevel", "error",
            # 1) вход: сырые кадры из пайпа
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{self.width}x{self.height}",
            "-r", f"{self.fps:.6f}",
            "-i", "pipe:0",
        ]

        behind = str(self.out_path).lower()
        is_gif = behind.endswith(".gif")
        is_webm = behind.endswith(".webm")

        if is_gif:
            # GIF: своя палитра по кадрам — иначе цвета "плывут"
            cmd += [
                "-vf",
                f"fps={self.fps:.6f},split[a][b];[a]palettegen=stats_mode=diff[p];"
                "[b][p]paletteuse=dither=sierra2_4a",
                str(self.out_path),
            ]
            self.cmd = cmd
            return

        if audio_from:
            # 2) вход: исходное видео — нужно только ради звука
            cmd += ["-i", str(audio_from)]
            cmd += ["-map", "0:v:0", "-map", "1:a:0?"]
            cmd += ["-c:a", "libopus" if is_webm else "aac", "-b:a", audio_bitrate]
        else:
            cmd += ["-map", "0:v:0"]

        if codec is None:
            codec = "libvpx-vp9" if is_webm else "libx264"
        if pix_fmt is None:
            pix_fmt = "yuv420p"
        if is_webm and codec == "libvpx-vp9":
            cmd += ["-c:v", codec, "-b:v", "0", "-crf", str(crf), "-row-mt", "1"]
        else:
            cmd += ["-c:v", codec, "-preset", preset, "-crf", str(crf)]

        cmd += [
            "-pix_fmt", pix_fmt,
            "-movflags", "+faststart",
            "-shortest",
            str(self.out_path),
        ]
        self.cmd = cmd

    def __enter__(self) -> "VideoPipe":
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(
            self.cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        return self

    def write(self, frame) -> None:
        assert self.proc is not None and self.proc.stdin is not None
        try:
            self.proc.stdin.write(frame.tobytes())
        except BrokenPipeError as exc:
            self._raise_with_stderr(exc)

    def _raise_with_stderr(self, exc: Exception):
        stderr = b""
        if self.proc is not None and self.proc.stderr is not None:
            stderr = self.proc.stderr.read() or b""
        raise FFmpegError(
            "ffmpeg аварийно завершился:\n" + stderr.decode("utf-8", "replace")[-4000:]
        ) from exc

    def __exit__(self, exc_type, exc, tb) -> None:
        assert self.proc is not None
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except BrokenPipeError:
            pass
        stderr = self.proc.stderr.read() if self.proc.stderr else b""
        code = self.proc.wait()
        if code != 0 and exc_type is None:
            raise FFmpegError(
                "ffmpeg завершился с ошибкой "
                f"({code}):\n{stderr.decode('utf-8', 'replace')[-4000:]}"
            )
