# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3", "scipy"]
# ///
"""The sheet the spine is: the signal's print (print.py) is on a sheet of paper that was folded and crushed and
smoothed out again, lying on the linen, its creases crisp and its facets catching the light, its edge lifted off the
linen where the folds hold it up, so its shadow on the linen comes and goes along it (sheet_render.py).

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
from scipy.spatial import Delaunay

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WIDTH, LENGTH, PERIOD = 153, 1600, 400
HEAD, FOOT = 200, 200
DENSITY = 3
# The sheet's right edge, from the spine's left, and how far past the spine its shadow is drawn. Its other edges run
# off the screen.
EDGE, SPILL = 149, 32
# The crumple: about how far apart the facets' corners are, in px, and how far up or down each is pushed.
FACET, CRUMPLE = 400 / 30, 1.5
# The folds: one down the middle of the sheet, a valley, and one across it every PERIOD px, a ridge, each as steep as
# this, so the sheet stands up off the linen towards its edge and along its folds.
VALLEY, RIDGE = 0.055, 3.2
# Close to each fold the paper is bent sharply, as a pressed crease is: down into the valley and up to the ridge, this
# far, within this many px of it.
CREASE, CREASE_REACH = 1.8, 9
# The paper, and the light: the room's, and a low sun from up and to the left of the screen, small, so the facets and
# the shadow on the linen are crisp.
PAPER = "#f2efe8"
ROOM, SUN, SUN_ANGLE = 0.8, 1.5, 2.5
SUN_FROM = (-0.75, 0.5, 0.55)
# How far the picture is stopped down, so the paper's flat white sits a little under white and its facets show.
EXPOSURE = -0.05
# A photograph's grain, as a part of each pixel's light, and how soft its lens is, in rendered px.
GRAIN, SOFT = 0.025, 0.5


def linear(hex_colour):
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def crumpled():
    """The sheet as facets: corners scattered over one PERIOD of it and repeated down past both its ends, with rows of
    them down the folds so the folds are straight creases, each pushed up off the linen by the folds and the crumple.
    Returns the corners (x, y down and negative, z up off the linen) and the facets, as corner numbers."""
    rng = np.random.default_rng(11)
    left = -12
    step = PERIOD / 60
    across = np.arange(left + FACET / 2, EDGE, FACET)
    down = np.arange(0, PERIOD, FACET)
    gx, gy = np.meshgrid(across, down)
    points = np.stack([gx.ravel(), gy.ravel()], 1) + rng.uniform(-0.38, 0.38, (gx.size, 2)) * FACET
    middle, ridge = EDGE / 2, PERIOD / 2
    points = points[(np.abs(points[:, 0] - middle) > 3) & (np.abs(points[:, 1] - ridge) > 3) & (points[:, 0] < EDGE - 3) & (points[:, 0] > left + 2)]
    rows = np.arange(0, PERIOD, step)
    lines = [np.stack([np.full_like(rows, x), rows], 1) for x in (left, middle, EDGE)]
    cross = np.arange(left, EDGE, step)
    lines.append(np.stack([np.append(cross, EDGE), np.full(len(cross) + 1, ridge)], 1))
    points = np.concatenate([points, *lines])
    noise = rng.normal(0, CRUMPLE, len(points))
    # The creases stay straight: their corners are pushed only a little.
    on_fold = (np.abs(points[:, 0] - middle) < 0.5) | (np.abs(points[:, 1] - ridge) < 0.5)
    noise[on_fold] *= 0.3
    from_valley, from_ridge = np.abs(points[:, 0] - middle), np.abs(points[:, 1] - ridge)
    height = VALLEY * from_valley + RIDGE * (1 - from_ridge / ridge) + noise
    height += CREASE * (np.clip(1 - from_ridge / CREASE_REACH, 0, 1) - np.clip(1 - from_valley / CREASE_REACH, 0, 1))
    # Repeated down the length, from a period above its top to one past its foot.
    repeats = range(-1, LENGTH // PERIOD + 2)
    every = np.concatenate([np.column_stack([points[:, 0], -(points[:, 1] + k * PERIOD), height]) for k in repeats])
    every[:, 2] -= every[:, 2].min()
    facets = Delaunay(every[:, :2]).simplices
    return every, facets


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
    corners, facets = crumpled()
    with tempfile.TemporaryDirectory() as work:
        spec = {"width": WIDTH, "length": LENGTH, "period": PERIOD, "density": DENSITY, "edge": EDGE, "spill": SPILL}
        spec |= {"samples": args.samples, "paper": linear(PAPER), "room": ROOM, "sun": SUN, "sun_angle": SUN_ANGLE, "sun_from": SUN_FROM, "exposure": EXPOSURE}
        spec |= {"corners": corners.round(3).tolist(), "facets": facets.tolist()}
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
