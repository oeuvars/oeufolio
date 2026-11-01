# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3"]
# ///
"""The window the spine is: the traffic signal and its cats are the view outside it, seen through a tall painted
window (window_render.py), its casing all round, its sash and glass, its stool and apron at the foot.

    uv run studio/signal/window.py [--samples 256] [--proof DIR]

The window is rendered LENGTH px tall for a spine WIDTH px wide and cut in three, so the page can stand it in a spine
of any height: public/objects/spine-window-head.webp, its top HEAD px; spine-window-middle.webp, PERIOD px from its
middle, whose paint's marks repeat every PERIOD px, for the page to repeat down the spine between the two; and
spine-window-foot.webp, its last FOOT px. Its glass is clear: the page lays the view under the window, in the glass's
box, GLASS (from the left, top, right and foot, in px of the window as rendered).
"""

import argparse
import json
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WIDTH, LENGTH, PERIOD = 153, 1600, 400
HEAD, FOOT = 200, 200
DENSITY = 3
# The window's parts, in px: how far in from the spine's edges the casing stands (the screen's edge cuts it on the
# left, the top and the foot; on the right the page past the spine shows, with the window's shadow on it), the casing's
# width, how deep the opening is, its lining, the sash's stiles and rails, the bead round its glass, the apron, the
# stool's thickness, how far its horns run past the casing and how far it stands out into the room.
DIMS = {"margin": {"left": 0, "right": 7, "top": 2, "foot": 0}, "casing": 13, "depth": 18, "liner": 3, "stile": 7,
        "top_rail": 8, "bottom_rail": 12, "bead": 2.2, "apron": 12, "stool": 6, "horn": 3, "stool_out": 11}
# How far the camera stands from the wall: near enough that the head's soffit and the stool's top show.
DISTANCE = 700
# How far over the page past it the window lies, near enough on it that its shadow starts at its edge; and how far
# past its right edge the picture runs, for that shadow to fade out in, over the page.
LIFT, SPILL = 2, 32
# The joinery's paint, a soft terracotta, and its dirt; the room's light, and the daylight through the glass.
PAINT, DIRTY = "#d99a80", "#a8705c"
# The haze the glass and the air past it lay over the view, and how much of it.
HAZE, HAZE_AMOUNT = "#e4ecf2", 0.05
ROOM, DAYLIGHT = 1.0, 2.0e6


def linear(hex_colour):
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def glass_box():
    """Where the glass is, in px from the window's left, top, right and foot."""
    d, m = DIMS, DIMS["margin"]
    side = d["casing"] + d["liner"] + d["stile"]
    return {"left": m["left"] + side, "top": m["top"] + d["casing"] + d["liner"] + d["top_rail"], "right": m["right"] + side,
            "foot": m["foot"] + d["apron"] + d["stool"] + d["bottom_rail"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=256)
    parser.add_argument("--proof")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        spec = {"width": WIDTH, "length": LENGTH, "period": PERIOD, "dims": DIMS, "distance": DISTANCE, "density": DENSITY}
        spec |= {"samples": args.samples, "paint": linear(PAINT), "dirty": linear(DIRTY)}
        spec |= {"room": ROOM, "daylight": DAYLIGHT, "lift": LIFT, "spill": SPILL, "haze": linear(HAZE), "haze_amount": HAZE_AMOUNT}
        with open(os.path.join(work, "spec.json"), "w") as out:
            json.dump(spec, out)
        subprocess.run(["blender", "-b", "--factory-startup", "-P", os.path.join(HERE, "window_render.py"), "--", work], check=True, stdout=subprocess.DEVNULL)
        image = Image.open(os.path.join(work, "window.png")).convert("RGBA")
    target = args.proof or os.path.join(ROOT, "public", "objects")
    os.makedirs(target, exist_ok=True)
    if args.proof:
        image.save(os.path.join(target, "spine-window.png"))
    mid = (LENGTH - PERIOD) // 2
    for name, (top, bottom) in (("head", (0, HEAD)), ("middle", (mid, mid + PERIOD)), ("foot", (LENGTH - FOOT, LENGTH))):
        image.crop((0, top * DENSITY, (WIDTH + SPILL) * DENSITY, bottom * DENSITY)).save(os.path.join(target, f"spine-window-{name}.webp"), lossless=True, quality=100, method=6)
    print("window", image.size, "glass", json.dumps(glass_box()))


if __name__ == "__main__":
    main()
