# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow>=11.3", "scipy"]
# ///
"""The work page's poster: a copy of the reference poster (art/reference.jpg, 736 x 981), lit windows of a
block of flats at night with "human experience" glowing across them and four italic passages set between them,
printed at three times its size.

    node studio/poster/type.mjs      (after changing type.html or type.json)
    uv run studio/poster/poster.py [--proof DIR]

The windows, the dark wall and its light leaks are the reference's own, scaled up. The type is set again from the
plates type.mjs photographs (art/title.png, art/body.png), in the same place, so it is sharp at the new size: the old
passages are lifted off the wall first, and the title is laid over the old one as the reference has it, a photograph
of a lit sign, its letters soft, glowing, and broken into the dots of the screen it was shown on. Each company named in
the passages has a stroke of white highlighter run over it where type.mjs found it (src/components/poster.json), under
the print, so its letters come out dark on the stroke. New grain goes over the whole, at the new size, so the
scaled-up picture reads as film again.

The page is one material: the poster's bare wall, as a tile of paper. Writes public/objects/poster-paper.avif, that
tile; public/objects/poster.avif, the light printed on it (the windows, the sign and the passages, black where the
wall was), which the page screens over the paper; public/objects/poster-strip.avif, the same for the work strip
folded, as a column as wide as the poster's middle; and public/objects/poster-band.avif, the same for a folded phone
strip, which lies across the window. Each is the poster's windows set loosely in a grid along it, cropped to fill
their cells and nudged in them, with the sign's two words, lit on their own as the poster's are, lying across them,
turned to read down the column. The passages come with the page when the strip opens.
"""

import argparse
import io
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCALE = 3
# The passages' boxes in the reference's pixels (left, top, right, bottom), a little past their ink.
PASSAGES = [(305, 302, 398, 453), (512, 374, 642, 451), (100, 484, 302, 561), (300, 622, 530, 709)]
# The sign's two words on its plate (art/title.png): where each runs from and to across and where its baseline lies,
# and how far its letters run above and below a baseline, in the reference's pixels.
WORDS = ((99, 334, 370), (244, 631, 613))
RISE, FALL = 64, 20
# Two of the reference's windows are other photographs now, in place of the lovers in them: the two women's at the big
# yellow window holds a painter at an easel in an open window (art/window-painter.jpg, Pinterest pin
# 574349758697909557), and the couple's in the small barred one at the right a musician's shadow on a lit wall, playing
# (art/window-musician.jpg, pin 755619643730479522). Each by the box it fills in the reference's pixels, the part of
# its photograph that fills it (left, top, right, bottom, in the photograph's pixels), and whether the window keeps its
# glazing bars over it.
# How far round the sign's letters, in the reference's pixels, a swapped window takes the old sign's light back over it.
SWAP_CLEAR = 14
WINDOW_SWAPS = (("window-painter.jpg", (108, 568, 296, 708), (150, 400, 736, 854), False),
                ("window-musician.jpg", (540, 633, 617, 739), (0, 60, 500, 749), True))
# The poster's windows, each by its box in the reference's pixels: the candle's, the painter's at the yellow window,
# the child's at the lilac curtain, the red one's, the woman's over the city, the saxophonist's, the one of the woman
# sitting high in hers, the curtained one's, the man's at the yellow window, the lit one above the two at the corner,
# the balcony's, and the one at the right by the last passage.
CANDLE, WOMAN, CURTAIN = (520, 228, 638, 368), (105, 566, 252, 708), (415, 709, 528, 859)
RED, CITY, SAX, SITTER = (310, 455, 419, 549), (238, 715, 339, 832), (308, 163, 390, 293), (408, 122, 501, 239)
CURTAINS, YELLOW, GLOW = (118, 193, 300, 296), (104, 390, 290, 478), (405, 257, 508, 316)
BALCONY, RIGHT = (477, 466, 601, 549), (540, 633, 617, 739)
# A folded strip is the poster's windows set loosely in a grid along it, each cropped to fill its cell, then shrunk and
# nudged in it by chance so no two edges or gaps quite line up, with the sign's two words in lanes of the dark wall
# left for them, each a little larger than its lane and off its middle, so only its edge runs over the windows beside
# it, as on the poster. A wide screen's strip runs down, a phone's band across (it shows 21 by 3.875 rem). For each: its
# size in pixels, how many columns and rows its grid has, the gap, and how far each window's edge is blurred into the
# dark, in pixels (about two CSS pixels as the page shows it); each window by the column and row it starts at and how
# many of each it spans; and each word by where its top left lies, as parts of the strip's width and length, and how
# tall its letters and their glow are across the strip, as a part of its width or depth. Down the strip the words are
# turned to read downwards, as a sign hangs down a building.
STRIP_GRID = (706, 2892, 2, 11, 18, 7)
STRIP_CELLS = (("SAX", 1, 0, 1, 2), ("RED", 1, 2, 1, 1), ("WOMAN", 0, 3, 2, 2), ("CANDLE", 0, 5, 1, 2), ("BALCONY", 0, 7, 1, 1),
               ("GLOW", 0, 8, 1, 1), ("CURTAIN", 0, 9, 1, 2), ("CITY", 1, 9, 1, 2))
STRIP_WORDS, STRIP_WORD = ((0.10, 0.02), (0.39, 0.43)), 0.52
BAND_GRID = (2016, 372, 10, 2, 12, 9)
BAND_CELLS = (("SAX", 0, 0, 1, 2), ("RED", 1, 1, 1, 1), ("CITY", 2, 1, 1, 1), ("WOMAN", 3, 0, 2, 2), ("BALCONY", 5, 0, 1, 1),
              ("SITTER", 5, 1, 1, 1), ("YELLOW", 6, 0, 2, 1), ("CANDLE", 8, 0, 1, 1), ("CURTAIN", 9, 0, 1, 2))
BAND_WORDS, BAND_WORD = ((0.093, 0.07), (0.58, 0.42)), 0.55
# How far a window may be shrunk in from each side of its cell and so nudged, as a part of its cell's shorter side, and
# how much of their light the windows keep, so the sign reads over them.
GRID_LOOSE, GRID_LIGHT = 0.16, 0.82
# How much of a window's light bleeds out round it into the dark, and how far, as times its edge's blur: the poster's
# windows are a blurred photograph's, their light spreading onto the wall.
GRID_BLEED, GRID_BLEED_REACH = 0.3, 4
# The folded strips' words are the poster's own, copied off it with the light round them: all of it as far as the sign's
# glow spreads on the poster, then falling smoothly to none before the edge of the room they are cut with (WORD_PAD),
# as distances from the letters in the reference's pixels.
WORD_GLOW = (20, 56)
# The poster's glow round its letters, measured off it between its windows: this bright at the letters' edge, falling
# off by a factor e every so many of the reference's pixels.
WORD_HAZE = (0.65, 5.5)
# The old sign's glow in the reference is never brighter than this much at the letters' edge, falling off by a factor e
# every so many of the reference's pixels; a window's light beside the letters is, so it is held down to it.
WORD_EDGE, WORD_FALL = 0.9, 4.5
# The room a folded strip's word is cut with round its letters, as far as its glow reaches, and the room round them its
# size and place (STRIP_WORDS, BAND_WORDS) are measured with, in the reference's pixels.
WORD_PAD, WORD_ROOM = 64, 24
# The paper tile: how many pixels of the poster it takes, and how many it is written at (twice the CSS pixels it
# is shown at, src/components/site-shell.tsx PAPER, the poster being shown about a third of its size).
PAPER_TAKES = 420
PAPER_SIZE = 280
# How far over the paper's own dark the wall's light has to be to count as light printed on it.
FLOOR = 0.012
# The type's colour: the passages are printed a warm white, the sign is a cold one.
INK = np.array([0.93, 0.91, 0.87])
SIGN = np.array([0.90, 0.91, 0.92])
# The highlighter: a white paint marker, a little less than opaque, and the companies it is run over.
MARKER = np.array([0.93, 0.92, 0.89])
MARKS = os.path.join(ROOT, "src", "components", "poster.json")


def swap_windows(reference):
    """The reference with WINDOW_SWAPS' photographs in place of the windows they replace, at the reference's own size,
    so they are scaled up, softened and grained with the rest. Each is graded to the window it replaces, its lights and
    darks stretched over that window's and each in the colour the window has at that brightness, so it is lit in the
    poster's light; given the reference's grain; kept under the window's glazing bars where it has them; eased in at its
    edges; and lit by the old sign's letters and glow where they lay over it."""
    picture = np.asarray(reference).astype(np.float32) / 255
    rng = np.random.default_rng(17)
    # The old sign's own light, its letters and the glow the photograph spread round them, which the poster's sign is
    # lit over (sign_words copies it): what is brighter round the letters than the picture filled in from further off,
    # as grey light, no more at each distance from the letters than the glow is there at most (WORD_EDGE, WORD_FALL),
    # so none of the old window under it comes too. It is laid back over a swapped window.
    title = plate("title.png", (reference.width * SCALE, reference.height * SCALE))[::SCALE, ::SCALE]
    near = np.clip(ndimage.gaussian_filter(ndimage.grey_dilation(title, size=(2 * SWAP_CLEAR + 1, 2 * SWAP_CLEAR + 1)), 2), 0, 1)
    whole = picture @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    spread = lambda image: ndimage.gaussian_filter(image, SWAP_CLEAR) + 0.05 * ndimage.gaussian_filter(image, 4 * SWAP_CLEAR)
    around = spread(whole * (1 - near)) / (spread(1 - near) + 1e-6)
    most = WORD_EDGE * np.exp(-ndimage.distance_transform_edt(title < 0.5) / WORD_FALL)
    sign = (np.minimum(np.clip(whole - around, 0, None), most) * near)[..., None] * SIGN / (SIGN @ np.array([0.2126, 0.7152, 0.0722], np.float32))
    for name, (x0, y0, x1, y1), crop, barred in WINDOW_SWAPS:
        old = picture[y0:y1, x0:x1]
        photo = np.asarray(Image.open(os.path.join(HERE, "art", name)).convert("RGB").crop(crop).resize((x1 - x0, y1 - y0), Image.LANCZOS)).astype(np.float32) / 255
        luma = old @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        # The photograph's own lights and darks, stretched over the old window's range, each in the colour the old
        # window has at that brightness: lit in the same light, in the same colours.
        shade = photo @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        low, high = np.percentile(shade, (2, 98))
        # Short of the old window's very brightest, a few pale highlights, so its light keeps its colour.
        old_low, old_high = np.percentile(luma, (2, 88))
        shade = old_low + np.clip((shade - low) / (high - low), 0, 1) * (old_high - old_low)
        edges = np.linspace(old_low, old_high, 33)
        which = np.clip(np.digitize(luma.ravel(), edges) - 1, 0, 31)
        counts = np.bincount(which, minlength=32)
        sums = np.stack([np.bincount(which, old.reshape(-1, 3)[:, c], minlength=32) for c in range(3)], -1)
        filled = counts > 0
        middles = (edges[:-1] + edges[1:]) / 2
        colours = sums[filled] / counts[filled, None]
        new = np.stack([np.interp(shade, middles[filled], colours[:, c]) for c in range(3)], -1).astype(np.float32)
        grain = (luma - ndimage.gaussian_filter(luma, 1.5)).std()
        new = new + grain * ndimage.gaussian_filter(rng.standard_normal(luma.shape).astype(np.float32), 0.6)[..., None]
        if barred:
            # The bars: the rows and columns of the old window much darker than its middle.
            columns, rows = luma.mean(0), luma.mean(1)
            bars = (columns < 0.6 * np.median(columns))[None, :] | (rows < 0.6 * np.median(rows))[:, None]
            bars = ndimage.gaussian_filter(bars.astype(np.float32), 0.7)[..., None]
            new = new * (1 - bars) + old * bars
        edge = np.zeros(luma.shape, np.float32)
        edge[2:-2, 2:-2] = 1
        edge = ndimage.gaussian_filter(edge, 1)[..., None]
        swapped = old * (1 - edge) + np.clip(new, 0, 1) * edge
        picture[y0:y1, x0:x1] = 1 - (1 - swapped) * (1 - sign[y0:y1, x0:x1])
    return Image.fromarray((np.clip(picture, 0, 1) * 255 + 0.5).astype(np.uint8))


def load(name):
    return np.asarray(Image.open(os.path.join(HERE, "art", name)).convert("RGB")).astype(np.float32) / 255


def plate(name, size):
    image = Image.open(os.path.join(HERE, "art", name)).convert("L")
    if image.size != size:
        raise SystemExit(f"art/{name} is {image.size}, not {size}: run studio/poster/type.mjs again.")
    return np.asarray(image).astype(np.float32) / 255


def box_mask(shape, boxes, feather):
    """1 inside the boxes (scaled up), falling off softly past their edges."""
    mask = np.zeros(shape, np.float32)
    for left, top, right, bottom in boxes:
        mask[top * SCALE : bottom * SCALE, left * SCALE : right * SCALE] = 1
    return ndimage.gaussian_filter(mask, feather)


def lift_type(picture, mask):
    """The wall under the passages with their letters taken off: a grey opening wider than a stroke keeps what is
    broad (the window frames, the title's glow) and drops what is thin."""
    size = 6 * SCALE + 1
    bare = np.stack([ndimage.grey_opening(picture[..., c], size=(size, size)) for c in range(3)], -1)
    bare = np.stack([ndimage.gaussian_filter(bare[..., c], SCALE) for c in range(3)], -1)
    return picture * (1 - mask[..., None]) + bare * mask[..., None]


def lift_sign(picture, title):
    """The wall with the old sign's letters filled in from round them, so none of them shows past the new ones."""
    under = ndimage.grey_dilation(title, size=(4 * SCALE + 1, 4 * SCALE + 1))
    under = np.clip(1.5 * ndimage.gaussian_filter(under, 0.5 * SCALE), 0, 1)
    keep = 1 - under
    # From close by where there is wall close by, and from further off where the letters crowd it out.
    def spread(image):
        return ndimage.gaussian_filter(image, 3 * SCALE) + 0.05 * ndimage.gaussian_filter(image, 10 * SCALE)

    fill = np.stack([spread(picture[..., c] * keep) for c in range(3)], -1) / (spread(keep) + 1e-6)[..., None]
    return picture * keep[..., None] + fill * under[..., None]


def light_sign(picture, title, shape):
    """A photograph of a lit sign, as the reference has it: its letters a little out of focus, made of a screen's dots
    that do not quite keep their grid, lit unevenly, and grained as film is; their light bleeds close round them and
    then wide. Then the camera's losses: the whole is kept at the reference's size and as a JPEG, as the reference was,
    and scaled up as the windows round it are, so the sign is as soft and as grainy as they are on the page. Made only
    at the new size, its dots line up into a moire and its grain is too fine to survive the page showing it smaller."""
    rng = np.random.default_rng(5)
    letters = ndimage.gaussian_filter(title, 1.4 * SCALE)
    dots = screen_dots(shape, 2.1 * SCALE, 0.3 * SCALE * reference_noise(rng, shape, 6), 0.3 * SCALE * reference_noise(rng, shape, 6))
    mottle = 1 + 0.08 * reference_noise(rng, shape, 3) + 0.05 * reference_noise(rng, shape, 12)
    grain = reference_noise(rng, shape, 0.6)
    face = SIGN * np.clip((0.6 + 0.34 * dots) * mottle + 0.04 * grain, 0, 1)[..., None]
    picture = picture * (1 - letters[..., None]) + face * letters[..., None]
    glow = (0.22 * ndimage.gaussian_filter(title, 1.8 * SCALE) + 0.3 * ndimage.gaussian_filter(title, 3.5 * SCALE)
            + 0.18 * ndimage.gaussian_filter(title, 12 * SCALE))
    glow = np.clip(glow * (mottle + 0.1 * grain), 0, 1)[..., None] * SIGN
    return through_reference(1 - (1 - picture) * (1 - glow)), letters


def reference_noise(rng, shape, blur):
    """Noise in the reference's own pixels, blurred by blur of them, scaled up to the new size: about -1 to 1."""
    noise = ndimage.gaussian_filter(rng.standard_normal((shape[0] // SCALE, shape[1] // SCALE)).astype(np.float32), blur)
    return ndimage.zoom(noise / (2 * noise.std()), SCALE, order=3)


def through_reference(image):
    """The picture as the reference keeps it, at its size and as a JPEG, then scaled up to the new size again."""
    big = Image.fromarray((np.clip(image, 0, 1) * 255 + 0.5).astype(np.uint8))
    small = big.resize((big.width // SCALE, big.height // SCALE), Image.LANCZOS)
    kept = io.BytesIO()
    small.save(kept, "JPEG", quality=80)
    return np.asarray(Image.open(kept).convert("RGB").resize(big.size, Image.LANCZOS)).astype(np.float32) / 255


def sign_words(light, title):
    """The sign's two words copied off the poster's light (the poster as the page shows it, its wall taken off), each
    with the room round it its glow runs into (WORD_PAD), the light faded out across WORD_GLOW so the cut has no edge."""
    pad = WORD_PAD * SCALE
    away = ndimage.distance_transform_edt(title < 0.5) / SCALE
    near, far = WORD_GLOW
    u = np.clip((away - near) / (far - near), 0, 1)
    light = light * (1 - u * u * (3 - 2 * u))[..., None]
    return [light[(base - RISE) * SCALE - pad : (base + FALL) * SCALE + pad, x0 * SCALE - pad : x1 * SCALE + pad] for x0, x1, base in WORDS]

def resized(image, width, height):
    image = Image.fromarray((np.clip(image, 0, 1) * 255 + 0.5).astype(np.uint8))
    return np.asarray(image.resize((round(width), round(height)), Image.LANCZOS)).astype(np.float32) / 255


def gridded(bare, floor, cuts, grid, cells, words, word, down):
    """A folded strip's picture: the poster's windows set loosely in a grid (STRIP_CELLS, BAND_CELLS), each cropped from
    its middle to fill its cell, shrunk and nudged in it by chance (GRID_LOOSE), a little dimmed, its edge blurred
    into the dark and its light bleeding a little round it, on no wall, so the paper shows in the gaps; and the sign's
    two words copied off the poster with their glow (sign_words), laid as light where the words go, turned to read down
    the strip."""
    wide, deep, columns, rows, gap, soft = grid
    column, row = (wide - (columns + 1) * gap) / columns, (deep - (rows + 1) * gap) / rows
    rng = np.random.default_rng(13)
    canvas = np.zeros((deep, wide, 3), np.float32)
    for name, left, top, across, down_ in cells:
        x, y = gap + left * (column + gap), gap + top * (row + gap)
        w, h = across * column + (across - 1) * gap, down_ * row + (down_ - 1) * gap
        a, b, c, d = rng.uniform(0, GRID_LOOSE * min(w, h), 4)
        x, y, w, h = x + a, y + b, w - a - c, h - b - d
        x0, y0, x1, y1 = globals()[name]
        # Scaled to fill its cell from the middle of its box, as far round it as the edge's blur and the light's bleed
        # reach: the poster round it, at the same scale, so the window keeps its framing and fades out into the dark
        # there, as the poster's do.
        room = round(GRID_BLEED_REACH * soft * 2)
        k = max(w / ((x1 - x0) * SCALE), h / ((y1 - y0) * SCALE))
        cx, cy, reach_x, reach_y = (x0 + x1) / 2 * SCALE, (y0 + y1) / 2 * SCALE, (w / 2 + room) / k, (h / 2 + room) / k
        rows_, cols_ = bare.shape[:2]
        l, t = int(max(0, cx - reach_x)), int(max(0, cy - reach_y))
        r, b = int(min(cols_, cx + reach_x)), int(min(rows_, cy + reach_y))
        window = np.zeros((round(2 * reach_y) + 2, round(2 * reach_x) + 2, 3), np.float32)
        oy, ox = int(t - (cy - reach_y)), int(l - (cx - reach_x))
        window[oy : oy + b - t, ox : ox + r - l] = bare[t:b, l:r]
        tall, broad = round(h) + 2 * room, round(w) + 2 * room
        # Only the window's light, the wall's dark (floor) taken off it, as the poster's is.
        window = np.clip(resized(window, broad, tall) - floor, 0, None) * GRID_LIGHT
        edge = np.zeros((tall, broad), np.float32)
        edge[room : room + round(h), room : room + round(w)] = 1
        edge = ndimage.gaussian_filter(edge, soft)[..., None]
        shown = window * edge
        bleed = np.stack([ndimage.gaussian_filter(shown[..., c], GRID_BLEED_REACH * soft) for c in range(3)], -1)
        lay(canvas, 1 - (1 - shown) * (1 - GRID_BLEED * bleed), round(x) - room, round(y) - room)
    # How many pixels a pixel of the sign is here: as the word's letters, with WORD_ROOM round them, are tall across.
    k = word * (wide if down else deep) / ((RISE + FALL + 2 * WORD_ROOM) * SCALE)
    beyond = (WORD_PAD - WORD_ROOM) * SCALE * k
    for cut, (left, top) in zip(cuts, words):
        cut = resized(cut, cut.shape[1] * k, cut.shape[0] * k)
        if down:
            cut = np.ascontiguousarray(np.rot90(cut, -1))
        lay(canvas, cut, round(left * wide - beyond), round(top * deep - beyond))
    return canvas


def lay(canvas, image, left, top):
    """Light laid over the light already there (a screen), as much of it as falls on the canvas."""
    image = image[max(0, -top) : canvas.shape[0] - top, max(0, -left) : canvas.shape[1] - left]
    top, left = max(0, top), max(0, left)
    under = canvas[top : top + image.shape[0], left : left + image.shape[1]]
    canvas[top : top + image.shape[0], left : left + image.shape[1]] = 1 - (1 - under) * (1 - image)


def paper(image):
    """The flattest square of bare wall in the poster, made to repeat without a seam: the square and the same square
    turned half over in both directions, mixed so each edge is the middle of the other, and its slow light taken out."""
    luma = ndimage.gaussian_filter(image @ np.array([0.2126, 0.7152, 0.0722], np.float32), 12)
    best = None
    for top in range(0, image.shape[0] - PAPER_TAKES, 40):
        for left in range(0, image.shape[1] - PAPER_TAKES, 40):
            patch = luma[top : top + PAPER_TAKES, left : left + PAPER_TAKES]
            score = patch.std() + abs(patch.mean() - 0.05)
            if best is None or score < best[0]:
                best = (score, top, left)
    _, top, left = best
    square = image[top : top + PAPER_TAKES, left : left + PAPER_TAKES]
    half = PAPER_TAKES // 2
    rolled = np.roll(square, (half, half), (0, 1))
    ramp = 1 - np.abs(np.linspace(-1, 1, PAPER_TAKES, dtype=np.float32))
    weight = np.minimum.outer(ramp, ramp)[..., None]
    rolled_weight = np.roll(weight, (half, half), (0, 1))
    tile = (square * weight + rolled * rolled_weight) / (weight + rolled_weight + 1e-6)
    tile = np.asarray(Image.fromarray((np.clip(tile, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((PAPER_SIZE, PAPER_SIZE), Image.LANCZOS))
    tile = tile.astype(np.float32) / 255
    # Only the grain is kept: the wall's slow light would show as a pattern where the tile repeats.
    slow = np.stack([ndimage.gaussian_filter(tile[..., c], PAPER_SIZE / 16, mode="wrap") for c in range(3)], -1)
    return tile - slow + tile.mean((0, 1))


def wander(rng, count, smooth):
    """A slow random line, count samples long, about -1 to 1."""
    line = ndimage.gaussian_filter(rng.standard_normal(count + 8 * int(smooth)), smooth, mode="wrap")
    line = line[4 * int(smooth) : 4 * int(smooth) + count]
    return line / (np.abs(line).max() + 1e-6)


def highlighter(shape, marks, rng):
    """How much of the highlighter covers each pixel: one stroke a word, laid from a little before it to a little
    past it, over the letters' bodies and not quite up to their capitals. A stroke by hand: tilted a hair, its edges
    not quite straight, its chisel ends cut on a slant and ragged where the tip lifts, streaked along its length where
    the felt laid more or less paint, and a little heavier along its edges, where the paint pools. The paint lies on
    the paper as paint does: it skips over the paper's tooth in specks, more as the tip runs dry towards the tail and
    along the edges, and it lies thicker and thinner in blotches. Then the camera takes it as it took the windows,
    its edges as soft as theirs and its blotches the size of their grain."""
    cover = np.zeros(shape, np.float32)
    for mark in marks:
        size = mark["size"] * SCALE
        start = (mark["left"] - 0.06 * mark["size"]) * SCALE
        end = (mark["right"] + 0.26 * mark["size"]) * SCALE
        middle = (mark["baseline"] - 0.32 * mark["size"]) * SCALE
        half = 0.55 * size
        top, bottom = int(middle - 2 * size), int(middle + 2 * size)
        left, right = int(start - size), int(end + size)
        y, x = np.mgrid[top:bottom, left:right].astype(np.float32)
        tilt = np.radians(rng.uniform(-0.9, 0.4))
        u = x - start
        v = (y - middle) - np.tan(tilt) * u
        # Its edges, wavering a little along its length.
        along = np.clip(u, 0, end - start).astype(int)
        upper = half * (1 + 0.04 * wander(rng, int(end - start) + 1, 6 * SCALE))[along]
        lower = half * (1 + 0.04 * wander(rng, int(end - start) + 1, 6 * SCALE))[along]
        edge = 0.35 * SCALE
        across = np.clip((v + upper) / edge, 0, 1) * np.clip((lower - v) / edge, 0, 1)
        # Its ends, cut on the chisel's slant and ragged across the stroke where the tip lifts.
        rows = np.clip(((v + 2 * size) / (4 * size)) * 4 * size, 0, 4 * size - 1).astype(int)
        slant = 0.18 * v
        head = start + slant + 0.5 * SCALE * wander(rng, int(4 * size), 0.8 * SCALE)[rows]
        tail = end + slant + 0.8 * SCALE * wander(rng, int(4 * size), 0.6 * SCALE)[rows]
        ends = np.clip((x - head) / edge, 0, 1) * np.clip((tail - x) / (1.5 * edge), 0, 1)
        # Its streaks, lines along it, and the paint pooled at its edges.
        streak = 0.93 + 0.07 * wander(rng, int(4 * size), 0.5 * SCALE)[rows]
        pool = 1 + 0.04 * np.exp(-np.minimum(v + upper, lower - v).clip(0) / (0.8 * SCALE))
        # The tooth: specks of bare paper, a few at the head, more towards the tail and the edges.
        tooth = ndimage.gaussian_filter(rng.standard_normal(u.shape).astype(np.float32), 0.4 * SCALE)
        tooth /= tooth.std()
        dry = np.clip(u / (end - start), 0, 1) + 1.5 * np.exp(-np.minimum(v + upper, lower - v).clip(0) / (0.6 * SCALE))
        bare = np.clip((tooth - (2.4 - 0.9 * dry)) / 0.5, 0, 1)
        stroke = np.clip(0.97 * across * ends * streak * pool * (1 - 0.85 * bare), 0, 1)
        window = cover[top:bottom, left:right]
        cover[top:bottom, left:right] = 1 - (1 - window) * (1 - stroke)
    # The blotches, then the lens.
    blotch = ndimage.gaussian_filter(rng.standard_normal(shape).astype(np.float32), 1.2 * SCALE)
    cover *= 1 + 0.05 * blotch / blotch.std()
    return np.clip(ndimage.gaussian_filter(cover, 0.6 * SCALE), 0, 1)


def screen_dots(shape, pitch, drift_x, drift_y):
    """The sign's screen, a grid of lit dots turned 45 degrees, 1 on a dot and 0 between, each dot drifted off the
    grid by drift (in pixels), as a screen photographed through a lens is."""
    y, x = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    x, y = x + drift_x, y + drift_y
    u, v = (x + y) / np.sqrt(2), (x - y) / np.sqrt(2)
    return 0.5 + 0.5 * np.cos(2 * np.pi * u / pitch) * np.cos(2 * np.pi * v / pitch)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--proof", help="also write the poster as a PNG into this folder")
    args = parser.parse_args()

    source = swap_windows(Image.open(os.path.join(HERE, "art", "reference.jpg")).convert("RGB"))
    size = (source.width * SCALE, source.height * SCALE)
    picture = np.asarray(source.resize(size, Image.LANCZOS)).astype(np.float32) / 255
    shape = picture.shape[:2]

    # The old passages come off the wall.
    picture = lift_type(picture, box_mask(shape, PASSAGES, 1.5 * SCALE))

    # The sign in place of the old one, and in one line on the folded strips, cut from the poster as it is lit.
    title = plate("title.png", size)
    bare = lift_sign(picture, title)
    picture, letters = light_sign(bare, title, shape)
    signed = picture

    # The highlighter goes over the companies before the passages are printed, so their letters print dark on it.
    with open(MARKS) as file:
        marks = json.load(file)["marks"]
    stroke = highlighter(shape, marks, np.random.default_rng(11))[..., None]
    picture = picture * (1 - stroke) + MARKER * stroke

    # The new passages go on in the old ones' place, a touch soft, as print on a print is. They are printed as the
    # reference prints them, as a difference: white on the dark wall, dark where they run into the sign's glow, and
    # gone under its letters.
    ink = ndimage.gaussian_filter(plate("body.png", size), 0.45 * SCALE) * (1 - np.clip(1.4 * letters, 0, 1))
    picture = picture * (1 - ink[..., None]) + np.abs(picture - INK) * ink[..., None]

    # Grain at the new size, a little stronger in the middle tones, as film's is.
    rng = np.random.default_rng(7)
    grains = {}

    def grained(image):
        if image.shape[:2] not in grains:
            grains[image.shape[:2]] = ndimage.gaussian_filter(rng.standard_normal(image.shape[:2]).astype(np.float32), 0.7)
        grain = grains[image.shape[:2]]
        luma = image @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        return image + (0.035 + 0.05 * luma * (1 - luma))[..., None] * grain[..., None]

    # The paper: the poster's bare wall, grain and all, as a tile. The page is made of it, round the poster and under it.
    sheet = paper(np.clip(grained(picture), 0, 1))
    write(Image.fromarray((sheet * 255 + 0.5).astype(np.uint8)), "poster-paper", args.proof)

    # The poster itself is only the light printed on that paper: the windows, the sign and its glow, the passages. The
    # wall is the paper's own dark, so what is no brighter than it comes off, and the page lays the rest over the paper
    # as light (a screen), so the wall it shows is the paper.
    floor = sheet.reshape(-1, 3).mean(0) + FLOOR
    # The folded strips are light already: their windows have the wall taken off as the poster's has, and their words
    # are the poster's sign as it is lit, without the passages and the highlighter that went on round it.
    # They are cut from the sign lit over no wall, so its glow comes whole and the same round every letter: the wall
    # round the poster's sign carries its windows' edges and the painter's light under the first e. Most of the glow
    # round the poster's letters is the photograph's, the old sign's light left on that wall, so it is laid back as a
    # haze falling off from the letters as the poster's does (WORD_HAZE), mottled as a photograph's light is.
    lone, _ = light_sign(np.zeros_like(bare), title, shape)
    weights = np.array([0.2126, 0.7152, 0.0722], np.float32)
    rng = np.random.default_rng(19)
    mottle = 1 + 0.15 * reference_noise(rng, shape, 3) + 0.1 * reference_noise(rng, shape, 10)
    reach, fall = WORD_HAZE
    # Never as bright as the letters, so the glow cannot thicken them.
    haze = np.minimum(reach * np.exp(-ndimage.distance_transform_edt(title < 0.5) / SCALE / fall) * mottle, reach)
    own = lone @ weights
    extra = np.clip((haze - own) / np.maximum(1 - own, 1e-3), 0, 1)[..., None] * SIGN / (SIGN @ weights)
    cuts = sign_words(1 - (1 - lone) * (1 - extra), title)
    strip = gridded(bare, floor, cuts, STRIP_GRID, STRIP_CELLS, STRIP_WORDS, STRIP_WORD, True)
    band = gridded(bare, floor, cuts, BAND_GRID, BAND_CELLS, BAND_WORDS, BAND_WORD, False)
    for name, image in (("poster", np.clip(picture - floor, 0, None)), ("poster-strip", strip), ("poster-band", band)):
        light = image
        lit = np.clip(light.max(-1) / 0.06, 0, 1)[..., None]
        light = grained(light) * lit + light * (1 - lit)
        write(Image.fromarray((np.clip(light, 0, 1) * 255 + 0.5).astype(np.uint8)), name, args.proof)


def write(image, name, proof):
    image.save(os.path.join(ROOT, "public", "objects", f"{name}.avif"), quality=82, subsampling="4:4:4", speed=2)
    if proof:
        os.makedirs(proof, exist_ok=True)
        image.save(os.path.join(proof, f"{name}.png"))

if __name__ == "__main__":
    main()
