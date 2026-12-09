# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3", "scipy"]
# ///
"""Prints the signal (studio/signal/render.py) as the references are printed: a coarse four-colour halftone in
loud colour, the dots a little ragged where the ink spread into the paper and the inks a hair out of register.

First the van-patterned cats (studio/signal/cats.py) are pasted down the post, as the poster's eyes were pasted into its
signal. The post is their floor: the picture is turned a quarter round for them, so their up is the strip's right and
they walk, sit and sleep along the strip's length, each on the post's edge, some with a tail hung over it. All of it
stands in one of the scenes of studio/signal/scenes.py, one for each part of the day. The scene's sky wraps a little
way round each cat's edge, as daylight does round fur, and its light goes into the cats' shadows as it does into the
signal's, so the cats were photographed in the same air as the signal.

    uv run studio/signal/print.py [--scene NAME] [--proof DIR]

Each ink is screened at its own angle with a round dot that grows into a chequer at half tone and closes to white
holes in the shadows, as an offset screen does. The screens are drawn at three times the picture's size and brought
down, so the dots' edges are soft as printed dots are and not stepped.

Writes public/objects/signal/<scene>.avif for each scene: the inks on white paper, which the page multiplies onto the
spine's own paper; and public/objects/signal/<scene>-phone.avif, the same with the post stood straight and run on
down, for a phone, which shows the whole of it down its spine. Writes src/components/signal.json, how tall the phone's
print is against its width and how far down it the signal's head stands, for the page to frame it by, and a hash of the
prints, which the page asks for them by.
"""

import argparse
import hashlib
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage

import scenes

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


def separate(rgb, ceiling=1.0):
    """Splits a colour into cyan, magenta, yellow and black, the black taking all of the grey, so a dark colour is
    black with one or two inks in its gaps and not a scatter of all three. The black stops at ceiling, so what is
    left of a very dark colour goes to the other inks."""
    # The black runs heavy, so the dark paint prints as a solid with only small holes in it.
    k = np.minimum(np.clip((1 - rgb.max(axis=2)) * 1.25, 0, 1) ** 0.85, ceiling)
    rest = np.clip((1 - rgb - k[..., None]) / np.maximum(1 - k[..., None], 1e-3), 0, 1)
    return {"cyan": rest[..., 0], "magenta": rest[..., 1], "yellow": rest[..., 2], "black": k}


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
FIRST = 0.12  # how far down the post from the signal's head the first cat starts, as a share of the width
GAP = 0.05  # between one cat and the next, as a share of the width
# A phone's print is taller than the post the cats fill, so the signal is let down it until its last cat stands this
# far from the print's foot, as a share of the width, with open sky over the signal.
PHONE_FOOT = 0.6
# How many rows of the post's last whole stretch the phone print repeats down past where the render cuts the post off.
POLE_REPEAT = 200
# A phone's spine is from about nine times as tall as the folded sheet on it is wide (a small phone under a browser's
# toolbars) to seventeen (a small tablet standing up). Its print is as tall as the tallest of those, times its width,
# so the whole of the signal's width shows down every one of them. The page sets the print's foot at the spine's foot
# and cuts the sky over the signal, or, where that would cut the signal too, keeps the signal and cuts the foot.
PHONE_TALL = 18
# A phone's spine shows the print about 62 px wide, 186 device px on a phone's 3x screen: it is sent PHONE_SENT px wide,
# about as many as it is shown, so the phone does not shrink the dots into moire, and its screen is ruled this much as
# fine as a wide screen's, about 2.5 px a dot as sent, a fine texture under the colour rather than a coarse grain.
PHONE_SENT, PHONE_PITCH = 192, 1.3
SKY_BLACK = 0.85  # the most black ink a scene's own sky takes, as a share of the paper, so a dark sky prints plum, not grey
SIZE = 0.88  # all of them, so they keep their size against the signal as it is framed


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


def let_down(signal):
    """The signal let down its print, a phone's, until its last cat would stand PHONE_FOOT from the foot: its rows moved
    down, sky (transparent) over them, and the post's foot, which runs on past the print, cut there. Returns it and how
    far it was let down."""
    w = signal.width
    rows, _, _ = post(signal, whole=False)
    lengths = [cat.width for cat, _ in cats(w)]
    end = rows[0] + FIRST * w + sum(lengths) + GAP * w * (len(lengths) - 1)
    drop = max(0, round(signal.height - PHONE_FOOT * w - end))
    rgba = np.asarray(signal)
    return Image.fromarray(np.concatenate([np.zeros((drop,) + rgba.shape[1:], rgba.dtype), rgba[: signal.height - drop]]), "RGBA"), drop


def lay_cats(signal, air, shade, spread=False):
    """Pastes the cats down the post of the signal, an RGBA image, under the sky air, a colour per row, its shadows
    turned by shade, and returns
    it: GAP apart down from the signal, each pasted over the post. A phone's taller print keeps the same gaps, its signal let
    down it so the cats reach its foot."""
    w = signal.width
    rows, left, right = post(signal, whole=not spread)
    edge = lambda y: right[1] + right[0] * y
    lean = np.degrees(np.arctan(right[0]))
    out = signal.copy()
    y = rows[0] + FIRST * w
    laid = cats(w)
    gap = GAP * w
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
        out.alpha_composite(daylight(cat, air[np.clip(at[1] + np.arange(cat.height), 0, len(air) - 1)], shade), dest=(max(at[0], 0), at[1]), source=(max(-at[0], 0), 0))
        y += length + gap
        if y > signal.height:
            break
    return out


def daylight(cat, behind, shade):
    """Puts a cat in the signal's light: the scene's light in its shadows, turned by shade, and the sky behind it
    wrapped round its edge. behind is the sky's colour on each of its rows."""
    c = np.asarray(cat, dtype=np.float32) / 255
    rgb, a = c[..., :3], c[..., 3]
    lum = rgb.mean(axis=2, keepdims=True)
    rgb = np.clip(rgb * (1 + (1 - lum) * shade), 0, 1)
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
    parser.add_argument("--scene", choices=list(scenes.SCENES), action="append")
    parser.add_argument("--proof")
    args = parser.parse_args()

    signal = Image.open(args.source).convert("RGBA")
    phone, drop = let_down(upright(signal, round(signal.width * PHONE_TALL)))
    for scene in args.scene or scenes.SCENES:
        # The phone's signal is let down its sheet, so its scene is painted from as far above the wide print's top.
        for name, view, origin, spread in ((scene, signal, 0, False), (f"{scene}-phone", phone, -drop, True)):
            backdrop, shade = scenes.paint(scene, view.height, view.width, origin)
            printed(view, backdrop, shade, spread, name, args.proof)
            print("printed", name, flush=True)

    # The page frames the phone's print by where the signal's head stands on it. The prints keep their names across
    # deploys and a browser keeps them for a while, so the page asks for them by a hash of all of them: a browser that
    # kept an earlier print, of another height, fetches this one, and never frames the one by the other's numbers.
    head = int(np.argmax((np.asarray(phone.getchannel("A")) > 128).any(axis=1)))
    prints = os.path.join(ROOT, "public", "objects", "signal")
    stamp = hashlib.sha256()
    for name in sorted(os.listdir(prints)):
        stamp.update(name.encode())
        with open(os.path.join(prints, name), "rb") as made:
            stamp.update(made.read())
    with open(os.path.join(ROOT, "src", "components", "signal.json"), "w") as out:
        json.dump({"phone": {"tall": phone.height / phone.width, "head": round(head / phone.height, 4)}, "version": stamp.hexdigest()[:10]}, out)
        out.write("\n")


def printed(signal, backdrop, shade, spread, name, proof):
    image = np.asarray(lay_cats(signal, backdrop.mean(axis=1), shade, spread), dtype=np.float32) / 255
    alpha = image[..., 3:]
    rgb = image[..., :3] * alpha + backdrop * (1 - alpha)
    # A press gains contrast and pushes colour: the dark paint goes deep and the lamps stay bright.
    rgb = np.clip((rgb - 0.5) * 1.12 + 0.5, 0, 1)
    grey = rgb.mean(axis=2, keepdims=True)
    rgb = np.clip(grey + (rgb - grey) * 1.45, 0, 1)
    h, w = rgb.shape[:2]
    big = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize((w * UP, h * UP), Image.BICUBIC), dtype=np.float32) / 255

    # Where the scene shows, the black stops short of all the ink, so a dark sky keeps its colour in the other inks. At
    # full black a night sky prints as flat charcoal, and the glow of the lamps, which brings the colour back, starts
    # at a hard edge there, a dome cut into the sky. The signal and the cats keep their full black.
    shows = np.asarray(Image.fromarray((alpha[..., 0] * 255).astype(np.uint8)).resize((w * UP, h * UP), Image.BICUBIC), dtype=np.float32)[..., None] / 255
    sky, full = separate(big, SKY_BLACK), separate(big)

    rng = np.random.default_rng(7)
    paper = np.ones_like(big)
    for ink in full:
        cover = sky[ink] + (full[ink] - sky[ink]) * shows[..., 0]
        through, angle, offset = INKS[ink]
        dots = screen(cover, angle, offset, rng, PITCH * PHONE_PITCH if spread else PITCH)
        paper *= 1 - dots[..., None] * (1 - np.array(through, dtype=np.float32))
    printed = np.asarray(Image.fromarray((np.clip(paper, 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS), dtype=np.float32) / 255

    out = Image.fromarray((printed * 255).astype(np.uint8), "RGB")
    # The spine shows it about 250 pixels wide on a dense screen. Sent any larger, the screened sky only weighs more.
    sent = PHONE_SENT if spread else SENT
    out = out.resize((sent, round(out.height * sent / out.width)), Image.LANCZOS)
    if proof:
        os.makedirs(proof, exist_ok=True)
        out.save(os.path.join(proof, f"{name}-print.png"))
        return
    os.makedirs(os.path.join(ROOT, "public", "objects", "signal"), exist_ok=True)
    out.save(os.path.join(ROOT, "public", "objects", "signal", f"{name}.avif"), quality=62, subsampling="4:4:4", speed=4)


main()
