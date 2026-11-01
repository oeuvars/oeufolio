# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3"]
# ///
"""The sheet the spine is: the signal's print (print.py) is on a sheet of paper that was folded and crushed and
opened out again, lying on the linen: straight creases across it, each panel between them flat and catching the light
its own way, and its edge lifted off the linen in straight runs where the folds hold it up, so its shadow on the linen
widens and narrows in straight runs, kinked where a crease meets the edge (sheet_render.py).

    uv run studio/signal/sheet.py [--samples 256] [--proof DIR]

The sheet is modelled here and rendered LENGTH px tall for a spine WIDTH px wide, and cut in three, so the page can
stand it in a spine of any height: public/objects/spine-sheet-head.webp, its top HEAD px; spine-sheet-middle.webp,
PERIOD px from its middle, for the page to repeat down the spine between the two, the sheet's folds and crumples
repeating every PERIOD px; and spine-sheet-foot.webp, its last FOOT px. The pictures are the paper, lit, which the
page multiplies the print onto, and past the sheet's edge, EDGE px from its left, SPILL px of its shadow on the linen,
transparent but for that.
"""

import argparse
import json
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WIDTH, LENGTH, PERIOD = 153, 1600, 400
HEAD, FOOT = 200, 200
DENSITY = 3
# The sheet's right edge, from the spine's left, and how far past the spine its shadow is drawn. Its other edges run
# off the screen.
EDGE, SPILL = 149, 32
# The sheet is a fine grid of corners STEP px apart, each lifted off the linen by the folds; each square of it is flat,
# so a fold, where the lift turns, is a straight crisp crease.
STEP = 0.5
# The folds. Down the middle of the sheet a valley, rising this steeply to each side, so the sheet stands up off the
# linen towards its edge. Across it every PERIOD px a ridge, rising this steeply to it from halfway between.
VALLEY, RIDGE = 0.05, 0.016
# And in each PERIOD px of it, CREASES more folds, straight across it at a slant, each a ridge or a valley this steep
# within its reach of it (in px), and no more than RISE px high.
CREASES, CREASE_SLOPE, CREASE_REACH, RISE = 6, (0.12, 0.22), (12, 40), 4.0
# The paper, and the light: the room's, and a low sun from up and to the left of the screen, as wide as a window seen
# from across a room, so the shadow on the linen is dark and sharp where the sheet lies on it and paler and softer
# where its edge stands up off it.
PAPER = "#f2efe8"
ROOM, SUN, SUN_ANGLE = 0.7, 1.8, 6
SUN_FROM = (-0.75, 0.5, 0.55)
# How far the picture is stopped down, so the paper's flat white sits a little under white and its facets show.
EXPOSURE = -0.2
# A photograph's grain, as a part of each pixel's light, and how soft its lens is, in rendered px.
GRAIN, SOFT = 0.025, 0.5


def linear(hex_colour):
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def folded():
    """The sheet's lift off the linen at each corner of its grid, rows down it from a little above its top to a little
    past its foot, columns across it from a little past the screen's left edge to its own edge. The folds repeat every
    PERIOD px down it."""
    rng = np.random.default_rng(5)
    xs = np.arange(-12, EDGE + STEP / 2, STEP)
    ys = np.arange(-12, LENGTH + 12 + STEP / 2, STEP)  # down the sheet
    x, y = np.meshgrid(xs, ys)
    middle = EDGE / 2
    lift = VALLEY * np.abs(x - middle) + RIDGE * np.abs((y % PERIOD) - PERIOD / 2)
    for _ in range(CREASES):
        at = (rng.uniform(0, EDGE), rng.uniform(0, PERIOD))
        slant = np.radians(rng.uniform(-50, 50))
        reach = rng.uniform(*CREASE_REACH)
        slope = min(rng.uniform(*CREASE_SLOPE), RISE / reach) * rng.choice((-1, 1))
        for k in range(-2, LENGTH // PERIOD + 3):
            off = -np.sin(slant) * (x - at[0]) + np.cos(slant) * (y - at[1] - k * PERIOD)
            lift += slope * np.clip(reach - np.abs(off), 0, None)
    return xs, ys, (lift - lift.min()).astype(np.float32)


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
    xs, ys, lift = folded()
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
        image.save(os.path.join(target, "spine-sheet.png"))
    mid = (LENGTH - PERIOD) // 2
    for name, (top, bottom) in (("head", (0, HEAD)), ("middle", (mid, mid + PERIOD)), ("foot", (LENGTH - FOOT, LENGTH))):
        image.crop((0, top * DENSITY, (WIDTH + SPILL) * DENSITY, bottom * DENSITY)).save(os.path.join(target, f"spine-sheet-{name}.webp"), lossless=True, quality=100, method=6)
    print("sheet", image.size)


if __name__ == "__main__":
    main()
