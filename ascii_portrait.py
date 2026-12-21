#!/usr/bin/env python3
"""
Animated ASCII close-up portrait video, made with pure Python code.

Thousands of coloured ASCII characters ( .:-=+*#%@ ) fly in from all
directions and slowly join together to form the portrait, then keep
moving with a gentle breathing wave.

Usage:
    python3 ascii_portrait.py photo.jpg
    python3 ascii_portrait.py photo.jpg -o portrait.mp4 --duration 10

Requirements: Python 3, pillow, numpy, and ffmpeg on your PATH.
The output video has no audio track, so you can add any song later
(for example, from Instagram's audio library when posting a reel).
"""

import argparse
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

RAMP = " .:-=+*#%@"

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",  # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",                          # macOS
    "C:/Windows/Fonts/consolab.ttf",                            # Windows
    "C:/Windows/Fonts/consola.ttf",
]


def load_font(size=11):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def centre_crop_to_aspect(im, width, height):
    """Crop the middle of the photo so it matches the video's shape."""
    target = width / height
    w, h = im.size
    if w / h > target:  # too wide
        new_w = int(h * target)
        left = (w - new_w) // 2
        return im.crop((left, 0, left + new_w, h))
    new_h = int(w / target)  # too tall
    top = (h - new_h) // 2
    return im.crop((0, top, w, top + new_h))


def build_portrait(args):
    width, height = args.width, args.height
    fps, duration = args.fps, args.duration
    frames = int(fps * duration)
    cols, rows = args.cols, args.rows

    im = Image.open(args.input).convert("RGB")
    if args.crop:
        x, y, w, h = (int(v) for v in args.crop.split(","))
        im = im.crop((x, y, x + w, y + h))
    else:
        im = centre_crop_to_aspect(im, width, height)
    crop = im.resize((width, height), Image.LANCZOS)
    crop = ImageEnhance.Color(crop).enhance(1.25)
    crop = ImageEnhance.Contrast(crop).enhance(1.08)
    arr = np.asarray(crop).astype(np.float32)

    # Sample the colour at the centre of every character cell.
    ys = ((np.arange(rows) + 0.5) * height / rows).astype(int)
    xs = ((np.arange(cols) + 0.5) * width / cols).astype(int)
    colours = arr[np.ix_(ys, xs)].reshape(-1, 3)
    luminance = (0.299 * colours[:, 0] + 0.587 * colours[:, 1]
                 + 0.114 * colours[:, 2]) / 255.0
    glyph_index = np.clip((luminance * (len(RAMP) - 1)).astype(int),
                          0, len(RAMP) - 1)
    # Boost colour so the characters read clearly on black.
    colours = np.clip((colours - 40) * 1.55 + 70, 0, 255)

    # Where each character belongs (target) and where it flies in from.
    tx = np.tile(xs, rows).astype(np.float32)
    ty = np.repeat(ys, cols).astype(np.float32)
    rng = np.random.default_rng(args.seed)
    n = len(tx)
    angle = rng.random(n) * 2 * np.pi
    radius = 300 + rng.random(n) * 700
    sx = width / 2 + np.cos(angle) * radius
    sy = height / 2 + np.sin(angle) * radius
    delay = rng.random(n) * 0.30

    # One small alpha mask per glyph in the ramp.
    font = load_font(11)
    masks = []
    for ch in RAMP:
        mask_img = Image.new("L", (9, 11), 0)
        ImageDraw.Draw(mask_img).text((0, -1), ch, fill=255, font=font)
        masks.append(np.asarray(mask_img).astype(np.float32) / 255.0)

    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
         "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "20", "-preset", "veryfast",
         "-movflags", "+faststart", args.output],
        stdin=subprocess.PIPE)

    bg = np.zeros((height, width, 3), dtype=np.float32)
    bg[:] = [5, 5, 10]
    frame = bg.copy()

    for fi in range(frames):
        t = fi / fps
        # Characters fly in over the first ~5 seconds, each with its
        # own small delay, easing out as it lands.
        p = np.clip(((t - 0.3) / 4.6 - delay) / 0.70, 0, 1)
        ease = 1 - (1 - p) ** 3
        # Breathing wave once landed.
        wave_x = np.sin(tx * 0.035 + ty * 0.02 + t * 2.6) * 2.2 * ease
        wave_y = np.cos(tx * 0.025 - ty * 0.03 + t * 2.1) * 2.0 * ease
        px = sx + (tx - sx) * ease + wave_x
        py = sy + (ty - sy) * ease + wave_y

        frame = bg + (frame - bg) * 0.55  # soft motion trails
        xi = np.clip((px - 4).astype(int), 0, width - 9)
        yi = np.clip((py - 5).astype(int), 0, height - 11)
        pulse = 0.88 + 0.18 * np.sin(t * 2.6 + tx * 0.02 + ty * 0.015)
        c = np.clip(colours * pulse[:, None] * (0.35 + 0.75 * ease)[:, None],
                    0, 255)

        for gi, mask in enumerate(masks):
            if RAMP[gi] == " ":
                continue
            sel = np.where(glyph_index == gi)[0]
            if len(sel) == 0:
                continue
            for dy in range(11):
                for dx in range(9):
                    a = mask[dy, dx]
                    if a < 0.08:
                        continue
                    xx = xi[sel] + dx
                    yy = yi[sel] + dy
                    frame[yy, xx] = frame[yy, xx] * (1 - a) + c[sel] * a

        proc.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit("ffmpeg failed - is it installed and on your PATH?")
    print(f"Done: {args.output} ({os.path.getsize(args.output)} bytes)")


def main():
    parser = argparse.ArgumentParser(
        description="Turn a photo into an animated ASCII portrait video.")
    parser.add_argument("input", help="path to your photo (jpg/png)")
    parser.add_argument("-o", "--output", default="ascii-portrait.mp4",
                        help="output video path (default: ascii-portrait.mp4)")
    parser.add_argument("--duration", type=float, default=10,
                        help="video length in seconds (default: 10)")
    parser.add_argument("--fps", type=int, default=24,
                        help="frames per second (default: 24)")
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--height", type=int, default=960)
    parser.add_argument("--cols", type=int, default=96,
                        help="characters across (default: 96)")
    parser.add_argument("--rows", type=int, default=128,
                        help="characters down (default: 128)")
    parser.add_argument("--crop", default=None,
                        help="optional close-up crop as x,y,width,height "
                             "in photo pixels (default: centre crop)")
    parser.add_argument("--seed", type=int, default=11,
                        help="random seed for the fly-in (default: 11)")
    args = parser.parse_args()
    build_portrait(args)


if __name__ == "__main__":
    main()
