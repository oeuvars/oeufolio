# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3"]
# ///
"""The sheet the spine is: the signal's print (print.py) is on a sheet of paper that was folded and opened out again,
lying on the linen (sheet_render.py). Its right edge is a fold: the sheet was folded back under itself there, straight down its
length, so the edge is the paper's bend, rounded over and standing a few px off the linen, the sheet swelling up to it
as a fold springs open a little, and its shadow on the linen a straight band. Round the bend, where the print is
stretched over it, the ink has split down a hairline of the paper's white, chipped here and there. Nothing else
creases or marks the sheet.

    uv run studio/signal/sheet.py [--samples 256] [--proof DIR]

The sheet runs off the screen at its top and foot, so it is the same all down: it is rendered three PERIODs tall for a
spine WIDTH px wide and its middle PERIOD cut out, for the page to repeat down the whole spine. Writes
public/objects/spine-sheet.webp, the paper, lit, which the page multiplies the print onto, and past the sheet's edge,
EDGE px from its left, SPILL px of its shadow on the linen, transparent but for that; and spine-sheet-wear.webp, the
the crack along the folded edge, which the page lays over the print.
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
WIDTH, PERIOD = 153, 400
LENGTH = 3 * PERIOD
DENSITY = 3
# The sheet's right edge, from the spine's left, and how far past the spine its shadow is drawn. Its other edges run
# off the screen.
EDGE, SPILL = 149, 32
# The sheet is a grid of corners STEP px apart, and BEND px apart round the fold, each lifted off the linen.
STEP, BEND = 0.5, 0.1
# The fold: the bend's radius, so the folded edge stands twice that off the linen; how high the doubled sheet lies
# away from the fold, and how far in from the edge it swells up to the bend, as a fold springs open a little.
RADIUS, FLAT, SWELL = 2.6, 0.6, 34
# The sheet does not lie quite flat: its swell to the fold rolls this many px up and down along it, slowly.
ROLL = 0.35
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
# The crack round the bend, as a folded print's is (Pinterest pin 784963410091634698): one unbroken hairline of the
# paper's white where the ink split, CRACK px wide on average, its width and its strength wandering slowly along it, and
# here and there a chip, a flake of ink off it, CHIPS to a PERIOD of it, up to CHIP px across.
CRACK, CRACK_STRENGTH, CHIPS, CHIP = 0.45, 0.85, 4, 1.6
WEAR_WHITE = (232, 229, 222)


def linear(hex_colour):
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def folded(rng):
    """The sheet's lift off the linen at each corner of its grid, rows down it from a little above its top to a little
    past its foot, columns across it from a little past the screen's left edge to its own edge. It repeats every
    PERIOD px down."""
    top = EDGE - RADIUS  # the top of the bend
    # Round the bend finely, and at the edge itself a last column straight down to the linen, the bend's hidden under
    # half, so no light passes under it.
    xs = np.concatenate([np.arange(-12, top, STEP), np.arange(top, EDGE, BEND), [EDGE, EDGE + 0.01]])
    ys = np.arange(-12, LENGTH + 12 + STEP / 2, STEP)  # down the sheet
    x, y = np.meshgrid(xs, ys)
    phase = rng.uniform(0, 2 * np.pi, 2)
    turn = 2 * np.pi * y / PERIOD
    roll = ROLL * (np.sin(turn + phase[0]) + 0.5 * np.sin(2 * turn + phase[1]))
    crest = 2 * RADIUS + roll
    # Away from the fold the doubled sheet lies low, and it swells up to the bend's crest over SWELL px, easing in.
    t = np.clip((x - (top - SWELL)) / SWELL, 0, 1)
    lift = FLAT + (crest - FLAT) * t * t
    # Over the bend, a quarter round down from its crest to halfway, at the edge.
    over = x >= top
    lift[over] = (crest - RADIUS + np.sqrt(np.clip(RADIUS**2 - (x - top) ** 2, 0, None)))[over]
    lift[:, -1] = 0
    return xs, ys, np.clip(lift, 0, None).astype(np.float32)


def worn(rng):
    """The crack round the folded edge, PERIOD px of it: the paper's white where the ink split along the bend, an
    unbroken hairline down it, and a few chips off it. Drawn at four times the picture's density and brought down."""
    up = DENSITY * 4
    w, h = (WIDTH + SPILL) * up, PERIOD * up
    y = np.arange(h, dtype=np.float32) / up

    def wander(count, scale):
        """A slow wobble along the fold, -1 to 1 about, repeating every PERIOD px."""
        turns = rng.integers(2, 40, count)
        phases = rng.uniform(0, 2 * np.pi, count)
        weights = 1 / turns
        wave = sum(wt * np.sin(2 * np.pi * k * y / PERIOD + ph) for k, ph, wt in zip(turns, phases, weights))
        return scale * wave / np.abs(wave).max()

    middle = EDGE - RADIUS * 0.55 + wander(6, 0.18)
    width = np.clip(CRACK * (1 + wander(8, 0.55)), 0.12, None)
    strength = np.clip(CRACK_STRENGTH * (1 + wander(8, 0.3)), 0, 1)
    x = np.arange(w, dtype=np.float32)[None, :] / up
    # Each row of the crack, its edges eased over a quarter px.
    marks = np.clip((width[:, None] / 2 - np.abs(x - middle[:, None])) * 4 + 0.5, 0, 1) * strength[:, None]
    for _ in range(CHIPS):
        cy, size = rng.uniform(0, PERIOD), rng.uniform(0.6, CHIP)
        cx = EDGE - RADIUS * 0.55 + rng.normal(0, 0.3)
        angle = np.linspace(0, 2 * np.pi, 9)[:-1]
        reach = size / 2 * rng.uniform(0.55, 1.1, 8)
        for k in (-1, 0, 1):
            dy, dx = y[:, None] - cy - k * PERIOD, x - cx
            at = np.arctan2(dy * 1.8, dx) % (2 * np.pi)
            # A ragged flake, longer along the fold than across it.
            edge = np.interp(at, np.append(angle, 2 * np.pi), np.append(reach, reach[0]))
            marks = np.maximum(marks, np.clip((edge - np.hypot(dx, dy / 1.8)) * 4 + 0.5, 0, 1) * 0.95)
    marks[:, int(EDGE * up) :] = 0
    alpha = Image.fromarray((marks * 255).astype(np.uint8)).resize((w // 4, h // 4), Image.LANCZOS)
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
        spec |= {"xs": xs.round(3).tolist(), "ys": [float(ys[0]), float(ys[-1]), len(ys)]}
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
