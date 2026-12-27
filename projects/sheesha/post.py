"""Finishing: upscale, whip-pan transitions, soft glow, encode.  python3 post.py FRAMES_DIR AUDIO OUT.mp4"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

W, H, FPS, BPM, N = 1080, 1920, 24, 84, 514
# beat of the cut -> direction of the whip (dx, dy). The last one joins the end card to the opening.
WHIPS = {2: (-1, 0), 6: (1, 0), 10: (-1, 0), 14: (0, 1), 18: (1, 0), 22: (-1, 0), 28: (0, -1), 30: (1, 0)}
HARD = [3.9, 7.9, 12, 16, 20, 25, 26.2]
SPAN = 3


def first_frame(beat):
    return int(np.ceil(beat * 60 / BPM * FPS - 1e-6))


def shift_blur(im, axis, offset, length):
    """Slide an image that repeats as a mirror, with motion blur along the same axis."""
    n = im.shape[axis]
    k = max(1, int(length))
    acc = np.zeros(im.shape, np.float32)
    steps = min(k, 160)
    for s in np.linspace(-.5, .5, steps):
        idx = (np.arange(n) + int(offset + s * k)) % (2 * n)
        idx = np.where(idx >= n, 2 * n - 1 - idx, idx)
        acc += np.take(im, idx, axis)
    return acc / steps


def main(src, audio, out):
    src = Path(src)
    whip = {}
    for b, d in WHIPS.items():
        c = first_frame(b)
        for j in range(-SPAN, SPAN):
            whip[(c + j) % N] = (d, (j + SPAN + .5) / (2 * SPAN))
    hard = {first_frame(b): 1 for b in HARD}
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", audio, "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-profile:v", "high",
                           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709",
                           "-c:a", "aac", "-b:a", "256k", "-t", f"{N / FPS:.4f}", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    yy, xx = np.mgrid[0:H, 0:W]
    vig = 1 - .16 * np.clip(np.hypot((xx - W / 2) / W, (yy - H / 2) / H * 1.1) - .35, 0, 1)[..., None] / .4
    for f in range(N):
        im = Image.open(src / f"{f:04d}.png").convert("RGB").resize((W, H), Image.LANCZOS)
        im = im.filter(ImageFilter.UnsharpMask(1.4, 55, 2))
        a = np.asarray(im, np.float32)
        glow = im.resize((W // 6, H // 6)).point(lambda v: max(0, v - 190) * 3).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR)
        a = a + .13 * np.asarray(glow, np.float32)
        a *= vig
        if f in whip:
            (dx, dy), p = whip[f]
            axis, sign = (1, dx) if dx else (0, dy)
            size = a.shape[axis]
            speed = np.sin(np.pi * p) ** 2
            travel = (p ** 3 * 4 if p < .5 else -(1 - p) ** 3 * 4) * size * .8           # accelerate out, settle in
            a = shift_blur(a, axis, sign * travel, speed * size * .42)
            a *= 1 + .12 * speed
        elif f in hard or f - 1 in hard:
            a *= 1.16 if f in hard else 1.06                                              # tiny flash on hard cuts
        ff.stdin.write(np.clip(a, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print("Saved", out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
