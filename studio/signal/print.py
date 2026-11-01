# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3", "scipy"]
# ///
"""Prints the signal (studio/signal/render.py) as the references are printed: a coarse four-colour halftone in
loud colour, the dots a little ragged where the ink spread into the paper and the inks a hair out of register.

First the van-patterned cats (studio/signal/cats.py) are pasted down the post, as the poster's eyes were pasted into its
signal. The post is their floor: the picture is turned a quarter round for them, so their up is the strip's right and
they walk, sit and sleep along the strip's length, each on the post's edge, some with a tail hung over it. All of it
stands against a clear sky, deep blue overhead and paler down the strip. The sky wraps a little way round each cat's
edge, as daylight does round fur, and its blue goes into the cats' shadows as it does into the signal's, so the cats
were photographed in the same air as the signal.

    uv run studio/signal/print.py [--proof DIR]

Each ink is screened at its own angle with a round dot that grows into a chequer at half tone and closes to white
holes in the shadows, as an offset screen does. The screens are drawn at three times the picture's size and brought
down, so the dots' edges are soft as printed dots are and not stepped.

Writes public/objects/signal.avif: the inks on white paper, which the page multiplies onto the spine's own paper; and
public/objects/signal-phone.avif, the same with the cats spread evenly down the whole post, for a phone, which shows
the whole of it down its spine.
"""

import argparse
import os

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
UP = 3
PITCH = 4.8  # the screen's ruling, in the picture's pixels: fine enough that the sky reads as colour first and dots second
SENT = 360  # the width the page is sent
# Each ink as what it lets through of white light, its screen angle and how far it sits out of register.
INKS = {
    "cyan": ((0.0, 0.6, 0.88), 15, (0.6, -0.4)),
    "magenta": ((0.9, 0.08, 0.42), 75, (-0.5, 0.5)),
    "yellow": ((1.0, 0.88, 0.04), 0, (0.0, 0.0)),
    "black": ((0.1, 0.1, 0.11), 45, (0.0, 0.0)),
}


def separate(rgb):
    """Splits a colour into cyan, magenta, yellow and black, the black taking all of the grey, so a dark colour is
    black with one or two inks in its gaps and not a scatter of all three."""
    # The black runs heavy, so the dark paint prints as a solid with only small holes in it.
    k = np.clip((1 - rgb.max(axis=2)) * 1.25, 0, 1) ** 0.85
    rest = np.clip((1 - rgb - k[..., None]) / np.maximum(1 - k[..., None], 1e-3), 0, 1)
    return {"cyan": rest[..., 0], "magenta": rest[..., 1], "yellow": rest[..., 2], "black": k}


# Down the post from the signal: each cat, how tall it stands off the post as a share of the picture's width, how
# far down its cut-out its feet are (below that its tail hangs over the post), and whether it is mirrored, so that
# they face up and down the post by turns.
CATS = [
    ("ledge", 0.5, 0.62, True),
    ("crouch", 0.5, 0.93, True),
    ("nap", 0.24, 0.95, False),
    ("walk", 0.5, 1.0, True),
    ("tabby", 0.52, 0.9, False),
    ("piper", 0.36, 0.92, False),
    ("sleep", 0.27, 0.86, True),
    ("bw-sit", 0.5, 0.97, False),
    ("bw-stroll", 0.64, 1.0, False),
    ("doze", 0.36, 0.97, True),
    ("sniff", 0.32, 0.95, False),
    ("roof", 0.5, 0.97, True),
]
# The cats whose photographs end above their paws: their legs go on behind the post's edge, which covers them this far
# past their feet, as a share of the width.
BEHIND_POST, BEHIND = {"walk"}, 0.04
GAP = 0.05  # between one cat and the next, as a share of the width
# A phone shows the whole picture down the spine, so its print spreads the cats evenly down the post to this far from
# its foot, as a share of the width.
PHONE_FOOT = 0.6
# A phone shows the print about half as wide as a wide screen does, and the whole of its height: its screen is ruled
# this much coarser, so its dots are as large on the screen and it still reads as print, and its sky only goes as pale
# down the whole post as a wide screen's goes down what it shows of it.
PHONE_PITCH, PHONE_SKY = 2.0, 0.55
SIZE = 0.88  # all of them, so they keep their size against the signal as it is framed
SKY_TOP = np.array([0.13, 0.38, 0.75], dtype=np.float32)
SKY_LOW = np.array([0.58, 0.78, 0.95], dtype=np.float32)
SHADE = np.array([-0.1, -0.02, 0.1], dtype=np.float32)  # how the sky turns a shadow, the darker the more


def sky(h, w, depth=1.0):
    """The sky down the picture, a colour per row: deepest at the top, palest where the tallest screen ends, or only
    depth of the way there at the foot."""
    t = np.clip(depth * np.arange(h, dtype=np.float32) / (9 * w), 0, 1)[:, None] ** 0.85
    return SKY_TOP * (1 - t) + SKY_LOW * t


def cats(w):
    """Each cat cut out, sized against a signal w wide and mirrored to face its way, with its parts as CATS has them."""
    out = []
    for name, tall, ground, mirror in CATS:
        cat = Image.open(os.path.join(HERE, "art", "cats", f"{name}-cut.png"))
        scale = SIZE * tall * w / (ground * cat.height)
        cat = cat.resize((round(cat.width * scale), round(cat.height * scale)), Image.LANCZOS)
        out.append((cat.transpose(Image.FLIP_LEFT_RIGHT) if mirror else cat, ground, name in BEHIND_POST))
    return out


def post(signal, whole=True):
    """Where the post runs down the signal: the rows it fills below the head, and a line along each of its sides, from
    all those rows, or only where the post is whole on the picture."""
    w = signal.width
    alpha = np.asarray(signal.getchannel("A"), dtype=np.float32) / 255 > 0.5
    across = alpha.sum(axis=1)
    # The post is the run of rows below the head that are only as wide as it is, and still on the picture.
    head = int(np.argmax(across > 0.6 * w))
    rows = np.nonzero((across > 0) & (across < 0.25 * w) & (np.arange(len(across)) > head))[0]
    lefts = np.array([np.nonzero(alpha[y])[0].min() for y in rows])
    if not whole:
        rows = rows[lefts > 0]
    right = np.polyfit(rows, [np.nonzero(alpha[y])[0].max() for y in rows], 1)
    left = np.polyfit(rows, [np.nonzero(alpha[y])[0].min() for y in rows], 1)
    return rows, left, right


def upright(signal):
    """The signal with its post stood straight: each row below the head slid back by as far as the post has leaned
    there, so on a phone, which shows the whole post, it runs down the spine and not off its edge at the foot."""
    rows, _, right = post(signal, whole=False)
    shift = np.round(right[0] * (rows[0] - np.arange(signal.height))).astype(int)
    shift[: rows[0]] = 0
    rgba = np.asarray(signal)
    out = np.zeros_like(rgba)
    for y, d in enumerate(shift):
        out[y] = np.roll(rgba[y], d, axis=0)
        if d > 0:
            out[y, :d] = 0
    return Image.fromarray(out, "RGBA")


def lay_cats(signal, air, spread=False):
    """Pastes the cats down the post of the signal, an RGBA image, under the sky air, a colour per row, and returns
    it: GAP apart, or spread evenly down the whole post to PHONE_FOOT from its foot, each pasted over the post."""
    w = signal.width
    rows, left, right = post(signal, whole=not spread)
    edge = lambda y: right[1] + right[0] * y
    lean = np.degrees(np.arctan(right[0]))
    out = signal.copy()
    y = rows[0] + 0.12 * w
    laid = cats(w)
    gap = GAP * w
    if spread:
        gap = (signal.height - PHONE_FOOT * w - y - sum(cat.width for cat, _, _ in laid)) / (len(laid) - 1)
    for cat, ground, behind in laid:
        length = cat.width
        # A quarter turn clockwise: the cat's up is the strip's right, its feet on a line down the strip.
        feet = np.array([cat.height * (1 - ground), cat.width / 2])
        cat = cat.rotate(-90, expand=True)
        # Then tilted with the post, round its own middle.
        middle = np.array(cat.size) / 2
        cat = cat.rotate(-lean, expand=True, resample=Image.BICUBIC)
        a = np.radians(-lean)
        d = feet - middle
        feet = np.array([np.cos(a) * d[0] + np.sin(a) * d[1], -np.sin(a) * d[0] + np.cos(a) * d[1]]) + np.array(cat.size) / 2
        centre = y + length / 2
        at = (round(edge(centre) - 0.05 * w - feet[0]), round(centre - feet[1]))
        out.alpha_composite(daylight(cat, air[np.clip(at[1] + np.arange(cat.height), 0, len(air) - 1)]), dest=(max(at[0], 0), at[1]), source=(max(-at[0], 0), 0))
        if behind:
            # Its photograph ends above its paws, so its legs go on behind the post's near edge: the post is laid
            # back over them, from BEHIND past its feet.
            top, bottom = max(at[1], 0), min(at[1] + cat.height, signal.height)
            ys, xs = np.mgrid[top:bottom, 0:w]
            cover = (xs < edge(ys) - 0.05 * w + BEHIND * w) & (np.asarray(signal.getchannel("A"))[top:bottom] > 128)
            band = np.asarray(out)[top:bottom].copy()
            band[cover] = np.asarray(signal)[top:bottom][cover]
            out.paste(Image.fromarray(band, "RGBA"), (0, top))
        y += length + gap
        if y > signal.height:
            break
    return out


def daylight(cat, behind):
    """Puts a cat in the signal's light: the sky's blue in its shadows, and the sky behind it wrapped round its edge.
    behind is the sky's colour on each of its rows."""
    c = np.asarray(cat, dtype=np.float32) / 255
    rgb, a = c[..., :3], c[..., 3]
    lum = rgb.mean(axis=2, keepdims=True)
    rgb = np.clip(rgb * (1 + (1 - lum) * SHADE), 0, 1)
    wrap = (np.clip(ndimage.gaussian_filter(1 - a, 2.5) * 1.8, 0, 1) * a * 0.6)[..., None]
    rgb = rgb * (1 - wrap) + behind[:, None, :] * wrap
    return Image.fromarray((np.dstack([rgb, a]) * 255).astype(np.uint8), "RGBA")


def screen(cover, angle, offset, rng, pitch=PITCH):
    h, w = cover.shape
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    xs, ys = xs / UP - offset[0], ys / UP - offset[1]
    a = np.radians(angle)
    u = (xs * np.cos(a) + ys * np.sin(a)) * 2 * np.pi / pitch
    v = (-xs * np.sin(a) + ys * np.cos(a)) * 2 * np.pi / pitch
    spot = (np.cos(u) + np.cos(v)) / 2  # 1 in the middle of a dot, -1 between them
    # The ink creeps along the paper's fibres, so a dot's edge wanders.
    fibre = ndimage.gaussian_filter(rng.standard_normal((h, w)).astype(np.float32), UP * 0.7)
    fibre /= fibre.std()
    # Only where there is ink to spread: blank paper takes none.
    level = (spot + 1) / 2 + 0.025 * fibre * np.sqrt(np.clip(cover * (1 - cover) * 4, 0, 1))
    return np.where(cover > 0.015, np.clip((level - (1 - cover)) * UP * 2.2 + 0.5, 0, 1), 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=os.path.join(HERE, "art", "signal.png"))
    parser.add_argument("--proof")
    args = parser.parse_args()

    signal = Image.open(args.source).convert("RGBA")
    for name, spread in (("signal", False), ("signal-phone", True)):
        air = sky(signal.height, signal.width, PHONE_SKY if spread else 1.0)
        printed(upright(signal) if spread else signal, air, spread, name, args.proof)


def printed(signal, air, spread, name, proof):
    image = np.asarray(lay_cats(signal, air, spread), dtype=np.float32) / 255
    alpha = image[..., 3:]
    rgb = image[..., :3] * alpha + air[:, None, :] * (1 - alpha)
    # A press gains contrast and pushes colour: the dark paint goes deep and the lamps stay bright.
    rgb = np.clip((rgb - 0.5) * 1.12 + 0.5, 0, 1)
    grey = rgb.mean(axis=2, keepdims=True)
    rgb = np.clip(grey + (rgb - grey) * 1.45, 0, 1)
    h, w = rgb.shape[:2]
    big = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize((w * UP, h * UP), Image.BICUBIC), dtype=np.float32) / 255

    rng = np.random.default_rng(7)
    paper = np.ones_like(big)
    for ink, cover in separate(big).items():
        through, angle, offset = INKS[ink]
        dots = screen(cover, angle, offset, rng, PITCH * PHONE_PITCH if spread else PITCH)
        paper *= 1 - dots[..., None] * (1 - np.array(through, dtype=np.float32))
    printed = np.asarray(Image.fromarray((np.clip(paper, 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS), dtype=np.float32) / 255

    out = Image.fromarray((printed * 255).astype(np.uint8), "RGB")
    # The spine shows it about 250 pixels wide on a dense screen. Sent any larger, the screened sky only weighs more.
    out = out.resize((SENT, round(out.height * SENT / out.width)), Image.LANCZOS)
    if proof:
        os.makedirs(proof, exist_ok=True)
        out.save(os.path.join(proof, f"{name}-print.png"))
        return
    out.save(os.path.join(ROOT, "public", "objects", f"{name}.avif"), quality=62, subsampling="4:4:4", speed=4)


main()
