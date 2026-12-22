"""Flat vector-style art for Jingle Flap.

Everything is drawn once at 2-4x resolution and smooth-scaled down, then cached as a
sprite. The result is crisp, anti-aliased shapes (like an SVG) without any image files
except the TeamCity logo and the fonts. All coordinates are in "design pixels".
"""
from __future__ import annotations

import functools
import hashlib
import math
import os
import random

import pygame

W, H = 900, 600
GROUND_Y = 530
GROUND_H = 70
PIPE_W = 78

FONT_PATHS = {"regular": None, "bold": None}  # set by the app
LOGO = None  # TeamCity logo surface, set by the app

WHITE = (255, 255, 255)
SNOW = (250, 252, 255)
INK = (22, 28, 40)
RED = (212, 38, 52)
DARK_RED = (150, 22, 38)
GOLD = (255, 204, 74)
WOOD = (146, 92, 56)
WOOD_D = (112, 68, 42)
GREEN = (30, 132, 84)

_fonts = {}


def font(size, bold=False):
    key = (int(size), bold)
    f = _fonts.get(key)
    if f is None:
        f = _fonts[key] = pygame.font.Font(FONT_PATHS["bold" if bold else "regular"], int(size))
    return f


class Pen:
    """Draws in design pixels onto a surface that is k times larger."""

    def __init__(self, surf, k):
        self.s, self.k = surf, k

    def _pt(self, p):
        return (p[0] * self.k, p[1] * self.k)

    def _w(self, w):
        return max(1, int(round(w * self.k)))

    def _box(self, r):
        k = self.k
        return (r[0] * k, r[1] * k, r[2] * k, r[3] * k)

    def rect(self, color, r, width=0, radius=0):
        pygame.draw.rect(self.s, color, self._box(r), self._w(width) if width else 0,
                         border_radius=int(radius * self.k))

    def circle(self, color, c, r, width=0):
        pygame.draw.circle(self.s, color, self._pt(c), r * self.k, self._w(width) if width else 0)

    def ellipse(self, color, r, width=0):
        pygame.draw.ellipse(self.s, color, self._box(r), self._w(width) if width else 0)

    def poly(self, color, pts, width=0):
        pygame.draw.polygon(self.s, color, [self._pt(p) for p in pts], self._w(width) if width else 0)

    def line(self, color, a, b, width=1):
        pygame.draw.line(self.s, color, self._pt(a), self._pt(b), self._w(width))

    def lines(self, color, pts, width=1, closed=False):
        pygame.draw.lines(self.s, color, closed, [self._pt(p) for p in pts], self._w(width))

    def image(self, img, center, size):
        w, h = int(size[0] * self.k), int(size[1] * self.k)
        im = pygame.transform.smoothscale(img, (w, h))
        self.s.blit(im, (center[0] * self.k - w / 2, center[1] * self.k - h / 2))

    def text(self, s, size, color, center, bold=True):
        im = font(size * self.k, bold).render(s, True, color)
        self.s.blit(im, (center[0] * self.k - im.get_width() / 2, center[1] * self.k - im.get_height() / 2))

    def overlay(self, fn):
        """Draw translucent shapes (fn gets a Pen on a clear layer) and blend them on top."""
        layer = pygame.Surface(self.s.get_size(), pygame.SRCALPHA)
        fn(Pen(layer, self.k))
        self.s.blit(layer, (0, 0))


def sprite(w, h, fn, k=3, halo=(255, 255, 255), scale=1.0):
    """Render fn(Pen) at k-times resolution and smooth-scale down. `halo` is the colour that
    bleeds into anti-aliased edges (pick the sprite's outline colour to avoid light/dark fringes)."""
    fw, fh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    big = pygame.Surface((fw * k, fh * k), pygame.SRCALPHA)
    big.fill(tuple(halo) + (0,))
    fn(Pen(big, k * scale))
    return pygame.transform.smoothscale(big, (fw, fh))


# ---------------------------------------------------------------- baked sprites
# Drawing the sprites at 3-4x size is slow in a browser (Python runs inside WebAssembly). So the web build
# draws them ONCE on a normal computer (bake_assets.py) and saves PNGs; the game then just loads those.
# The file name includes a hash of this file, so out-of-date PNGs are ignored automatically.
BAKE_DIR = None   # folder with the baked PNGs (set by the app); None = always draw
BAKING = False    # True only inside bake_assets.py: save every sprite that gets drawn
try:
    with open(__file__, "rb") as _f:
        _SRC = hashlib.md5(_f.read()).hexdigest()[:8]
except OSError:
    _SRC = "nosrc"


def baked(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kw):
        if BAKE_DIR is None:
            return fn(*args, **kw)
        name = "%s_%s_%s" % (fn.__name__, _SRC, hashlib.md5(repr((args, sorted(kw.items()))).encode()).hexdigest()[:10])
        alpha_path = os.path.join(BAKE_DIR, name + "_a.png")
        solid_path = os.path.join(BAKE_DIR, name + "_o.png")
        try:
            if os.path.exists(alpha_path):
                return pygame.image.load(alpha_path).convert_alpha()
            if os.path.exists(solid_path):
                return pygame.image.load(solid_path).convert()
        except Exception:
            pass  # unreadable file: just draw it
        surf = fn(*args, **kw)
        if BAKING:
            os.makedirs(BAKE_DIR, exist_ok=True)
            pygame.image.save(surf, alpha_path if surf.get_flags() & pygame.SRCALPHA else solid_path)
        return surf
    return wrapper


def darker(c, f=0.8):
    return tuple(int(v * f) for v in c[:3])


def gradient(w, h, top, bottom):
    s = pygame.Surface((w, h))
    for y in range(h):
        t = y / (h - 1)
        pygame.draw.line(s, tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)), (0, y), (w, y))
    return s


# ----------------------------------------------------------------- themes
# Flat, pastel scenery inspired by the reference: pale sky, layered pine silhouettes,
# snowy ground. Later levels move through the evening into the night.
THEMES = {
    "day": dict(top=(150, 206, 240), bottom=(216, 238, 250), mt_back=(226, 240, 252), mt_front=(204, 226, 246),
                pine=(160, 202, 230), tint=(255, 255, 255), night=0.0, aurora=False),
    "sunrise": dict(top=(176, 196, 246), bottom=(254, 224, 224), mt_back=(236, 228, 248), mt_front=(214, 206, 238),
                    pine=(180, 176, 222), tint=(248, 238, 252), night=0.1, aurora=False),
    "candy": dict(top=(120, 200, 196), bottom=(232, 250, 240), mt_back=(228, 248, 244), mt_front=(198, 234, 226),
                  pine=(150, 206, 196), tint=(255, 255, 255), night=0.0, aurora=False),
    "polar": dict(top=(26, 48, 108), bottom=(112, 162, 216), mt_back=(150, 186, 228), mt_front=(116, 154, 206),
                  pine=(80, 116, 176), tint=(150, 168, 216), night=0.8, aurora=False),
    "aurora": dict(top=(10, 18, 54), bottom=(34, 74, 112), mt_back=(66, 92, 138), mt_front=(48, 72, 120),
                   pine=(34, 56, 100), tint=(104, 120, 176), night=1.0, aurora=True),
}


def pine(p, cx, base, h, color, tiers=5):
    half_max = h * 0.2
    for i in range(tiers):
        apex = base - h + i * h * 0.16
        bot = apex + h * 0.3
        half = half_max * (0.35 + 0.65 * (i + 1) / tiers)
        p.poly(color, [(cx - half, bot), (cx + half, bot), (cx, apex)])
    p.rect(color, (cx - h * 0.025, base - h * 0.08, h * 0.05, h * 0.1))


@baked
def mountains(theme):
    th = THEMES[theme]
    LH = 330

    def fn(p):
        for color, base, amp, ks, ph in ((th["mt_back"], LH - 70, 175, (2, 3), (0.4, 1.9)),
                                         (th["mt_front"], LH - 24, 105, (3, 5), (2.4, 0.7))):
            pts = [(0, LH)]
            for x in range(0, W + 1, 6):
                y = base - amp * (0.62 * abs(math.sin(math.pi * ks[0] * x / W + ph[0])) ** 0.9
                                  + 0.38 * abs(math.sin(math.pi * ks[1] * x / W + ph[1])))
                pts.append((x, y))
            pts.append((W, LH))
            p.poly(color, pts)

    return sprite(W, LH, fn, k=2, halo=th["mt_front"])


@baked
def far_pines(theme):
    th = THEMES[theme]
    rnd = random.Random(5)
    LH = 280

    def fn(p):
        n = 17
        for i in range(n):
            cx = (i + 0.5) * W / n + rnd.uniform(-12, 12)
            pine(p, cx, LH - 8, rnd.uniform(130, 235), th["pine"])

    return sprite(W, LH, fn, k=2, halo=th["pine"])


@baked
def sky(theme):
    th = THEMES[theme]
    return gradient(W, H, th["top"], th["bottom"])


@baked
def sparkle(size, color=WHITE):
    r = size

    def fn(p):
        c = r + 1
        pts = [(c, c - r), (c + r * 0.2, c - r * 0.2), (c + r, c), (c + r * 0.2, c + r * 0.2), (c, c + r),
               (c - r * 0.2, c + r * 0.2), (c - r, c), (c - r * 0.2, c - r * 0.2)]
        p.poly(color, pts)

    return sprite(2 * r + 2, 2 * r + 2, fn, k=4, halo=color)


@baked
def moon():
    def fn(p):
        p.circle((255, 246, 200, 40), (50, 50), 46)
        p.circle((255, 246, 200, 70), (50, 50), 36)
        p.circle((255, 244, 196), (50, 50), 24)
        p.circle((0, 0, 0, 0), (59, 44), 21)  # carve the crescent

    return sprite(100, 100, fn, k=4, halo=(255, 244, 196))


@baked
def aurora_band():
    def fn(p):
        bands = [((70, 255, 170), 100, 0.0, 2), ((90, 190, 255), 140, 2.0, 3), ((190, 130, 255), 80, 4.0, 1)]
        for color, cy, ph, k in bands:
            for x in range(0, W, 3):
                c = cy + 46 * math.sin(2 * math.pi * k * x / W + ph)
                h = 70 + 30 * math.sin(2 * math.pi * (k + 1) * x / W + ph)
                for j in range(12):
                    a = int(64 * (1 - j / 12) ** 1.5)
                    p.rect(color + (a,), (x, c - h / 2 + j * h / 12, 3, h / 12 + 1))

    return sprite(W, 300, fn, k=1, halo=(90, 220, 200))


# ------------------------------------------------------------------ props
def box(p, x, y, w, h, color, ribbon=(255, 255, 255), bow=True):
    p.rect(color, (x, y, w, h), radius=2.5)
    p.rect(darker(color, 0.82), (x + w / 2, y, w / 2, h), radius=2.5)
    p.rect(color, (x, y, w / 2 + 1, h), radius=2.5)
    p.rect(ribbon, (x + w * 0.4, y, w * 0.2, h))
    p.rect(ribbon, (x, y + h * 0.4, w, h * 0.18))
    if bow:
        p.ellipse(ribbon, (x + w * 0.2, y - h * 0.22, w * 0.3, h * 0.26))
        p.ellipse(ribbon, (x + w * 0.5, y - h * 0.22, w * 0.3, h * 0.26))
        p.circle(darker(ribbon, 0.85), (x + w * 0.5, y - h * 0.08), h * 0.07)


def deco_tree(w, h, seed, star=False):
    rnd = random.Random(seed)
    green, dark = (30, 106, 102), (22, 84, 92)
    colors = [(226, 56, 62), (255, 204, 74), (88, 150, 240), (236, 110, 170), (250, 250, 250)]

    def fn(p):
        cx = w / 2
        trunk = 12
        p.rect(WOOD_D, (cx - 7, h - trunk, 14, trunk))
        tiers = 4
        usable = h - trunk - 6
        tier_h = usable * 0.44
        step = (usable - tier_h) / (tiers - 1)
        for i in range(tiers):
            apex = 6 + i * step
            bot = apex + tier_h
            half = w * 0.5 * (0.40 + 0.60 * (i + 1) / tiers)
            p.poly(green, [(cx - half, bot), (cx + half, bot), (cx, apex)])
            p.poly(dark, [(cx, apex), (cx + half, bot), (cx + half * 0.1, bot)])
            if i == 0:
                p.poly(SNOW, [(cx - half * 0.3, apex + tier_h * 0.32), (cx + half * 0.3, apex + tier_h * 0.32),
                              (cx, apex)])
            for fx in (-0.62, -0.2, 0.25, 0.65):
                bw = half * 0.55 * rnd.uniform(0.8, 1.15)
                p.ellipse(SNOW, (cx + fx * half - bw / 2, bot - tier_h * 0.08, bw, tier_h * 0.17))
            pts = [(cx - half * 0.62 + j * half * 0.248, apex + tier_h * (0.52 + 0.12 * (j % 2))) for j in range(6)]
            p.lines((255, 214, 90), pts, 1.2)
            for q in pts:
                p.circle(rnd.choice(colors), q, 2.2)
            for _ in range(2):
                ox = cx + rnd.uniform(-0.5, 0.5) * half
                oy = apex + tier_h * rnd.uniform(0.66, 0.84)
                col = rnd.choice(colors)
                p.circle(col, (ox, oy), 3.4)
                p.circle((255, 255, 255), (ox - 1, oy - 1.1), 0.9)
        if star:
            p.poly(GOLD, [(cx + math.cos(-math.pi / 2 + i * math.pi / 5) * (8 if i % 2 == 0 else 3.6),
                           5 + math.sin(-math.pi / 2 + i * math.pi / 5) * (8 if i % 2 == 0 else 3.6) + 2)
                          for i in range(10)])

    return sprite(w, h, fn, k=3, halo=green)


def cabin():
    w, h = 250, 226

    def fn(p):
        oy = 34
        wall, wall_d = (154, 96, 58), (122, 74, 46)
        p.rect(wall, (34, oy + 86, 182, 104), radius=3)
        for i in range(6):
            p.line(wall_d, (34, oy + 100 + i * 16), (216, oy + 100 + i * 16), 2.2)
        # chimney + smoke
        p.rect((156, 84, 66), (158, oy + 4, 24, 52))
        p.rect(SNOW, (154, oy, 32, 9), radius=3)
        for cx, cy, r, a in ((170, 22, 6, 150), (176, 10, 8, 120), (186, 2, 8, 90)):
            p.circle((255, 255, 255, a), (cx, cy), r)
        # roof: wooden trim under a thick snow layer
        p.poly(WOOD_D, [(8, oy + 96), (125, oy + 18), (242, oy + 96)])
        p.poly(SNOW, [(16, oy + 91), (125, oy + 24), (234, oy + 91)])
        p.poly((218, 233, 248), [(125, oy + 24), (234, oy + 91), (125, oy + 91)])
        for fx in (30, 62, 98, 140, 178, 212):
            p.ellipse(SNOW, (fx - 16, oy + 82, 32, 16))
        # attic window
        p.circle((255, 202, 92), (125, oy + 62), 11)
        p.circle(WOOD_D, (125, oy + 62), 11, 3)
        p.line(WOOD_D, (125, oy + 51), (125, oy + 73), 2)
        # garland
        pts = [(40 + i * 14.5, oy + 104 + 10 * math.sin(math.pi * i / 12)) for i in range(13)]
        p.lines((46, 130, 90), pts, 3)
        for i, q in enumerate(pts[1::2]):
            p.circle((226, 56, 62) if i % 2 == 0 else (88, 150, 240), (q[0], q[1] + 3), 3)
        # door and windows
        p.rect((112, 70, 46), (100, oy + 122, 38, 68), radius=3)
        p.rect(WOOD_D, (100, oy + 122, 38, 68), 2.2, radius=3)
        p.rect((132, 86, 52), (106, oy + 130, 11, 22))
        p.rect((132, 86, 52), (121, oy + 130, 11, 22))
        p.circle(GOLD, (131, oy + 160), 2.2)
        p.rect((255, 206, 96), (160, oy + 124, 36, 36), radius=3)
        p.rect(WOOD_D, (160, oy + 124, 36, 36), 3, radius=3)
        p.line(WOOD_D, (178, oy + 124), (178, oy + 160), 2.2)
        p.rect((255, 206, 96), (50, oy + 124, 34, 34), radius=3)
        p.rect(WOOD_D, (50, oy + 124, 34, 34), 3, radius=3)
        p.line(WOOD_D, (67, oy + 124), (67, oy + 158), 2.2)
        p.ellipse(SNOW, (24, oy + 182, 202, 14))

    return sprite(w, h, fn, k=3, halo=(154, 96, 58))


def sign():
    def fn(p):
        p.rect(WOOD_D, (47, 38, 8, 56))
        p.rect((158, 106, 64), (4, 6, 96, 42), radius=5)
        p.rect(WOOD_D, (4, 6, 96, 42), 2.4, radius=5)
        p.ellipse(SNOW, (2, 0, 100, 12))
        p.text("MERRY", 11, (252, 232, 192), (52, 22))
        p.text("CHRISTMAS", 11, (252, 232, 192), (52, 36))
        p.ellipse(SNOW, (36, 88, 32, 10))

    return sprite(104, 100, fn, k=4, halo=(158, 106, 64))


def lamp():
    def fn(p):
        p.circle((255, 232, 150, 60), (20, 26), 20)
        p.circle((255, 232, 150, 60), (20, 26), 13)
        p.rect((64, 58, 96), (17.5, 40, 5, 90))
        p.rect((64, 58, 96), (11, 124, 18, 6), radius=2)
        p.rect((255, 214, 110), (11, 14, 18, 24), radius=3)
        p.rect((64, 58, 96), (11, 14, 18, 24), 2.2, radius=3)
        p.poly((64, 58, 96), [(8, 15), (32, 15), (20, 4)])
        p.ellipse(SNOW, (9, 1, 22, 8))

    return sprite(40, 130, fn, k=4, halo=(64, 58, 96))


def bridge():
    w, h = 200, 84

    def fn(p):
        p.ellipse((184, 216, 242), (6, 62, 188, 20))
        p.ellipse((214, 232, 248), (30, 66, 140, 8))
        top, bot = [], []
        for i in range(21):
            t = i / 20
            x = 16 + t * 168
            y = 54 - 24 * math.sin(math.pi * t)
            top.append((x, y))
            bot.append((x, y + 9))
        p.poly(WOOD, top + bot[::-1])
        p.lines(WOOD_D, top, 2.4)
        rail = [(x, y - 24) for x, y in top]
        p.lines(WOOD_D, rail, 3)
        for i in range(0, 21, 4):
            p.line(WOOD_D, rail[i], top[i], 3)
        sag = [(rail[i][0], rail[i][1] + 5 + 3 * math.sin(math.pi * (i % 4) / 4)) for i in range(21)]
        p.lines((46, 130, 90), sag, 2.6)
        for i in range(1, 20, 3):
            p.circle((226, 56, 62) if i % 2 else (255, 204, 74), (sag[i][0], sag[i][1] + 3), 2.6)
        p.ellipse(SNOW, (10, 52, 34, 12))
        p.ellipse(SNOW, (156, 52, 34, 12))

    return sprite(w, h, fn, k=3, halo=WOOD)


def fence():
    def fn(p):
        for i in range(4):
            x = 6 + i * 38
            p.rect(WOOD, (x, 10, 9, 34), radius=2)
            p.ellipse(SNOW, (x - 2, 5, 13, 9))
        p.rect(WOOD_D, (0, 18, 150, 5), radius=2)
        p.rect(WOOD_D, (0, 32, 150, 5), radius=2)

    return sprite(150, 48, fn, k=3, halo=WOOD)


def gifts_group(seed):
    rnd = random.Random(seed)
    cols = [(212, 44, 56), (40, 150, 96), (60, 120, 210), (240, 170, 50)]

    def fn(p):
        box(p, 4, 14, 28, 28, rnd.choice(cols), (255, 214, 90))
        box(p, 32, 20, 24, 22, rnd.choice(cols), (255, 255, 255))
        box(p, 56, 12, 30, 30, rnd.choice(cols), (255, 214, 90))

    return sprite(92, 46, fn, k=3, halo=(212, 44, 56))


def bush():
    def fn(p):
        for x, y, w, h in ((4, 14, 34, 24), (26, 6, 40, 32), (50, 16, 30, 22)):
            p.ellipse((52, 128, 108), (x, y, w, h))
        for x, y, w in ((14, 12, 20), (34, 4, 24), (56, 14, 18)):
            p.ellipse(SNOW, (x, y, w, 9))

    return sprite(84, 40, fn, k=3, halo=(52, 128, 108))


@baked
def props_tile():
    """A wide strip of cottage-village scenery that scrolls and repeats."""
    PW, PH = 1800, 300
    base = 294
    items = [
        (deco_tree(120, 196, 1), 70), (deco_tree(86, 138, 2), 168), (sign(), 262),
        (deco_tree(124, 206, 3, star=True), 366), (cabin(), 540), (deco_tree(84, 128, 4), 708),
        (gifts_group(1), 786), (deco_tree(120, 190, 5), 890), (lamp(), 992), (bridge(), 1090),
        (lamp(), 1192), (deco_tree(124, 204, 6), 1280), (fence(), 1388), (bush(), 1478),
        (deco_tree(112, 176, 7), 1560), (gifts_group(2), 1664), (deco_tree(84, 134, 8), 1752),
    ]
    surf = pygame.Surface((PW, PH), pygame.SRCALPHA)
    for spr, cx in items:
        surf.blit(spr, (cx - spr.get_width() / 2, base - spr.get_height()))
    return surf


@baked
def ground_tile():
    k = 3

    def fn(p):
        top = []
        for x in range(0, W + 1, 5):
            top.append((x, 2.5 * math.sin(2 * math.pi * 3 * x / W)))
        p.poly((250, 252, 255), top + [(W, 44), (0, 44)])
        p.rect((196, 220, 242), (0, 40, W, 6))  # blue shaded lip under the snow
        p.rect((88, 54, 42), (0, 46, W, GROUND_H - 46))
        p.rect((106, 66, 50), (0, 46, W, 5))
        rnd = random.Random(9)
        for _ in range(26):
            x, y = rnd.uniform(0, W), rnd.uniform(54, 66)
            p.ellipse((70, 42, 34), (x, y, rnd.uniform(8, 16), rnd.uniform(5, 8)))
        for i in range(14):  # footprints
            x = 30 + i * 64
            p.ellipse((214, 230, 246), (x, 20 + (i % 2) * 6, 11, 5))

    return sprite(W, GROUND_H, fn, k=2, halo=(250, 252, 255))


# ---------------------------------------------------------- gameplay sprites
@baked
def cane_body():
    h = GROUND_Y

    def fn(p):
        p.rect((253, 251, 250), (0, 0, PIPE_W, h))
        step, slant = 40, h * 0.33
        for kx in range(-2, int((PIPE_W + slant) / step) + 3):
            x0 = kx * step
            p.poly(RED, [(x0, 0), (x0 + step * 0.5, 0), (x0 + step * 0.5 - slant, h), (x0 - slant, h)])

        def shade(q):
            q.rect((255, 255, 255, 90), (9, 0, 7, h))
            q.rect((0, 0, 40, 46), (PIPE_W - 18, 0, 18, h))

        p.overlay(shade)
        p.rect(DARK_RED, (0, 0, PIPE_W, h), 2.4)

    return sprite(PIPE_W, h, fn, k=3, halo=(226, 120, 126))


@baked
def cane_cap():
    w, h = PIPE_W + 10, 28

    def fn(p):
        p.rect(darker(GREEN, 0.7), (0, 0, w, h), radius=9)
        p.rect(GREEN, (2, 2, w - 4, h - 7), radius=8)
        p.rect((72, 170, 118), (6, 4, w - 12, 5), radius=2.5)
        p.rect(GOLD, (3, h / 2 - 2, w - 6, 4))
        for x in (14, w / 2, w - 14):
            p.circle((226, 56, 62), (x, h / 2), 3)

    return sprite(w, h, fn, k=4, halo=darker(GREEN, 0.7))


@baked
def gift_sprite(color, ribbon=GOLD):
    def fn(p):
        box(p, 3, 8, 24, 22, color, ribbon)

    return sprite(30, 34, fn, k=4, halo=color)


@baked
def tc_gift():
    """The special present: a red box with a TeamCity label."""

    def fn(p):
        p.rect((214, 44, 56), (2, 10, 42, 38), radius=4)
        p.rect(darker((214, 44, 56), 0.82), (23, 10, 21, 38), radius=4)
        p.rect((214, 44, 56), (2, 10, 22, 38), radius=4)
        p.rect(GOLD, (19, 10, 8, 38))
        p.rect(GOLD, (2, 23, 42, 7))
        p.ellipse(GOLD, (8, 0, 17, 14))
        p.ellipse(GOLD, (21, 0, 17, 14))
        p.circle((226, 168, 40), (23, 11), 3.5)
        if LOGO is not None:
            p.rect((255, 255, 255), (11, 29, 24, 17), radius=3)
            p.image(LOGO, (23, 37.5), (16, 16))

    return sprite(46, 50, fn, k=4, halo=(214, 44, 56))


@baked
def sleigh():
    """Santa's sleigh with the TeamCity logo on its side, pulled by Rudolph."""
    w, h = 118, 70

    def fn(p):
        p.line((120, 80, 40), (66, 44), (82, 44), 2)
        fur, dark = (162, 106, 64), (118, 76, 46)
        p.line(dark, (84, 50), (82, 64), 4.4)
        p.line(dark, (100, 50), (102, 64), 4.4)
        p.ellipse(fur, (80, 38, 28, 17))
        p.line(fur, (102, 42), (109, 31), 7.5)
        p.circle(fur, (112, 30), 7.5)
        p.ellipse(dark, (104, 21, 6, 8))
        for a, b in (((110, 24), (107, 12)), ((107, 12), (102, 9)), ((108, 17), (113, 12))):
            p.line((238, 218, 178), a, b, 2.6)
        p.circle((255, 80, 80, 70), (119, 33), 8.5)
        p.circle((255, 58, 58), (119, 33), 4.8)
        p.circle(INK, (114, 28), 1.5)
        # sack, Santa
        p.circle((214, 170, 110), (22, 30), 12)
        p.ellipse((190, 146, 90), (16, 30, 16, 10))
        p.rect((60, 130, 220), (30, 20, 11, 11), radius=1.5)
        p.rect(GOLD, (34, 20, 3, 11))
        p.circle((222, 40, 52), (47, 32), 11)
        p.circle((255, 218, 186), (48, 19), 7)
        p.circle(WHITE, (49, 25), 5.2)
        p.circle(INK, (50, 18), 1.1)
        p.poly((222, 40, 52), [(41, 16), (56, 16), (62, 5)])
        p.rect(WHITE, (40, 14, 17, 5.5), radius=2.7)
        p.circle(WHITE, (62, 5), 3.8)
        # sleigh body
        p.poly((206, 34, 50), [(8, 36), (70, 36), (65, 58), (14, 58)])
        p.poly((160, 22, 40), [(14, 58), (65, 58), (66, 54), (12, 54)])
        p.lines(GOLD, [(8, 36), (70, 36), (77, 28)], 4.2)
        p.lines(GOLD, [(4, 66), (70, 66), (77, 58), (79, 50)], 3.6)
        p.line(GOLD, (4, 66), (2, 57), 3.6)
        p.line(GOLD, (20, 58), (20, 66), 2.4)
        p.line(GOLD, (56, 58), (56, 66), 2.4)
        if LOGO is not None:
            p.image(LOGO, (39, 47), (26, 26))
        else:
            p.rect((26, 26, 30), (27, 35, 24, 24), radius=3)

    return sprite(w, h, fn, k=4, halo=(150, 40, 50), scale=0.8)


# ---------------------------------------------------------------- customers
COATS = [(88, 128, 200), (232, 122, 62), (62, 164, 124), (152, 102, 204), (206, 72, 112)]


@baked
def customer(i, name, happy):
    w, h = 150, 204
    coat = COATS[i % len(COATS)]
    skin = (255, 218, 186)

    def fn(p):
        cx = 75
        p.ellipse((10, 20, 40, 60), (34, 168, 82, 12))
        # legs and boots
        p.rect((52, 62, 96), (60, 136, 12, 34), radius=4)
        p.rect((52, 62, 96), (78, 136, 12, 34), radius=4)
        p.ellipse((44, 40, 60), (55, 164, 20, 10))
        p.ellipse((44, 40, 60), (75, 164, 20, 10))
        # arms (up when happy)
        if happy:
            p.line(coat, (52, 100), (36, 70), 10)
            p.line(coat, (98, 100), (114, 70), 10)
            p.circle(skin, (35, 66), 6)
            p.circle(skin, (115, 66), 6)
        else:
            p.line(coat, (52, 100), (44, 140), 10)
            p.line(coat, (98, 100), (106, 140), 10)
            p.circle(skin, (43, 144), 6)
            p.circle(skin, (107, 144), 6)
        # coat and scarf
        p.rect(coat, (47, 90, 56, 54), radius=14)
        p.rect(darker(coat, 0.84), (cx, 90, 28, 54), radius=14)
        p.rect(coat, (47, 90, 30, 54), radius=14)
        p.line(darker(coat, 0.7), (cx, 100), (cx, 144), 2)
        p.rect((236, 64, 72), (50, 86, 50, 11), radius=5)
        p.rect((236, 64, 72), (84, 90, 10, 24), radius=4)
        # head
        p.circle(skin, (cx, 66), 23)
        if happy:  # rosy cheeks
            p.ellipse((244, 160, 150), (cx - 21, 70, 9, 6))
            p.ellipse((244, 160, 150), (cx + 12, 70, 9, 6))
        p.circle(INK, (cx - 8, 66), 2.6)
        p.circle(INK, (cx + 8, 66), 2.6)
        if happy:
            p.line(INK, (cx - 12, 58), (cx - 5, 56), 2)
            p.line(INK, (cx + 12, 58), (cx + 5, 56), 2)
            p.lines(INK, [(cx - 9, 76), (cx - 4, 82), (cx + 4, 82), (cx + 9, 76)], 2.4)
        else:
            p.line(INK, (cx - 13, 56), (cx - 4, 60), 2)
            p.line(INK, (cx + 13, 56), (cx + 4, 60), 2)
            p.lines(INK, [(cx - 8, 82), (cx, 77), (cx + 8, 82)], 2.4)
            p.ellipse((110, 180, 250), (cx - 14, 70, 5, 9))
        # beanie
        p.ellipse(coat, (cx - 23, 36, 46, 34))
        p.rect(darker(coat, 0.8), (cx - 24, 52, 48, 10), radius=4)
        p.circle(WHITE, (cx, 36), 6)
        # mood decoration
        if happy:
            for hx, hy, r in ((22, 36, 8), (128, 30, 7), (130, 92, 5)):
                p.poly(GOLD, [(hx + math.cos(-math.pi / 2 + j * math.pi / 5) * (r if j % 2 == 0 else r * 0.45),
                               hy + math.sin(-math.pi / 2 + j * math.pi / 5) * (r if j % 2 == 0 else r * 0.45))
                              for j in range(10)])
        else:
            for ex, ey, ew, eh in ((46, 6, 38, 20), (64, 0, 34, 22), (80, 8, 38, 18)):
                p.ellipse((132, 142, 166), (ex, ey, ew, eh))
            for rx in (56, 76, 96):
                p.line((110, 180, 250), (rx, 30), (rx - 3, 38), 2)
        # monitor with the build status
        p.rect((60, 66, 100), (112, 150, 26, 4))
        p.rect((60, 66, 100), (121, 140, 8, 12))
        p.rect((40, 48, 72), (104, 114, 44, 30), radius=4)
        p.rect((46, 170, 100) if happy else (200, 56, 66), (108, 118, 36, 22), radius=2)
        if happy:
            p.lines(WHITE, [(116, 129), (123, 135), (136, 122)], 3.2)
        else:
            p.line(WHITE, (118, 122), (134, 136), 3.2)
            p.line(WHITE, (134, 122), (118, 136), 3.2)
        # name tag
        tw = max(70, len(name) * 7.6 + 22)
        p.rect((24, 40, 76), (cx - tw / 2, 182, tw, 20), radius=10)
        p.text(name, 12.5, WHITE, (cx, 192.5))

    return sprite(w, h, fn, k=3, halo=coat)


@baked
def bubble(text, border, max_w=168):
    f = font(15, True)
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if f.size(trial)[0] <= max_w - 22 or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    tw = max(f.size(s)[0] for s in lines)
    w, h = tw + 24, 18 + 19 * len(lines) + 12

    def fn(p):
        p.poly((255, 255, 255), [(w / 2 - 8, h - 14), (w / 2 + 8, h - 14), (w / 2, h - 2)])
        p.rect((255, 255, 255), (1, 1, w - 2, h - 14), radius=12)
        p.rect(border, (1, 1, w - 2, h - 14), 2.6, radius=12)
        p.poly((255, 255, 255), [(w / 2 - 6, h - 15.5), (w / 2 + 6, h - 15.5), (w / 2, h - 5)])
        p.lines(border, [(w / 2 - 8, h - 14), (w / 2, h - 2), (w / 2 + 8, h - 14)], 2.6)
        for j, s in enumerate(lines):
            p.text(s, 15, INK, (w / 2, 18 + 19 * j - 1))

    return sprite(w, h, fn, k=3, halo=border)


# ------------------------------------------------------------- UI elements
def rounded(w, h, fill, border=None, bw=0, radius=16):
    def fn(p):
        p.rect(fill, (0, 0, w, h), radius=radius)
        if border:
            p.rect(border, (0, 0, w, h), bw, radius=radius)

    return sprite(w, h, fn, k=3, halo=tuple(fill[:3]))


def heart(size, color):
    s = size

    def fn(p):
        r = s * 0.27
        c = s / 2
        p.circle(color, (c - r, s * 0.34), r)
        p.circle(color, (c + r, s * 0.34), r)
        p.poly(color, [(c - r * 2 + 0.5, s * 0.4), (c + r * 2 - 0.5, s * 0.4), (c, s * 0.94)])
        p.circle((255, 255, 255, 90), (c - r * 1.25, s * 0.27), r * 0.28)

    return sprite(size, size, fn, k=4, halo=color)


def star(size, color, outline=False):
    s = size

    def fn(p):
        c = s / 2 + 1
        pts = [(c + math.cos(-math.pi / 2 + i * math.pi / 5) * (s / 2 if i % 2 == 0 else s * 0.22),
                c + 1 + math.sin(-math.pi / 2 + i * math.pi / 5) * (s / 2 if i % 2 == 0 else s * 0.22))
               for i in range(10)]
        p.poly(color, pts, 3 if outline else 0)

    return sprite(s + 2, s + 4, fn, k=4, halo=color)


def icon(kind, size, color, width=3.2):
    def fn(p):
        c = size / 2
        r = size * 0.32
        if kind == "check":
            p.lines(color, [(c - r, c), (c - r * 0.25, c + r * 0.75), (c + r, c - r * 0.7)], width)
        else:
            p.line(color, (c - r, c - r), (c + r, c + r), width)
            p.line(color, (c - r, c + r), (c + r, c - r), width)

    return sprite(size, size, fn, k=4, halo=color)


def dot(color, r):
    def fn(p):
        p.circle(color, (r + 1, r + 1), r)

    return sprite(int(2 * r + 2), int(2 * r + 2), fn, k=4, halo=color)
