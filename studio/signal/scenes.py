"""The scenes the signal stands in, one for each part of the day (src/lib/sky.ts picks one by the visitor's hour). Each is
painted here as plain colour, before studio/signal/print.py prints it with the signal in four-colour halftone. None of
them has blue in it, as blue fights the linen of the first page beside the spine.

A scene is painted in the wide print's frame: 480 px across, its rows counted down from the wide print's top, with the
signal's lamps where art/signal.png has them. The phone's print lets the signal down its taller sheet, so it is painted
in the same frame from a row above the top (`origin`, negative) and everything stays where it stands against the signal.
"""

import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
# The wide print's height, which the skies' gradients are measured against.
TALL = 5280
# The lamps' middles on art/signal.png and the colour each lights the air round it.
LAMPS = [((261, 289), (1.0, 0.25, 0.2)), ((515, 266), (1.0, 0.8, 0.25)), ((780, 244), (0.45, 1.0, 0.5))]

H = W = ORIGIN = 0
YY = XX = np.zeros((0, 0), np.float32)


def frame(h, w, origin):
    """Sets the frame the next scene is painted in: h rows from row origin, w across."""
    global H, W, ORIGIN, YY, XX
    H, W, ORIGIN = h, w, origin
    YY, XX = np.mgrid[0:h, 0:w].astype(np.float32)
    YY += origin


def noise(scale, seed, octaves=4):
    rng = np.random.default_rng(seed)
    out = np.zeros((H, W), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        s = scale / 2**o
        small = rng.standard_normal((int(H / max(s, 1)) + 3, int(W / max(s, 1)) + 3)).astype(np.float32)
        out += amp * np.asarray(Image.fromarray(small).resize((W + int(3 * s), H + int(3 * s)), Image.BICUBIC))[:H, :W]
        total += amp
        amp *= 0.5
    out /= total
    return (out - out.mean()) / (out.std() + 1e-6)


def grad(stops):
    """A sky from (share of the wide print's height, colour) stops, one colour a row."""
    ps = np.array([p for p, _ in stops])
    cs = np.array([c for _, c in stops], np.float32)
    rows = np.stack([np.interp(YY[:, 0] / TALL, ps, cs[:, k]) for k in range(3)], axis=1)
    return np.repeat(rows[:, None, :], W, axis=1)


def over(base, rgb, mask):
    m = np.clip(mask, 0, 1)[..., None]
    return base * (1 - m) + np.asarray(rgb, np.float32) * m


def disc(cy, cx, r, soft=1.5):
    return np.clip((r - np.hypot(YY - cy, XX - cx)) / soft, 0, 1)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def cumulus(cy, cx, size, seed):
    """A puffy cloud: a cluster of discs over a flat underside, as a soft mask."""
    rng = np.random.default_rng(seed)
    m = np.zeros((H, W), np.float32)
    for _ in range(9):
        dx = rng.uniform(-1.1, 1.1) * size
        dy = -abs(rng.normal(0, 0.35)) * size
        r = size * rng.uniform(0.35, 0.6) * (1 - abs(dx) / (2.2 * size))
        m = np.maximum(m, disc(cy + dy, cx + dx, r, 2))
    return m * np.clip((cy + 0.25 * size - YY) / 6, 0, 1)


def clouds(base, spots, light, dark, seed=0):
    """Cumulus at (row, column, size) spots, lit from above and shading to dark underneath."""
    wob = noise(30, 3)
    for i, (cy, cx, size) in enumerate(spots):
        if cy + size < ORIGIN or cy - 2 * size > ORIGIN + H:
            continue
        t = np.clip((YY - (cy - size)) / (1.3 * size), 0, 1)[..., None]
        colour = np.asarray(light, np.float32) * (1 - t) + np.asarray(dark, np.float32) * t + 0.05 * wob[..., None]
        base = over(base, colour, cumulus(cy, cx, size, seed + i))
    return base


def hills(base, y, colour, amp, freq, seed, tex=None):
    ridge = y + amp * np.sin(XX / freq + seed) + 0.5 * amp * noise(70, seed, 3)
    colour = np.asarray(colour, np.float32)
    if tex is not None:
        colour = colour * (1 + tex[..., None])
    return over(base, colour, np.clip((YY - ridge) / 2, 0, 1))


def stars(base, count, top, bottom, seed, colour):
    rng = np.random.default_rng(seed)
    ys, xs = rng.uniform(top, bottom, count) - ORIGIN, rng.uniform(0, W, count)
    keep = (ys >= 0) & (ys < H)
    dots = np.zeros((H, W), np.float32)
    dots[ys[keep].astype(int), xs[keep].astype(int)] = rng.uniform(0.4, 1, count)[keep]
    return over(base, colour, np.clip(ndimage.gaussian_filter(dots, 1.3) * 18, 0, 1))


def moon(base, cy, cx, r, halo_colour, tint):
    halo = np.exp(-np.clip(np.hypot(YY - cy, XX - cx) - r, 0, None) / r)
    base = base + 0.3 * halo[..., None] * (np.asarray(halo_colour, np.float32) - base)
    craters = np.clip(noise(25, 7, 3) * 0.5 + 0.5, 0, 1)[..., None]
    return over(base, np.asarray(tint, np.float32) - np.array([0.1, 0.12, 0.12], np.float32) * craters, disc(cy, cx, r, 2))


def glow(base, strength, reach):
    """The lamps lit: each one's colour blooming into the air round the housing."""
    for (y, x), colour in LAMPS:
        g = np.exp(-(((YY - y) ** 2 + (XX - x) ** 2) / (2 * reach**2)))
        base = base + strength * g[..., None] * np.asarray(colour, np.float32) * 0.85
    return np.clip(base, 0, 1)


def paste(base, img, cy, cx, scale, angle=0):
    img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    if angle:
        img = img.rotate(angle, expand=True, resample=Image.BICUBIC)
    a = np.asarray(img, np.float32) / 255
    y0, x0 = int(cy - ORIGIN - img.height / 2), int(cx - img.width / 2)
    ys, xs = max(0, -y0), max(0, -x0)
    ye, xe = min(img.height, H - y0), min(img.width, W - x0)
    if ye <= ys or xe <= xs:
        return base
    patch = a[ys:ye, xs:xe]
    region = base[y0 + ys : y0 + ye, x0 + xs : x0 + xe]
    base[y0 + ys : y0 + ye, x0 + xs : x0 + xe] = region * (1 - patch[..., 3:]) + patch[..., :3] * patch[..., 3:]
    return base


def birds(base, spots, colour):
    """Little V's of birds far off, at (row, column, size) spots."""
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for y, x, s in spots:
        y -= ORIGIN
        d.line([(x - s, y - s * 0.45), (x - s * 0.15, y), (x, y - s * 0.2), (x + s * 0.15, y), (x + s, y - s * 0.45)], fill=255, width=max(2, int(s / 5)), joint="curve")
    return over(base, colour, ndimage.gaussian_filter(np.asarray(im, np.float32) / 255, 0.6))


def bee(size, seed):
    """A fat bumblebee from above, as an RGBA cut-out."""
    s = int(size)
    im = Image.new("RGBA", (s * 2, s * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s
    d.ellipse((c - s * 0.75, c - s * 0.85, c - s * 0.05, c - s * 0.2), fill=(235, 240, 245, 170))
    d.ellipse((c + s * 0.05, c - s * 0.85, c + s * 0.75, c - s * 0.2), fill=(235, 240, 245, 170))
    body = (c - s * 0.55, c - s * 0.35, c + s * 0.55, c + s * 0.45)
    d.ellipse(body, fill=(240, 180, 30, 255))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse(body, fill=255)
    stripes = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripes)
    for k in (-0.15, 0.2):
        sd.rectangle((c + s * k, c - s, c + s * (k + 0.16), c + s), fill=(25, 20, 15, 255))
    sd.rectangle((c + s * 0.38, c - s, c + s * 0.6, c + s), fill=(25, 20, 15, 255))
    im.paste(stripes, (0, 0), Image.composite(stripes, Image.new("RGBA", im.size), mask).getchannel("A"))
    d.ellipse((c - s * 0.85, c - s * 0.22, c - s * 0.4, c + s * 0.25), fill=(25, 20, 15, 255))
    return im.rotate(np.random.default_rng(seed).uniform(-30, 30), expand=True, resample=Image.BICUBIC)


# Each scene returns its colour and how it turns the cats' shadows (print.py's daylight), the darker the more.


def dawn():
    """Sunrise: lilac overhead, a pink band, a tangerine sun just up behind distant mauve hills going plum nearer."""
    b = grad([(0, (0.45, 0.38, 0.7)), (0.15, (0.85, 0.52, 0.72)), (0.32, (0.99, 0.7, 0.55)), (0.4, (0.99, 0.82, 0.6)), (1, (0.99, 0.85, 0.65))])
    b = over(b, (1.0, 0.55, 0.2), disc(1820, 150, 150, 2))
    for k, (y, c) in enumerate([(1790, (0.7, 0.5, 0.62)), (1880, (0.56, 0.36, 0.48)), (1990, (0.4, 0.22, 0.34)), (2120, (0.27, 0.13, 0.22))]):
        b = hills(b, y, c, 40, 70 + 20 * k, 20 + k)
    return b, (0.02, -0.06, 0.06)


def morning():
    """Morning over wheat: a butter sky with apricot clouds, rolling wheat combed by the wind, a lone olive tree."""
    b = grad([(0, (0.99, 0.74, 0.42)), (0.3, (0.99, 0.86, 0.56)), (1, (0.99, 0.92, 0.7))])
    b = clouds(b, [(-1500, 80, 120), (-700, 420, 110), (60, 400, 120), (480, 500, 110), (1120, 470, 100), (1450, 30, 110)], (1.0, 0.95, 0.82), (0.98, 0.7, 0.5), 40)
    streak = np.asarray(Image.fromarray(noise(6, 8, 2)).resize((W, max(1, H // 6))).resize((W, H)), np.float32)
    comb = 0.08 * np.sin(XX / 3 + 4 * streak + YY / 40)
    b = hills(b, 1750, (0.86, 0.62, 0.3), 35, 120, 2, comb)
    tree = disc(1700, 395, 45, 2) + disc(1690, 360, 34, 2) + disc(1685, 425, 32, 2)
    b = over(b, (0.4, 0.4, 0.2), np.clip(tree, 0, 1))
    b = over(b, (0.3, 0.22, 0.14), ((np.abs(XX - 392) < 5) & (YY > 1700) & (YY < 1765)).astype(np.float32))
    b = hills(b, 1880, (0.9, 0.7, 0.34), 40, 100, 6, comb)
    b = hills(b, 2050, (0.82, 0.56, 0.24), 45, 80, 9, comb * 1.3)
    b = birds(b, [(-900, 400, 14), (-870, 430, 10), (300, 440, 14), (330, 470, 10), (1250, 60, 12)], (0.45, 0.25, 0.15))
    return b, (0.03, -0.02, -0.08)


def midday():
    """A hot noon: orange overhead melting to butter, fat cream clouds, bees, and a field of the signal's own sunflower
    below green hills."""
    b = grad([(0, (0.92, 0.34, 0.12)), (0.25, (0.97, 0.6, 0.22)), (0.5, (0.99, 0.84, 0.45)), (1, (0.99, 0.9, 0.6))])
    b = clouds(b, [(-1600, 380, 110), (-950, 90, 120), (-350, 430, 100), (90, 120, 110), (420, 470, 120), (900, 470, 110), (1250, 20, 100), (1500, 440, 115), (1820, 120, 105)], (1.0, 0.97, 0.88), (0.98, 0.78, 0.6))
    b = over(b, (0.36, 0.55, 0.25), np.clip((YY - (1950 + 60 * np.sin(XX / 90) + 25 * noise(60, 9))) / 2, 0, 1))
    sun = Image.open(os.path.join(HERE, "art", "sunflower.png")).convert("RGBA")
    rng = np.random.default_rng(4)
    for row, y in enumerate(range(2000, ORIGIN + H + 200, 110)):
        for x in np.linspace(-40, W + 40, 6) + rng.uniform(-35, 35, 6) + (row % 2) * 45:
            b = over(b, (0.2, 0.38, 0.14), np.clip(1 - np.abs(XX - x) / 5, 0, 1) * (YY > y) * (YY < y + 260))
            b = paste(b, sun, y, x, rng.uniform(0.16, 0.24), rng.uniform(-25, 25))
    for i, (cy, cx, s) in enumerate([(-1200, 420, 32), (-500, 70, 28), (200, 400, 34), (560, 60, 28), (900, 440, 30), (1250, 50, 36), (1560, 430, 26)]):
        b = paste(b, bee(s, i), cy, cx, 1.0)
    return b, (-0.02, -0.04, -0.06)


def afternoon():
    """A spring afternoon: a peach-pink sky with rosy clouds over olive hills thick with orange poppies."""
    b = grad([(0, (0.97, 0.6, 0.56)), (0.25, (0.99, 0.76, 0.64)), (1, (0.99, 0.88, 0.75))])
    b = clouds(b, [(-1400, 100, 110), (-650, 440, 105), (80, 420, 110), (560, 490, 110), (1050, 470, 100), (1400, 20, 105)], (1.0, 0.92, 0.86), (0.95, 0.66, 0.62), 70)
    b = hills(b, 1700, (0.62, 0.64, 0.38), 40, 130, 2)
    b = hills(b, 1880, (0.5, 0.56, 0.28), 45, 95, 4)
    rng = np.random.default_rng(9)
    petals = np.zeros((H, W), np.float32)
    hearts = np.zeros((H, W), np.float32)
    foot = ORIGIN + H
    for _ in range(int(900 * (foot - 1720) / 1480)):
        y = rng.uniform(1720, foot)
        x, r = rng.uniform(0, W), 6 + 20 * np.clip((y - 1700) / 600, 0.15, 1)
        if y < 1880 and rng.random() < 0.3:
            continue
        y0, y1 = int(max(0, y - ORIGIN - r - 2)), int(min(H, y - ORIGIN + r + 2))
        x0, x1 = int(max(0, x - r - 2)), int(min(W, x + r + 2))
        yy, xx = YY[y0:y1, x0:x1], XX[y0:y1, x0:x1]
        shape = np.clip((r * (0.8 + 0.2 * np.cos(4 * np.arctan2(yy - y, xx - x))) - np.hypot(yy - y, (xx - x) * 0.85)) / 1.5, 0, 1)
        petals[y0:y1, x0:x1] = np.maximum(petals[y0:y1, x0:x1], shape)
        hearts[y0:y1, x0:x1] = np.maximum(hearts[y0:y1, x0:x1], np.clip((r * 0.25 - np.hypot(yy - y, xx - x)) / 1.2, 0, 1))
    b = over(b, (0.97, 0.42, 0.16), petals)
    return over(b, (0.2, 0.12, 0.1), hearts), (0.04, -0.03, -0.06)


def golden_hour():
    """A 70s poster: a huge tangerine sun behind the signal's head, cream rays fanning from it over a peach sky."""
    cy, cx = 700, 300
    rays = smooth((np.sin(np.arctan2(YY - cy, XX - cx) * 18) + 0.15) * 6)
    b = grad([(0, (0.98, 0.62, 0.45)), (0.3, (0.99, 0.78, 0.6)), (1, (0.99, 0.88, 0.72))])
    b = over(b, (0.99, 0.9, 0.74), rays * 0.85)
    b = over(b, (0.99, 0.45, 0.12), disc(cy, cx, 330, 2))
    b = over(b, (1.0, 0.62, 0.2), disc(cy, cx, 230, 2))
    b = hills(b, 1900, (0.86, 0.42, 0.3), 30, 110, 3)
    b = hills(b, 2050, (0.62, 0.26, 0.2), 40, 90, 5)
    return b, (0.04, -0.03, -0.08)


def sunset():
    """A 70s sunset: a striped sun sinking into bands of mustard, orange, rust and brown."""
    b = grad([(0, (0.99, 0.86, 0.62)), (1, (0.99, 0.86, 0.62))])
    cy, cx, r = 1200, 300, 260
    cuts = np.zeros((H, W), np.float32)
    for k, y in enumerate(range(cy - 40, cy + r, 46)):
        cuts = np.maximum(cuts, ((YY > y) & (YY < y + 8 + 3 * k)).astype(np.float32))
    t = np.clip((YY - (cy - r)) / (2 * r), 0, 1)[..., None]
    b = over(b, np.array([0.99, 0.75, 0.25], np.float32) * (1 - t) + np.array([0.95, 0.35, 0.2], np.float32) * t, disc(cy, cx, r, 2) * (1 - cuts))
    for y, c in [(1480, (0.98, 0.72, 0.22)), (1620, (0.96, 0.52, 0.18)), (1760, (0.82, 0.3, 0.18)), (1900, (0.55, 0.2, 0.18)), (2040, (0.35, 0.16, 0.16))]:
        b = over(b, c, np.clip((YY - y) / 1.5, 0, 1))
    return b, (0.03, -0.04, -0.08)


def afterglow():
    """The last light: an apricot sky going rose overhead, a pale sun on the rim, flat-topped rust mesas into haze."""
    b = grad([(0, (0.86, 0.45, 0.45)), (0.2, (0.97, 0.66, 0.5)), (0.36, (0.99, 0.82, 0.6)), (1, (0.99, 0.86, 0.66))])
    b = over(b, (1.0, 0.93, 0.75), disc(1560, 390, 85, 2))
    b = b + 0.2 * np.exp(-np.hypot(YY - 1560, XX - 390) / 160)[..., None] * (np.array([1, 0.9, 0.7], np.float32) - b)
    for y, c, seed in [(1640, (0.9, 0.55, 0.45), 1), (1760, (0.78, 0.4, 0.32), 2), (1900, (0.6, 0.27, 0.22), 3), (2080, (0.42, 0.18, 0.16), 4)]:
        rng = np.random.default_rng(seed)
        top = np.full(W, float(y))
        for _ in range(3):
            c0, half, lift = rng.uniform(0, W), rng.uniform(80, 170), rng.uniform(45, 95)
            top = np.minimum(top, y - lift * smooth((half - np.abs(np.arange(W) - c0)) / 10))
        b = over(b, c, np.clip((YY - (top[None, :] + 4 * noise(20, seed, 2))) / 1.5, 0, 1))
    b = birds(b, [(-1100, 120, 14), (-1075, 150, 10), (1350, 420, 16), (1395, 455, 11), (1420, 390, 12)], (0.42, 0.18, 0.16))
    return b, (0.03, -0.04, -0.07)


def dusk():
    """The minute after dusk: plum-rose overhead fading to peach, a thin crescent moon, the first stars, the lamps just
    lit, warm brown hills."""
    b = grad([(0, (0.45, 0.2, 0.3)), (0.18, (0.78, 0.42, 0.45)), (0.33, (0.97, 0.66, 0.52)), (1, (0.99, 0.8, 0.6))])
    b = stars(b, 110, min(ORIGIN, 0), 1300, 5, (1.0, 0.95, 0.85))
    b = over(b, (1.0, 0.95, 0.8), np.clip(disc(1150, 420, 55) - disc(1130, 445, 52), 0, 1))
    b = glow(b, 0.45, 110)
    b = hills(b, 1800, (0.7, 0.42, 0.4), 30, 120, 3)
    b = hills(b, 1960, (0.48, 0.26, 0.26), 40, 90, 5)
    b = hills(b, 2120, (0.3, 0.16, 0.18), 45, 70, 8)
    return b, (0.04, -0.05, -0.02)


def night():
    """Deep night with no blue in it: an oxblood-plum sky, warm stars, a big cream moon, and the lamps fully lit over
    black-brown hills."""
    b = grad([(0, (0.1, 0.04, 0.07)), (0.2, (0.2, 0.08, 0.11)), (0.38, (0.32, 0.13, 0.14)), (1, (0.36, 0.15, 0.14))])
    b = stars(b, 220 + max(0, -ORIGIN) // 8, min(ORIGIN, 0), 1800, 21, (1.0, 0.9, 0.72))
    b = moon(b, 1430, 340, 110, (1.0, 0.85, 0.6), (0.98, 0.92, 0.74))
    b = glow(b, 1.0, 120)
    b = hills(b, 1880, (0.2, 0.09, 0.1), 35, 110, 3)
    b = hills(b, 2050, (0.11, 0.05, 0.06), 45, 85, 6)
    return b, (0.02, -0.08, -0.06)


SCENES = {f.__name__.replace("_", "-"): f for f in (dawn, morning, midday, afternoon, golden_hour, sunset, afterglow, dusk, night)}


def paint(name, h, w, origin):
    """The scene called name, h rows from row origin of the wide frame, as colour, and its shadows' turn."""
    frame(h, w, origin)
    rgb, shade = SCENES[name]()
    return np.clip(rgb, 0, 1).astype(np.float32), np.asarray(shade, np.float32)
