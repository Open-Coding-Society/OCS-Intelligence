"""Render the mastermac's (#0) live wallpaper: a seamless, minimalist loop.

Near-black (Catppuccin Mocha crust) with three soft fields of light, peach (the OCS orange),
mauve and sapphire, drifting slowly on closed paths. Every motion completes a whole number
of cycles in LOOP seconds, so the last frame runs into the first with no jump. A fixed
film grain dithers the dark gradients so they don't band. No text, no shapes.

Hanabi (a GNOME Shell extension) plays it behind the desktop; see tasks/desktop_look.yml.

    uv run --with numpy --with imageio-ffmpeg python3 scripts/visuals/mastermac_live_wallpaper.py
    -> infra/macmini/ansible/files/desktop/ocs-live-wallpaper.mp4   (the loop, H.264)
    -> infra/macmini/ansible/files/desktop/ocs-live-wallpaper.png   (frame 0: lock screen, fallback)
"""
import math
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np

DIR = Path(__file__).resolve().parents[2] / "infra/macmini/ansible/files/desktop"
MP4, PNG = DIR / "ocs-live-wallpaper.mp4", DIR / "ocs-live-wallpaper.png"

W, H = 1920, 1080          # output: the room monitor's mode
SW, SH = 960, 540          # computed at half size; the fields are smooth, ffmpeg upscales
FPS, LOOP = 24, 40         # 40 s loop
GRAIN = 5                  # ffmpeg noise strength (fixed pattern, not per frame)


def hexrgb(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32) / 255


CRUST = hexrgb("#11111b")
# colour, strength, size (fraction of width), centre, drift radius (x, y), cycles per loop (x, y), phase
FIELDS = [
    (hexrgb("#fab387"), 0.30, 0.34, (0.70, 0.62), (0.13, 0.10), (1, 2), 0.0),   # peach
    (hexrgb("#cba6f7"), 0.24, 0.40, (0.32, 0.38), (0.12, 0.12), (1, 1), 2.1),   # mauve
    (hexrgb("#74c7ec"), 0.16, 0.30, (0.52, 0.80), (0.18, 0.06), (2, 1), 4.2),   # sapphire
]

yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
xx /= SW
yy /= SW                    # same unit on both axes, so the fields stay round
vignette = 1 - 0.35 * (((xx - 0.5) / 0.75) ** 2 + ((yy - SH / SW / 2) / 0.6) ** 2)
vignette = np.clip(vignette, 0, 1)[..., None]


def frame(t: float) -> np.ndarray:
    """RGB float image (SH, SW, 3) at loop time t in [0, 1)."""
    img = np.broadcast_to(CRUST, (SH, SW, 3)).copy()
    for i, (col, k, size, (cx, cy), (rx, ry), (fx, fy), ph) in enumerate(FIELDS):
        a = 2 * math.pi * t
        x = cx + rx * math.sin(fx * a + ph)
        y = (cy + ry * math.cos(fy * a + ph * 0.7)) * SH / SW
        breathe = 1 + 0.12 * math.sin(a * (i + 1) + ph)          # whole cycles: loops cleanly
        d2 = (xx - x) ** 2 + (yy - y) ** 2
        img += col * (k * breathe * np.exp(-d2 / (2 * size * size * 0.25)))[..., None]
    # soft-clip so overlapping fields don't burn out, then darken the corners
    img = 1 - np.exp(-img * 1.15)
    return np.clip(img * vignette, 0, 1)


def to16(img: np.ndarray) -> bytes:
    return (img * 65535 + 0.5).astype("<u2").tobytes()


def main() -> None:
    n = FPS * LOOP
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    common = ["-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{SW}x{SH}"]
    scale = f"scale={W}:{H}:flags=lanczos,noise=alls={GRAIN}"   # no 't' flag: grain stays put
    enc = subprocess.Popen(
        [ff, "-y", "-loglevel", "error", *common, "-r", str(FPS), "-i", "-",
         "-vf", scale + ",format=yuv420p", "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
         "-preset", "slow", "-crf", "20", "-g", str(FPS * 4), "-movflags", "+faststart", "-an", str(MP4)],
        stdin=subprocess.PIPE)
    for i in range(n):
        enc.stdin.write(to16(frame(i / n)))
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed (video)")
    subprocess.run([ff, "-y", "-loglevel", "error", *common, "-i", "-", "-vf", scale,
                    "-frames:v", "1", str(PNG)], input=to16(frame(0.0)), check=True)
    print(f"wrote {MP4} ({MP4.stat().st_size / 1e6:.1f} MB, {n} frames) and {PNG.name}")


if __name__ == "__main__":
    main()
