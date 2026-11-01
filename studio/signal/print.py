# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3", "scipy"]
# ///
"""Photographs the signal (studio/signal/render.py) as the view out of the spine's window (studio/signal/window.py):
the street past the window, seen from the room by a camera focused on the window's frame, so a little out of focus,
brighter than the room and a little hazed with the air between, with a photograph's grain.

First the van-patterned cats (studio/signal/cats.py) are pasted down the post. The post is their floor: the picture is
turned a quarter round for them, so their up is the strip's right and they walk, sit and sleep along the strip's
length, each on the post's edge, some with a tail hung over it. All of it stands against a clear sky, deep blue
overhead and paler down the strip. The sky wraps a little way round each cat's edge, as daylight does round fur, and
its blue goes into the cats' shadows as it does into the signal's, so the cats were photographed in the same air as the
signal.

    uv run studio/signal/print.py [--proof DIR]

Writes public/objects/signal.avif, and public/objects/signal-phone.avif, the same with the cats spread evenly down the
whole post, for a phone, which shows the whole of it down its spine.
"""

import argparse
import os

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SENT = 360  # the width the page is sent: the spine shows it about 250 px wide on a dense screen


# Down the post from the signal: each cat, how tall it stands off the post as a share of the picture's width, how
# far down its cut-out its feet are (below that its tail hangs over the post), and whether it is mirrored, so that
# they face up and down the post by turns.
CATS = [
    ("ledge", 0.5, 0.62, True),
    ("crouch", 0.5, 0.93, True),
    ("nap", 0.24, 0.95, False),
    ("stand", 0.56, 0.99, False),
    ("tabby", 0.52, 0.9, False),
    ("piper", 0.36, 0.92, False),
    ("sleep", 0.27, 0.86, True),
    ("calico", 0.42, 0.99, False),
    ("bw-stroll", 0.64, 1.0, False),
    ("doze", 0.36, 0.97, True),
    ("sniff", 0.32, 0.95, False),
    ("roof", 0.5, 0.97, True),
]
GAP = 0.05  # between one cat and the next, as a share of the width
# A phone shows the whole picture down the spine, so its picture spreads the cats evenly down the post to this far from
# its foot, as a share of the width.
PHONE_FOOT = 0.6
# How many rows of the post's last whole stretch the phone picture repeats down past where the render cuts the post off.
POLE_REPEAT = 200
# A phone sees the signal through the spine's window, whose glass is about eighteen times as tall as it is wide (17.6
# on a 402 by 874 phone, 18.9 on a 430 by 932 one): its picture is as tall as that, times its width, so the whole of
# the signal's width shows in the glass and the post runs on down, the cats spread down all of it.
PHONE_TALL = 18
SIZE = 0.88  # all of them, so they keep their size against the signal as it is framed
SKY_TOP = np.array([0.13, 0.38, 0.75], dtype=np.float32)
SKY_LOW = np.array([0.58, 0.78, 0.95], dtype=np.float32)
# A phone shows the whole post, so its sky only lightens a little down it and keeps its colour to the foot.
SKY_LOW_PHONE = np.array([0.2, 0.48, 0.86], dtype=np.float32)
# The view's photograph: how far out of focus it is, in px of the picture as sent; how much brighter the day is than
# the room, as a share of the way to white; how much of the air's pale blue lies over it; and its grain.
DEFOCUS, DAYLIGHT_LIFT, AIR, GRAIN = 1.1, 0.1, 0.08, 0.03
SHADE = np.array([-0.1, -0.02, 0.1], dtype=np.float32)  # how the sky turns a shadow, the darker the more


def sky(h, w, low=SKY_LOW):
    """The sky down the picture, a colour per row: deepest at the top, palest (low) where the tallest screen ends."""
    t = np.clip(np.arange(h, dtype=np.float32) / (9 * w), 0, 1)[:, None] ** 0.85
    return SKY_TOP * (1 - t) + low * t


def air_tint(h):
    """The air's colour down the picture: pale, a little bluer at the top."""
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    return np.array([0.78, 0.86, 0.95], dtype=np.float32) * (1 - t) + np.array([0.86, 0.9, 0.94], dtype=np.float32) * t


def cats(w):
    """Each cat cut out, sized against a signal w wide and mirrored to face its way, with its parts as CATS has them."""
    out = []
    for name, tall, ground, mirror in CATS:
        cat = Image.open(os.path.join(HERE, "art", "cats", f"{name}-cut.png"))
        scale = SIZE * tall * w / (ground * cat.height)
        cat = cat.resize((round(cat.width * scale), round(cat.height * scale)), Image.LANCZOS)
        out.append((cat.transpose(Image.FLIP_LEFT_RIGHT) if mirror else cat, ground))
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


def upright(signal, tall):
    """The signal with its post stood straight, tall px tall: each row below the head slid back by as far as the post
    has leaned there, so on a phone, which shows the whole post, it runs down the spine and not off its edge at the
    foot."""
    rows, _, right = post(signal, whole=False)
    shift = np.round(right[0] * (rows[0] - np.arange(signal.height))).astype(int)
    shift[: rows[0]] = 0
    rgba = np.asarray(signal)
    out = np.zeros_like(rgba)
    for y, d in enumerate(shift):
        out[y] = np.roll(rgba[y], d, axis=0)
        if d > 0:
            out[y, :d] = 0
    # Past where the post runs off the render's left edge, what is left of it is only a sliver, which stood straight
    # narrows to a point. The post is a plain painted pole, the same all the way down, so those rows are its last whole
    # stretch again, repeated down to the foot.
    alpha = np.asarray(signal.getchannel("A")) > 128
    whole = [y for y in rows if alpha[y, 0] == 0]
    last = whole[-1]
    stretch = out[last - POLE_REPEAT : last]
    out = np.concatenate([out[:last], np.zeros((tall - last,) + out.shape[1:], out.dtype)])
    for y in range(last, tall):
        out[y] = stretch[(y - last) % POLE_REPEAT]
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
        gap = (signal.height - PHONE_FOOT * w - y - sum(cat.width for cat, _ in laid)) / (len(laid) - 1)
    for cat, ground in laid:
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=os.path.join(HERE, "art", "signal.png"))
    parser.add_argument("--proof")
    args = parser.parse_args()

    signal = Image.open(args.source).convert("RGBA")
    for name, spread in (("signal", False), ("signal-phone", True)):
        view = upright(signal, round(signal.width * PHONE_TALL)) if spread else signal
        air = sky(view.height, view.width, SKY_LOW_PHONE if spread else SKY_LOW)
        photographed(view, air, spread, name, args.proof)


def photographed(signal, air, spread, name, proof):
    image = np.asarray(lay_cats(signal, air, spread), dtype=np.float32) / 255
    alpha = image[..., 3:]
    rgb = image[..., :3] * alpha + air[:, None, :] * (1 - alpha)
    h, w = rgb.shape[:2]
    out = Image.fromarray((rgb * 255).round().astype(np.uint8), "RGB").resize((SENT, round(h * SENT / w)), Image.LANCZOS)
    rgb = np.asarray(out, dtype=np.float32) / 255
    # Seen from the room through the window, by a camera focused on the window's frame: the street past it a little out
    # of focus, brighter than the room and a little hazed with the air between.
    rgb = ndimage.gaussian_filter(rgb, (DEFOCUS, DEFOCUS, 0))
    rgb = 1 - (1 - rgb) * (1 - DAYLIGHT_LIFT)
    rgb = rgb * (1 - AIR) + air_tint(rgb.shape[0]) * AIR
    rng = np.random.default_rng(7)
    grain = ndimage.gaussian_filter(rng.standard_normal(rgb.shape[:2]).astype(np.float32), 0.6)
    rgb = np.clip(rgb * (1 + GRAIN * grain / grain.std())[..., None], 0, 1)
    out = Image.fromarray((rgb * 255).round().astype(np.uint8), "RGB")
    if proof:
        os.makedirs(proof, exist_ok=True)
        out.save(os.path.join(proof, f"{name}-print.png"))
        return
    out.save(os.path.join(ROOT, "public", "objects", f"{name}.avif"), quality=70, subsampling="4:4:4", speed=4)


main()
