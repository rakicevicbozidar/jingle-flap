"""A minimal stand-in for the parts of pygame that jingle_flap.py uses, built on Pillow.

It exists only so the UI code can be smoke-tested and screenshotted on a machine
without pygame. Real play uses real pygame (see requirements.txt).
"""
import math
import types

from PIL import Image, ImageChops, ImageDraw, ImageFont

SRCALPHA, SCALED, RESIZABLE = 0x10000, 0x200, 0x10
BLEND_RGBA_MULT = 8
QUIT, KEYDOWN, MOUSEMOTION, MOUSEBUTTONDOWN, WINDOWFOCUSLOST = 0x100, 0x300, 0x400, 0x401, 0x207
K_SPACE, K_UP, K_w, K_RETURN, K_KP_ENTER = 32, 1073741906, 119, 13, 1073741912
K_p, K_ESCAPE, K_m, K_q = 112, 27, 109, 113
K_1, K_2, K_3, K_KP1, K_KP2, K_KP3 = 49, 50, 51, 1073741913, 1073741914, 1073741915
K_a, K_b, K_c = 97, 98, 99


class error(Exception):
    pass


def _col(c):
    c = tuple(int(round(v)) for v in c)
    return c + (255,) if len(c) == 3 else c


class Surface:
    def __init__(self, size, flags=0):
        size = (int(size[0]), int(size[1]))
        self.img = Image.new("RGBA", size, (0, 0, 0, 0) if flags & SRCALPHA else (0, 0, 0, 255))
        self.alpha, self.clip = 255, None

    def get_size(self):
        return self.img.size

    def get_width(self):
        return self.img.size[0]

    def get_height(self):
        return self.img.size[1]

    def fill(self, color, rect=None, special_flags=0):
        if special_flags == BLEND_RGBA_MULT:
            c = _col(color)
            solid = Image.new("RGBA", self.img.size, c)
            self.img = ImageChops.multiply(self.img, solid)
        else:
            self.img.paste(_col(color), (0, 0) + self.img.size)

    def copy(self):
        s = Surface((1, 1), SRCALPHA)
        s.img, s.alpha, s.clip = self.img.copy(), self.alpha, self.clip
        return s

    def convert_alpha(self):
        return self

    def convert(self):
        return self

    def get_flags(self):
        return SRCALPHA if self.img.getchannel('A').getextrema()[0] < 255 else 0

    def set_alpha(self, a):
        self.alpha = 255 if a is None else int(a)

    def set_clip(self, rect):
        self.clip = None if rect is None else tuple(int(v) for v in rect)

    def _mask(self):
        x, y, w, h = self.clip
        m = Image.new("L", self.img.size, 0)
        m.paste(255, (x, y, x + w, y + h))
        return m

    def _composite(self, layer, x=0, y=0):
        iw, ih = layer.size
        if x + iw <= 0 or y + ih <= 0 or x >= self.img.size[0] or y >= self.img.size[1]:
            return
        # crop the sprite to the part that lands inside this surface
        left, top = max(0, -x), max(0, -y)
        right = min(iw, self.img.size[0] - x)
        bottom = min(ih, self.img.size[1] - y)
        layer = layer.crop((left, top, right, bottom))
        x, y = x + left, y + top
        if self.clip is None:
            self.img.alpha_composite(layer, dest=(x, y))
            return
        full = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        full.paste(layer, (x, y))
        full.putalpha(ImageChops.multiply(full.getchannel("A"), self._mask()))
        self.img.alpha_composite(full)

    def blit(self, src, pos, area=None):
        im = src.img
        if area is not None:
            ax, ay, aw, ah = (int(v) for v in area)
            im = im.crop((ax, ay, ax + aw, ay + ah))
        if src.alpha < 255:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda v, k=src.alpha: v * k // 255))
        self._composite(im, int(pos[0]), int(pos[1]))

    def draw_on(self, fn):
        if self.clip is None:
            fn(ImageDraw.Draw(self.img))
        else:
            layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
            fn(ImageDraw.Draw(layer))
            layer.putalpha(ImageChops.multiply(layer.getchannel("A"), self._mask()))
            self.img.alpha_composite(layer)


class _Draw:
    @staticmethod
    def rect(s, color, rect, width=0, border_radius=0):
        x, y, w, h = rect
        box = [x, y, x + w - 1, y + h - 1]
        kw = dict(fill=_col(color)) if width == 0 else dict(outline=_col(color), width=width)

        def f(d):
            if border_radius:
                d.rounded_rectangle(box, radius=border_radius, **kw)
            else:
                d.rectangle(box, **kw)
        s.draw_on(f)

    @staticmethod
    def circle(s, color, center, r, width=0):
        cx, cy = center
        kw = dict(fill=_col(color)) if width == 0 else dict(outline=_col(color), width=width)
        s.draw_on(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r], **kw))

    @staticmethod
    def ellipse(s, color, rect, width=0):
        x, y, w, h = rect
        kw = dict(fill=_col(color)) if width == 0 else dict(outline=_col(color), width=width)
        s.draw_on(lambda d: d.ellipse([x, y, x + w, y + h], **kw))

    @staticmethod
    def polygon(s, color, pts, width=0):
        kw = dict(fill=_col(color)) if width == 0 else dict(outline=_col(color), width=width)
        s.draw_on(lambda d: d.polygon([tuple(p) for p in pts], **kw))

    @staticmethod
    def line(s, color, a, b, width=1):
        s.draw_on(lambda d: d.line([tuple(a), tuple(b)], fill=_col(color), width=width))

    @staticmethod
    def lines(s, color, closed, pts, width=1):
        pts = [tuple(p) for p in pts] + ([tuple(pts[0])] if closed else [])
        s.draw_on(lambda d: d.line(pts, fill=_col(color), width=width, joint="curve"))


class _Font:
    def __init__(self, path, size):
        self.f = ImageFont.truetype(path, int(size))

    def size(self, text):
        a, d = self.f.getmetrics()
        return (int(math.ceil(self.f.getlength(text))), a + d)

    def render(self, text, aa, color):
        w, h = self.size(text)
        s = Surface((max(1, w), h), SRCALPHA)
        ImageDraw.Draw(s.img).text((0, 0), text, font=self.f, fill=_col(color))
        return s


class _SoundObj:
    def __init__(self, buffer=None):
        self.buffer, self.plays = buffer, 0

    def play(self):
        self.plays += 1


_mixer_state = {"init": None}
mixer = types.SimpleNamespace(
    init=lambda f=44100, s=-16, c=1, b=512: _mixer_state.update(init=(f, s, c)),
    get_init=lambda: _mixer_state["init"],
    Sound=_SoundObj,
)

draw = _Draw
font = types.SimpleNamespace(Font=lambda path, size: _Font(path, size))
transform = types.SimpleNamespace(
    rotate=lambda s, a: _wrap(s.img.rotate(a, expand=True, resample=Image.BICUBIC)),
    rotozoom=lambda s, a, z: _wrap(s.img.rotate(a, expand=True, resample=Image.BICUBIC)),
    smoothscale=lambda s, size: _wrap(s.img.resize(tuple(int(v) for v in size), Image.LANCZOS)),
)
image = types.SimpleNamespace(load=lambda path: _wrap(Image.open(path).convert("RGBA")),
                              save=lambda surf, path: surf.img.save(path))
event = types.SimpleNamespace(Event=lambda t, **kw: types.SimpleNamespace(type=t, **kw), get=lambda: [])
display = types.SimpleNamespace(set_mode=lambda size, flags=0: Surface(size), set_caption=lambda c: None,
                                flip=lambda: None)
time = types.SimpleNamespace(Clock=lambda: types.SimpleNamespace(tick=lambda fps=0: 16))


def _wrap(img):
    s = Surface((1, 1), SRCALPHA)
    s.img = img
    return s


def init():
    pass


def quit():
    pass
