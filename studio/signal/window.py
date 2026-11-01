# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3"]
# ///
"""The window the spine is: the traffic signal and its cats are the view outside it, and down the spine's right edge,
where it meets the folders, stands the window's frame, rendered (window_render.py), with the shadow it leaves on the
page beside it.

    uv run studio/signal/window.py [--samples 256] [--proof DIR]

Writes public/objects/spine-window.webp: the frame and its shadow over nothing, FRAME across in CSS px from where
the glass meets the bead, at DENSITY, LENGTH px long, repeating down the spine without a seam. SiteShell lays it from
the spine's edge less the frame's width.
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
# Across, in CSS px from the glass: the frame is 26 px wide to the wall, and its shadow runs on past it.
FRAME = (-1.0, 50.0)
# Where the frame meets the wall: the spine's edge, in the same px.
WALL = 26.0
DENSITY = 4
LENGTH = 1600
# Old satin paint, a warm white, and where it is worn and dirty; how bright the room is.
PAINT = "#ece5d6"
DIRTY = "#d4cab6"
LIGHT = 1.0


def linear(hex_colour):
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=256)
    parser.add_argument("--proof")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        spec = {"length": LENGTH, "margin": 40, "frame": FRAME, "density": DENSITY, "samples": args.samples}
        spec |= {"paint": linear(PAINT), "dirty": linear(DIRTY), "light": LIGHT}
        with open(os.path.join(work, "spec.json"), "w") as out:
            json.dump(spec, out)
        subprocess.run(["blender", "-b", "--factory-startup", "-P", os.path.join(HERE, "window_render.py"), "--", work], check=True, stdout=subprocess.DEVNULL)
        image = Image.open(os.path.join(work, "window.png"))
        rgba = np.asarray(image).astype(np.float32) / (65535 if image.mode.startswith("I") or np.asarray(image).dtype == np.uint16 else 255)
    out = Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    target = args.proof or os.path.join(ROOT, "public", "objects")
    os.makedirs(target, exist_ok=True)
    out.save(os.path.join(target, "spine-window.webp"), lossless=True, quality=100, method=6)
    print("window", out.size)


if __name__ == "__main__":
    main()
