# 🎬 asciivideo

```
 █████╗ ███████╗ ██████╗██╗██╗██╗   ██╗██╗██████╗ ███████╗ ██████╗
 ██╔══██╗██╔════╝██╔════╝██║██║██║   ██║██║██╔══██╗██╔════╝██╔═══██╗
 ███████║███████╗██║     ██║██║██║   ██║██║██║  ██║█████╗  ██║   ██║
 ██╔══██║╚════██║██║     ██║██║╚██╗ ██╔╝██║██║  ██║██╔══╝  ██║   ██║
 ██║  ██║███████║╚██████╗██║██║ ╚████╔╝ ██║██████╔╝███████╗╚██████╔╝
 ╚═╝  ╚═╝╚══════╝ ╚═════╝╚═╝╚═╝  ╚═══╝  ╚═╝╚═════╝ ╚══════╝ ╚═════╝
```

**Turn any video into a colored ASCII animation — motion, per-character color and the original soundtrack included.**

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-3DA639.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#installation)
[![CI](https://github.com/whiskeyfor/ascii-video/actions/workflows/ci.yml/badge.svg)](https://github.com/whiskeyfor/ascii-video/actions)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#contributing)

![Demo — doves in flight, --charset blocks](docs/demo.gif)

*Animated preview: `--charset blocks --cols 95`, rendered from `samples/doves.mp4`.*

Blocks instead of characters give a pixel-art silhouette:

![Before / after — --charset blocks](docs/preview.jpg)

*`--charset blocks --cols 118` on `samples/doves.mp4`.*

```bash
# one command, works on a clean machine (creates .venv, installs deps, converts)
./go.sh clip.mp4
```

```
▶ clip.mp4  →  output/clip_ascii.mp4
  ████████████████████████████ 100.0%  668/668 frames  24.3 fps render
  ✓ done: output/clip_ascii.mp4  (7.42 MB)
    grid 160x120 chars → frame 1280x1890 px, 668 frames @ 59.94 fps
```

---

## Why

Every "video to ASCII" tool forces you to choose: keep the color and lose the sound,
keep the sound and get 5 fps, or get 5 fps and lose the color. `asciivideo` keeps all
three — the frame rate of the source, the RGB value of every single character, and the
original audio track — and writes a normal `.mp4` you can post anywhere.

## Features

| | |
|---|---|
| 🎞 **Motion preserved** | output fps = source fps (or `--fps`), no frame dropping |
| 🌈 **True per-char color** | each character takes the averaged RGB of its cell |
| 🎵 **Audio kept** | source track is muxed into the result (`aac` / `opus`), `--mute` to drop it |
| 🔤 **9 charsets + your own** | from ` .:-=+*#%@` to katakana, block elements, binary |
| 🎛 **Finishing controls** | contrast, brightness, gamma, saturation, sharpen, auto-levels, invert |
| 🖥 **Terminal player** | `--play` renders live ASCII in your console, with sound |
| 📦 **Batch mode** | pass a directory, get every video converted |
| 🎨 **Any output** | `.mp4`, `.webm`, `.gif` (auto palette), plus `.txt` / ANSI dumps |
| ⚡ **Fast** | vectorized NumPy + pre-baked glyph masks — 20–30 fps rendering on 2 cores |
| 🧩 **No setup hell** | `imageio-ffmpeg` ships the ffmpeg binary; runs without a system install |

<br>

## Installation

Requires Python **3.10+** — nothing else, `ffmpeg` ships with `imageio-ffmpeg`.

```bash
git clone https://github.com/whiskeyfor/ascii-video.git
cd ascii-video
./go.sh samples/doves.mp4
```

`go.sh` creates `.venv`, installs dependencies (~150 MB, 2–4 min on first run) and
converts. No Python yet? `sudo pacman -S --needed python python-pip git` (Arch, CachyOS,
Ryoku, EndeavourOS) or `sudo apt install python3 python3-venv python3-pip git` (Debian,
Ubuntu), then run the same three lines.

<details>
<summary>Manual setup and Windows</summary>

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m asciivideo samples/doves.mp4 --info
```

On Windows activate the venv with `.venv\Scripts\activate` and run the same commands.

Install as a global command:

```bash
pip install .
asciivideo clip.mp4 --charset matrix
```

</details>

<details>
<summary>Troubleshooting</summary>

| Symptom | Fix |
|---|---|
| `externally-managed-environment` | you're outside the venv — `source .venv/bin/activate`, or just use `./go.sh` |
| `libGL.so.1: cannot open shared object file` | `sudo pacman -S --needed libglvnd` |
| `ffmpeg: error while loading shared libraries` | system ffmpeg is broken; the app falls back to the bundled binary. `python -m asciivideo --check-ffmpeg` to confirm |
| `python: command not found` | use `python3` |
| `Permission denied: ./go.sh` | `bash go.sh clip.mp4` |

</details>

> The CLI prints its status lines in Russian (`готово` = done, `звук: нет` = no audio).
> The code, docs and flags are in English.

## Usage

```bash
# 1. Just convert it: color + sound + source fps
python -m asciivideo clip.mp4

# 2. Cinematic look
python -m asciivideo clip.mp4 --charset matrix --contrast 1.3 --sharpen 0.4 --cols 140

# 3. Lightweight for social media
python -m asciivideo clip.mp4 --fps 30 --width 720 -o ascii.gif

# 4. Light theme
python -m asciivideo clip.mp4 --invert --background white --mono --mono-color '#111111'

# 5. Watch it in your terminal (Ctrl+C to stop)
python -m asciivideo clip.mp4 --play --cols 100

# 6. Batch: an entire folder
python -m asciivideo ./clips -o ./ascii --charset blocks --fps 24
```

### Recipes

| Goal | Flags |
|---|---|
| Dark footage stays readable | `--auto-levels --gamma 1.3` |
| Maximum detail | `--cols 200 --charset dense` |
| Solid silhouette / poster look | `--charset halfblocks` |
| Classic green-mono terminal | `--charset standard --mono --mono-color '#9dffb0'` |
| Crisp faces on black backgrounds | `--sharpen 0.5 --min-lum 0.06` |
| Tiny file for a chat preview | `--fps 12 --width 480 --crf 28` |
| Subject flies around the frame | `--crop 230,300,720,430` (or drop `--cols` for the full frame) |

## Charsets

| Name | Characters |
|---|---|
| `standard` | ` .:-=+*#%@` |
| `dense` | 70-level gradient, ` .'`^\",:;Il!i><~+_-?][}{1)(\|\\/tfjrxnuvczXY…@$` |
| `blocks` | ` ░▒▓█` |
| `halfblocks` | ` ▁▂▃▄▅▆▇█` |
| `matrix` | katakana + digits |
| `binary` | ` 01` |
| `dots` | ` .·•°◦●` |
| `minimal` | ` .:*#` |
| `light` | tuned for white backgrounds |

Custom ramp — space must be the darkest character:

```bash
python -m asciivideo clip.mp4 --chars " .oO@#"
```

## CLI reference

```
python -m asciivideo <file|dir> [-o OUTPUT]

Appearance
  --charset NAME          standard|dense|binary|blocks|halfblocks|matrix|dots|minimal|light
  --chars " .oO@"         custom character ramp
  --cols N                characters across (default 160; 0 = auto from --width)
  --width PX              output width in pixels (1280)
  --background C          black | white | #rrggbb
  --mono                  no color; --mono-color '#e8e8e8'
  --invert                invert luma (for light backgrounds)
  --contrast 1.0          contrast
  --brightness 1.0        brightness
  --gamma 1.0             gamma (>1 lifts shadows)
  --saturation 1.0        color saturation
  --sharpen 0.0           edge sharpening 0..1
  --min-lum 0.04          below this luma the cell stays empty
  --auto-levels           percentile luma stretch (rescues dark footage)
  --cell-aspect 2.1       character height/width ratio
  --font path.ttf         custom monospace font

Video & audio
  --fps 30                output fps (default: same as source)
  --crf 20                h264 quality (lower = better)
  --preset medium         ultrafast … veryslow
  --mute                  drop audio
  --seconds 5             trim to N seconds
  --crop X,Y,W,H          render only a region of the frame (source pixels)

Extra output
  --check-ffmpeg          show which ffmpeg is used and whether it works
  --play                  play in terminal instead of writing a file
  --txt                   also dump ASCII frames to .txt
  --ansi                  .txt with ANSI truecolor
  --info                  print video info and ffmpeg version
```

## Python API

```python
from asciivideo import convert, Style

style = Style(
    charset="halfblocks",
    cols=140,
    out_width=960,
    contrast=1.2,
    sharpen=0.3,
    background="black",
)

result = convert("clip.mp4", "clip_ascii.mp4", style, fps=30)
print(result.out_path, result.grid, result.frames)
```

Frames only — drop it into your own pipeline:

```python
import cv2
from asciivideo import AsciiRenderer, Style

renderer = AsciiRenderer(Style(cols=120))
cap = cv2.VideoCapture("clip.mp4")
ok, frame = cap.read()
renderer.setup(frame.shape[1], frame.shape[0])

while ok:
    img, lines = renderer.render(frame)   # img: RGB uint8, lines: list[str]
    print("\n".join(lines))
    ok, frame = cap.read()
```

## How it works

```
frame ──► downscale to cols×rows ──► luma (0.2126R+0.7152G+0.0722B)
                                          │
                     gamma / contrast / threshold
                                          │
                              luma → glyph lookup table
                                          │
      cell RGB ──► glyph mask (pre-baked) ─┴─► composite frame
                                          │
                        raw RGB pipe ──► ffmpeg ──► mp4 + source audio
```

1. **Grid.** The frame is resized to `cols × rows` cells with box averaging, so each
   cell keeps its true average color instead of one random pixel.
2. **Luma.** Rec. 709 weights, then optional gamma, contrast, brightness and a
   coincidence threshold to drop near-black noise.
3. **Glyph.** Luma indexes a ramp from space to `@` — precomputed as a 256-entry LUT.
4. **Color.** The cell's RGB becomes the glyph color, which is what keeps ASCII artwork
   colorful instead of gray.
5. **Composite.** Each glyph is rasterized once into an antialiased mask and stamped with
   `color × alpha + background × (1 − alpha)` — fully vectorized, no per-pixel Python.
6. **Mux.** Raw RGB frames stream into ffmpeg over a pipe; the source audio track is
   mapped in (`-map 1:a:0`), output is `h264 + aac` with `+faststart`.

**Performance** (2-core container, 120 cols): ~24 rendered frames per second, i.e. a
60-second 60 fps clip converts in about 2.5 minutes. Raise `--preset ultrafast` or lower
`--cols` to go faster.

## Project structure

```
ascii-video/
├── asciivideo/
│   ├── __main__.py      # python -m asciivideo
│   ├── cli.py           # argument parsing
│   ├── converter.py     # video → ASCII → video pipeline
│   ├── renderer.py      # core: frame → text / image
│   ├── charsets.py      # character ramps
│   ├── ffmpeg_tools.py  # ffmpeg pipe, audio muxing, gif/webm
│   ├── player.py        # --play terminal renderer
│   └── fonts/           # DejaVu Sans Mono (free license)
├── docs/
│   ├── preview.jpg      # before / after
│   └── demo.gif
├── samples/             # test clip (doves.mp4)
├── tests/test_smoke.py  # fast tests
├── go.sh                # one-command convert (Linux/macOS)
├── publish.sh           # publish to GitHub via browser login (no tokens)
├── install.bat          # Windows one-click setup
├── convert.bat          # Windows: drag & drop a video
├── .github/workflows/ci.yml
├── pyproject.toml
└── requirements.txt
```

## Tests

```bash
pip install pytest
pytest -q
```

CI runs the test suite plus a real 1-second conversion on Python 3.10 and 3.12 for every
push (`.github/workflows/ci.yml`). The suite needs no ffmpeg and finishes in under a second.

## Roadmap

- [ ] GPU rendering path (CuPy) for 4K sources
- [ ] Multi-threaded rendering (currently single-process)
- [ ] Live screen-capture mode (`--screen`)
- [ ] Dithering modes (Floyd–Steinberg, Bayer) before glyph selection
- [ ] Subtitle/SRT burn-in support

## Contributing

Issues and PRs are welcome. Keep it boring: one feature per PR, tests for the renderer,
`ruff check asciivideo --select E,F,W` clean.

```bash
pip install -e ".[dev]"
ruff check asciivideo
pytest -q
```

## License

MIT — do whatever you want, just keep the copyright notice. See [LICENSE](LICENSE).
The bundled [DejaVu Sans Mono](https://dejavu-fonts.github.io/License.html) font keeps its
own free license.

## Acknowledgements

Idea and reference — a recording of a terminal ASCII animation. Built with OpenCV,
Pillow and ffmpeg.

---

If this saved you an evening, a ⭐ helps other people find it.
