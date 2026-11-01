# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3"]
# ///
"""The sheet the spine is: the signal's print (print.py) is on a sheet of paper that was folded and opened out again,
lying on the linen (sheet_render.py). It was folded straight, down its middle and across it every PERIOD px, so it lies
nearly flat, its edge lifted a little and evenly off the linen and its shadow there a near-straight band, widest where
a fold across it holds the edge up. Each fold is a crisp crease with small creases crowding it, as a pressed fold
leaves, and along it the ink is cracked and scratched off the paper's white.

    uv run studio/signal/sheet.py [--samples 256] [--proof DIR]

The sheet runs off the screen at its top and foot, so it is the same all down: it is rendered three PERIODs tall for a
spine WIDTH px wide and its middle PERIOD cut out, for the page to repeat down the whole spine. Writes
public/objects/spine-sheet.webp, the paper, lit, which the page multiplies the print onto, and past the sheet's edge,
EDGE px from its left, SPILL px of its shadow on the linen, transparent but for that; and spine-sheet-wear.webp, the
cracks and scratches along the folds, which the page lays over the print.
"""

import argparse
import json
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WIDTH, PERIOD = 153, 400
LENGTH = 3 * PERIOD
DENSITY = 3
# The sheet's right edge, from the spine's left, and how far past the spine its shadow is drawn. Its other edges run
# off the screen.
EDGE, SPILL = 149, 32
# The sheet is a fine grid of corners STEP px apart, each lifted off the linen by the folds; each square of it is flat,
# so a fold, where the lift turns, is a straight crisp crease.
STEP = 0.5
# The folds, straight. Down the middle of the sheet a valley, rising this steeply to each side; across it every PERIOD
# px a ridge, rising this steeply to it; each pressed sharp, this much steeper within CREASE_REACH px of it.
VALLEY, RIDGE = 0.075, 0.008
CREASE, CREASE_REACH = 0.18, 3
# The sheet does not lie quite flat between its folds: it rolls this many px up and down along its edge, slowly.
ROLL = 0.7
# The small creases a pressed fold leaves crowding it: so many to a PERIOD of each fold, so long, so far from the fold
# at most, and each a little ridge or valley so steep within its reach.
WRINKLES, WRINKLE_LENGTH, WRINKLE_FROM, WRINKLE_SLOPE, WRINKLE_REACH = 14, (8, 34), 7, (0.12, 0.3), (0.6, 1.6)
# The paper, and the light: the room's, and a low sun from up and to the left of the screen, as wide as a window seen
# from across a room, so the shadow on the linen is dark and sharp where the sheet lies on it and paler and softer
# where its edge stands up off it.
PAPER = "#f2efe8"
ROOM, SUN, SUN_ANGLE = 0.7, 1.8, 6
SUN_FROM = (-0.75, 0.5, 0.55)
# How far the picture is stopped down, so the paper's flat white sits a little under white and its creases show.
EXPOSURE = -0.2
# A photograph's grain, as a part of each pixel's light, and how soft its lens is, in rendered px.
GRAIN, SOFT = 0.025, 0.5
# The wear along the folds: the crack down each, how much of the ink it takes off, and the scratches beside it, so
# many to a PERIOD of each fold, so long, so far from it at most.
CRACK, SCRATCHES, SCRATCH_LENGTH, SCRATCH_FROM = 0.75, 26, (2, 10), 6
WEAR_WHITE = (232, 229, 222)


def linear(hex_colour):
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def along_folds(rng, count, reach, length, slant):
    """Short strokes beside the folds, so many to a PERIOD of each: their middles within `reach` px of a fold, their
    lengths in `length`, each turned off the fold's line by up to `slant` degrees. Each is (middle x, middle y, angle,
    length), y down the sheet within one PERIOD, the angle from across the sheet."""
    strokes = []
    for _ in range(count):
        # Down the middle fold.
        strokes.append((EDGE / 2 + rng.normal(0, reach / 2), rng.uniform(0, PERIOD), 90 + rng.uniform(-slant, slant), rng.uniform(*length)))
        # Across the sheet, on the fold there.
        strokes.append((rng.uniform(0, EDGE), PERIOD / 2 + rng.normal(0, reach / 2), rng.uniform(-slant, slant), rng.uniform(*length)))
    return strokes


def folded(rng):
    """The sheet's lift off the linen at each corner of its grid, rows down it from a little above its top to a little
    past its foot, columns across it from a little past the screen's left edge to its own edge. It repeats every
    PERIOD px down."""
    xs = np.arange(-12, EDGE + STEP / 2, STEP)
    ys = np.arange(-12, LENGTH + 12 + STEP / 2, STEP)  # down the sheet
    x, y = np.meshgrid(xs, ys)
    from_valley, from_ridge = np.abs(x - EDGE / 2), np.abs((y % PERIOD) - PERIOD / 2)
    lift = VALLEY * from_valley + RIDGE * (PERIOD / 2 - from_ridge)
    lift += CREASE * (np.clip(CREASE_REACH - from_ridge, 0, None) - np.clip(CREASE_REACH - from_valley, 0, None))
    phase = rng.uniform(0, 2 * np.pi, 2)
    turn = 2 * np.pi * y / PERIOD
    lift += ROLL * (x / EDGE) * (np.sin(turn + phase[0]) + 0.5 * np.sin(2 * turn + phase[1]))
    for mx, my, angle, length in along_folds(rng, WRINKLES, WRINKLE_FROM, WRINKLE_LENGTH, 12):
        a = np.radians(angle)
        direction = np.array([np.cos(a), np.sin(a)])
        slope = rng.uniform(*WRINKLE_SLOPE) * rng.choice((-1, 1))
        reach = rng.uniform(*WRINKLE_REACH)
        for k in range(-1, LENGTH // PERIOD + 2):
            dx, dy = x - mx, y - my - k * PERIOD
            t = np.clip(dx * direction[0] + dy * direction[1], -length / 2, length / 2)
            distance = np.hypot(dx - t * direction[0], dy - t * direction[1])
            lift += slope * np.clip(reach - distance, 0, None)
    return xs, ys, (lift - lift.min()).astype(np.float32)


def worn(rng):
    """The wear along the folds, PERIOD px of it: the paper's white where the ink has cracked off down each fold, in a
    broken line, and in scratches beside it. Drawn at four times the picture's density and brought down."""
    up = DENSITY * 4
    w, h = (WIDTH + SPILL) * up, PERIOD * up
    # Drawn three PERIODs tall and folded onto the middle one, so what crosses its top or foot comes back round.
    sheet = Image.new("L", (w, 3 * h))
    draw = ImageDraw.Draw(sheet)

    def stroke(x0, y0, x1, y1, width, strength):
        for k in range(3):
            draw.line([(x0 * up, (y0 + k * PERIOD) * up), (x1 * up, (y1 + k * PERIOD) * up)], fill=int(255 * strength), width=max(1, round(width * up)))

    # The cracks: down each fold, in short runs that wander a little, with gaps.
    for horizontal in (False, True):
        at = 0.0
        span = EDGE if horizontal else PERIOD
        while at < span:
            run = rng.uniform(3, 16)
            if rng.random() < 0.75:
                off = rng.normal(0, 0.25, 2)
                width, strength = rng.uniform(0.25, 0.6), CRACK * rng.uniform(0.5, 1)
                if horizontal:
                    stroke(at, PERIOD / 2 + off[0], min(at + run, EDGE), PERIOD / 2 + off[1], width, strength)
                else:
                    stroke(EDGE / 2 + off[0], at, EDGE / 2 + off[1], at + run, width, strength)
            at += run + rng.uniform(0.5, 4)
    for mx, my, angle, length in along_folds(rng, SCRATCHES, SCRATCH_FROM, SCRATCH_LENGTH, 25):
        a = np.radians(angle)
        dx, dy = np.cos(a) * length / 2, np.sin(a) * length / 2
        stroke(mx - dx, my - dy, mx + dx, my + dy, rng.uniform(0.15, 0.35), rng.uniform(0.2, 0.55))
    marks = np.asarray(sheet, dtype=np.float32).reshape(3, h, w).max(axis=0)
    # Only on the sheet, not past its edge.
    marks[:, int(EDGE * up) :] = 0
    alpha = Image.fromarray(marks.astype(np.uint8)).resize((w // 4, h // 4), Image.LANCZOS)
    # The paper's white as it shows lit on the page, a little under the paper's own.
    paper = Image.new("RGB", alpha.size, WEAR_WHITE)
    paper.putalpha(alpha)
    return paper


def photographed(image):
    """The render as a photograph of it: a lens's softness over it and film's grain in it."""
    rgba = np.asarray(image, dtype=np.float32) / 255
    alpha = rgba[..., 3:]
    lit = Image.fromarray((rgba[..., :3] * alpha * 255).astype(np.uint8))
    held = Image.fromarray((alpha[..., 0] * 255).astype(np.uint8))
    lit, held = (np.asarray(im.filter(ImageFilter.GaussianBlur(SOFT)), dtype=np.float32) / 255 for im in (lit, held))
    held = held[..., None]
    colour = np.where(held > 0, lit / np.maximum(held, 1e-4), 0)
    rng = np.random.default_rng(7)
    grain = Image.fromarray(((rng.standard_normal(colour.shape[:2]) * 0.25 + 0.5).clip(0, 1) * 255).astype(np.uint8))
    grain = (np.asarray(grain.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32) / 255 - 0.5) * 4
    colour = (colour * (1 + GRAIN * grain[..., None])).clip(0, 1)
    return Image.fromarray((np.concatenate([colour, held], axis=2) * 255).round().astype(np.uint8), "RGBA")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=256)
    parser.add_argument("--proof")
    args = parser.parse_args()
    rng = np.random.default_rng(5)
    xs, ys, lift = folded(rng)
    with tempfile.TemporaryDirectory() as work:
        spec = {"width": WIDTH, "length": LENGTH, "period": PERIOD, "density": DENSITY, "edge": EDGE, "spill": SPILL}
        spec |= {"samples": args.samples, "paper": linear(PAPER), "room": ROOM, "sun": SUN, "sun_angle": SUN_ANGLE, "sun_from": SUN_FROM, "exposure": EXPOSURE}
        spec |= {"xs": [float(xs[0]), float(xs[-1]), len(xs)], "ys": [float(ys[0]), float(ys[-1]), len(ys)]}
        lift.tofile(os.path.join(work, "lift.f32"))
        with open(os.path.join(work, "spec.json"), "w") as out:
            json.dump(spec, out)
        subprocess.run(["blender", "-b", "--factory-startup", "-P", os.path.join(HERE, "sheet_render.py"), "--", work], check=True, stdout=subprocess.DEVNULL)
        image = photographed(Image.open(os.path.join(work, "sheet.png")).convert("RGBA"))
    target = args.proof or os.path.join(ROOT, "public", "objects")
    os.makedirs(target, exist_ok=True)
    if args.proof:
        image.save(os.path.join(target, "spine-sheet-whole.png"))
    image.crop((0, PERIOD * DENSITY, (WIDTH + SPILL) * DENSITY, 2 * PERIOD * DENSITY)).save(os.path.join(target, "spine-sheet.webp"), lossless=True, quality=100, method=6)
    worn(rng).save(os.path.join(target, "spine-sheet-wear.webp"), lossless=True, quality=100, method=6)
    print("sheet", image.size)


if __name__ == "__main__":
    main()
