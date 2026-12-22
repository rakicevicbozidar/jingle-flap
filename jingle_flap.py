"""Jingle Flap - Santa delivers TeamCity to unhappy CI users.

A Christmas flying game in Python (pygame-ce). Fly the sleigh through candy-cane gates,
answer Christmas + TeamCity questions after every level, and deliver the best present
(TeamCity CI/CD) to five customers stuck with builds that are always red.

Run on desktop:  python main.py        Build for the web:  pygbag --build .
"""
from __future__ import annotations

import array
import asyncio
import sys
import json
import math
import os
import random

import pygame

import art
import game_logic as gl
from game_logic import GROUND_Y, HEIGHT, PIPE_W, PLAYER_X, WIDTH

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
REDUCE_MOTION = bool(os.environ.get("JINGLE_REDUCE_MOTION"))  # no shake / flashes
DEBUG_HITBOX = bool(os.environ.get("JINGLE_DEBUG"))
SAVE_PATH = os.path.join(os.path.expanduser("~"), ".jingle_flap.json")

WHITE = (255, 255, 255)
CREAM = (250, 244, 230)
INK = (22, 28, 40)
GOLD = (255, 204, 74)
DEEP_GREEN = (14, 54, 42)
OK_GREEN = (36, 150, 84)
BAD_RED = (196, 48, 60)
NAVY = (10, 22, 52)


def lerp(a, b, t):
    return a + (b - a) * t


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def inside(pos, rect):
    x, y, w, h = rect
    return x <= pos[0] <= x + w and y <= pos[1] <= y + h


def wrap_text(font, text, max_w):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if font.size(trial)[0] <= max_w or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


# --------------------------------------------------------------- sound
class Sound:
    """Tiny synthesized sound effects (standard library only, no audio files)."""

    SPECS = {
        "flap": ([(420, 720, 0.09)], 0.22),
        "gift": ([(988, 988, 0.08), (1319, 1319, 0.14)], 0.25),
        "crash": ([(240, 60, 0.4)], 0.4),
        "correct": ([(523, 523, 0.09), (659, 659, 0.09), (784, 784, 0.16)], 0.3),
        "wrong": ([(220, 150, 0.32)], 0.3),
        "level": ([(784, 784, 0.1), (988, 988, 0.1), (1175, 1175, 0.18)], 0.28),
        "win": ([(523, 523, 0.12), (659, 659, 0.12), (784, 784, 0.12), (1047, 1047, 0.12), (784, 784, 0.1),
                 (1047, 1047, 0.3)], 0.3),
    }

    def __init__(self):
        self.enabled = False
        self.muted = False
        self.cache = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(44100, -16, 1, 512)
            init = pygame.mixer.get_init()
            if init and init[1] == -16:
                self.rate, self.channels = init[0], init[2]
                self.enabled = True
        except Exception:
            self.enabled = False

    def _tone(self, notes, vol):
        data = array.array("h")
        for f0, f1, dur in notes:
            n = int(self.rate * dur)
            phase = 0.0
            for i in range(n):
                t = i / n
                phase += 2 * math.pi * lerp(f0, f1, t) / self.rate
                env = min(1.0, i / 120) * (1 - t) ** 1.6
                v = int(32767 * vol * env * (math.sin(phase) + 0.25 * math.sin(2 * phase)) / 1.25)
                data.extend([v] * self.channels)
        return pygame.mixer.Sound(buffer=data.tobytes())

    def get(self, name):
        if name not in self.cache:
            notes, vol = self.SPECS[name]
            self.cache[name] = self._tone(notes, vol)
        return self.cache[name]

    def warm_one(self):
        """Build one missing sound (called a little each frame so there is no startup hitch)."""
        if self.enabled:
            for name in self.SPECS:
                if name not in self.cache:
                    try:
                        self.get(name)
                    except Exception:
                        self.enabled = False
                    return True
        return False

    def play(self, name):
        if self.enabled and not self.muted:
            try:
                self.get(name).play()
            except Exception:
                self.enabled = False


# ------------------------------------------------------------------ the app
class App:
    OPTION_KEYS = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_KP1: 0, pygame.K_KP2: 1,
                   pygame.K_KP3: 2, pygame.K_a: 0, pygame.K_b: 1, pygame.K_c: 2}

    def __init__(self, save_path=SAVE_PATH, rng=None, sound=True):
        self.save_path = save_path
        self.g = gl.Game(rng or random.Random(), best=self.load_best())
        self.running = True
        self.paused = False
        self.mouse = (-1, -1)
        self.snd = Sound() if sound else None
        self.fx_rng = random.Random(7)
        self.particles, self.floats = [], []
        self.shake = self.flash = self.trail_t = 0.0
        self.prev_state, self.state_time = self.g.state, 0.0
        self._tcache, self._cache = {}, {}
        if art.BAKE_DIR is None:
            art.BAKE_DIR = os.path.join(ASSETS, "baked")
        art.FONT_PATHS["regular"] = os.path.join(ASSETS, "LiberationSans-Regular.ttf")
        art.FONT_PATHS["bold"] = os.path.join(ASSETS, "LiberationSans-Bold.ttf")
        art.LOGO = pygame.image.load(os.path.join(ASSETS, "teamcity.png")).convert_alpha()
        self.f = dict(title=art.font(84, True), h1=art.font(46, True), h2=art.font(32, True),
                      body=art.font(26), bodyb=art.font(26, True), small=art.font(21), smallb=art.font(21, True),
                      tiny=art.font(16, True), xs=art.font(14, True))
        self._build_art()
        r = self.fx_rng
        self.snow = [[r.uniform(0, WIDTH), r.uniform(0, HEIGHT), r.uniform(0, 6.28), r.choice((1.5, 2, 2, 3))]
                     for _ in range(70)]
        self.warm = list(art.THEMES)

    # ------------------------------------------------------------- setup
    def _build_art(self):
        S = pygame.SRCALPHA
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.layer = pygame.Surface((WIDTH, HEIGHT), S)
        self.dim = pygame.Surface((WIDTH, HEIGHT), S)
        self.dim.fill((8, 14, 32, 175))
        self.dim_light = pygame.Surface((WIDTH, HEIGHT), S)
        self.dim_light.fill((8, 14, 32, 110))
        self.flash_surf = pygame.Surface((WIDTH, HEIGHT), S)
        self.flash_surf.fill((255, 40, 40, 255))
        self.hud_bg = pygame.Surface((WIDTH, 92), S)
        for y in range(92):
            pygame.draw.line(self.hud_bg, (6, 12, 30, int(150 * (1 - y / 92) ** 1.3)), (0, y), (WIDTH, y))
        self.assets = {}
        self.props_raw = art.props_tile()
        self.ground = art.ground_tile()
        self.cane, self.cap = art.cane_body(), art.cane_cap()
        self.sleigh_img = art.sleigh()
        self.tc_gift = art.tc_gift()
        self.gift_imgs = [art.gift_sprite(c) for c in ((214, 48, 60), (40, 150, 96), (60, 120, 210), (240, 170, 50))]
        self.moon = art.moon()
        self.sparkles = {r: art.sparkle(r) for r in (4, 7, 11)}
        self.aurora = art.aurora_band()
        self.cust = [(art.customer(i, n, False), art.customer(i, n, True)) for i, n in enumerate(gl.CUSTOMERS)]
        self.cust_small = [pygame.transform.smoothscale(c[0], (82, 112)) for c in self.cust]
        self.logo_s = {s: pygame.transform.smoothscale(art.LOGO, (s, s)) for s in (22, 64, 96)}
        r = random.Random(3)
        self.stars = [(r.uniform(20, WIDTH - 20), r.uniform(18, GROUND_Y * 0.5), r.choice((4, 4, 7, 11)),
                       r.uniform(0, 6.28)) for _ in range(24)]
        self.theme_assets("day")

    def theme_assets(self, key):
        a = self.assets.get(key)
        if a is None:
            th = art.THEMES[key]
            props = self.props_raw.copy()
            if tuple(th["tint"]) != (255, 255, 255):
                props.fill(tuple(th["tint"]) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
            a = self.assets[key] = dict(sky=art.sky(key), mount=art.mountains(key), pines=art.far_pines(key),
                                        props=props)
        return a

    def cached(self, key, build):
        v = self._cache.get(key)
        if v is None:
            v = self._cache[key] = build()
        return v

    def rr(self, w, h, fill, border=None, bw=0, radius=16):
        return self.cached(("rr", w, h, fill, border, bw, radius), lambda: art.rounded(w, h, fill, border, bw, radius))

    def heart(self, size, color):
        return self.cached(("heart", size, color), lambda: art.heart(size, color))

    def star(self, size, color, outline=False):
        return self.cached(("star", size, color, outline), lambda: art.star(size, color, outline))

    def icon(self, kind, size, color, width=3.2):
        return self.cached(("icon", kind, size, color, width), lambda: art.icon(kind, size, color, width))

    def dot(self, color, r):
        return self.cached(("dot", color, r), lambda: art.dot(color, r))

    def bubble(self, text, border):
        return self.cached(("bubble", text, border), lambda: art.bubble(text, border, 140))

    # ------------------------------------------------------- persistence
    def load_best(self):
        try:
            with open(self.save_path, encoding="utf-8") as f:
                return int(json.load(f).get("best", 0))
        except Exception:
            return 0

    def save(self):
        try:
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump({"best": self.g.best}, f)
        except Exception:
            pass

    # ------------------------------------------------------------- input
    def handle(self, e):
        t = e.type
        if t == pygame.QUIT:
            self.running = False
        elif t == pygame.KEYDOWN:
            self.on_key(e.key)
        elif t == pygame.MOUSEMOTION:
            self.mouse = e.pos
        elif t == pygame.MOUSEBUTTONDOWN and getattr(e, "button", 1) == 1:
            self.mouse = e.pos
            self.on_click(e.pos)
        elif t == getattr(pygame, "WINDOWFOCUSLOST", -1) and self.g.state in ("playing", "ready"):
            self.paused = True

    def on_key(self, key):
        g = self.g
        if key == pygame.K_m and self.snd:
            self.snd.muted = not self.snd.muted
            return
        if self.paused:
            if key in (pygame.K_p, pygame.K_ESCAPE):
                self.paused = False
            elif key == pygame.K_q:
                self.paused = False
                g.to_menu()
            return
        if key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w, pygame.K_RETURN, pygame.K_KP_ENTER):
            g.action()
        elif g.state == "quiz" and key in self.OPTION_KEYS:
            g.answer(self.OPTION_KEYS[key])
        elif key == pygame.K_p and g.state in ("playing", "ready"):
            self.paused = True
        elif key == pygame.K_ESCAPE:
            if g.state == "menu":
                self.running = False
            elif g.state in ("playing", "ready"):
                self.paused = True
            elif g.state in ("over", "win", "story"):
                g.to_menu()

    def on_click(self, pos):
        g = self.g
        if self.paused:
            self.paused = False
        elif g.state == "quiz" and not g.quiz.answered:
            for i, r in enumerate(self.option_rects()):
                if inside(pos, r):
                    g.answer(i)
        else:
            g.action()

    @staticmethod
    def option_rects():
        return [(130, 262 + i * 70, 640, 58) for i in range(3)]

    # ------------------------------------------------------------ update
    def update(self, dt):
        dt = min(dt, 1 / 20)
        g = self.g
        if not self.paused:
            g.update(dt)
        if g.state != self.prev_state:
            self.prev_state, self.state_time = g.state, 0.0
        self.state_time += dt
        if g.state in ("menu", "story", "intro", "ready") and not self.paused:  # spread start-up work over frames
            if self.warm:
                self.theme_assets(self.warm.pop(0))
            elif self.snd:
                self.snd.warm_one()
        self._handle_events()
        self._update_fx(dt)

    def _burst(self, x, y, n, colors, speed=220, life=0.7, gravity=500, size=3):
        r = self.fx_rng
        for _ in range(n):
            a, v = r.uniform(0, 6.28), r.uniform(0.3, 1) * speed
            self.particles.append(dict(x=x, y=y, vx=math.cos(a) * v, vy=math.sin(a) * v, g=gravity,
                                       life=life * r.uniform(0.6, 1), max=life, c=r.choice(colors), s=size))

    def _confetti(self, n, y=-10):
        r = self.fx_rng
        cols = [(255, 90, 90), (255, 214, 80), (90, 220, 140), (110, 170, 255), (255, 255, 255)]
        for _ in range(n):
            self.particles.append(dict(x=r.uniform(0, WIDTH), y=y, vx=r.uniform(-50, 50), vy=r.uniform(60, 200),
                                       g=60, life=r.uniform(2.5, 4), max=4, c=r.choice(cols), s=5, conf=True))

    def _float(self, text, x, y, color=WHITE, font="bodyb"):
        self.floats.append(dict(t=text, x=x, y=y, life=1.0, c=color, f=font))

    def _handle_events(self):
        g, snd = self.g, self.snd
        for ev in g.events:
            k = ev[0]
            if k == "flap":
                snd and snd.play("flap")
                self._burst(PLAYER_X - 30, g.y + 10, 4, [GOLD, WHITE], speed=90, life=0.4, gravity=100)
            elif k == "pass":
                self._float("+%d" % gl.PTS_GATE, PLAYER_X + 40, g.y - 40)
            elif k == "gift":
                snd and snd.play("gift")
                self._burst(ev[1], ev[2], 16, [GOLD, WHITE, (255, 120, 120), (120, 230, 160)])
                self._float("+%d" % gl.PTS_GIFT, ev[1], ev[2] - 20, GOLD)
            elif k == "crash":
                snd and snd.play("crash")
                self._burst(ev[1], ev[2], 28, [WHITE, (255, 110, 110), (238, 245, 252)], speed=300, life=0.9)
                if not REDUCE_MOTION:
                    self.shake, self.flash = 0.35, 0.25
                if g.lives > 0:
                    self._float("Ouch! %d heart%s left" % (g.lives, "" if g.lives == 1 else "s"),
                                WIDTH / 2, 150, (255, 200, 200), "h2")
            elif k == "level_complete":
                snd and snd.play("level")
                self._confetti(60, y=HEIGHT * 0.3)
            elif k == "correct":
                snd and snd.play("correct")
                self._burst(450, 330, 22, [GOLD, WHITE, (120, 230, 160)], speed=300)
            elif k == "wrong":
                snd and snd.play("wrong")
            elif k == "perfect":
                self._confetti(120)
            elif k == "deliver":
                snd and snd.play("correct")
                x = gl.FINALE_X[ev[1]]
                self._burst(x, GROUND_Y - 40, 30, [GOLD, WHITE, (120, 230, 160), (110, 170, 255)], speed=320)
                self._float("+%d" % gl.PTS_CUSTOMER, x, GROUND_Y - 190, GOLD)
            elif k == "win":
                snd and snd.play("win")
                self._confetti(150)
        g.events.clear()

    def _update_fx(self, dt):
        g = self.g
        self.shake = max(0.0, self.shake - dt)
        self.flash = max(0.0, self.flash - dt)
        if self.paused:
            return
        if g.state == "playing":
            self.trail_t -= dt
            if self.trail_t <= 0:
                self.trail_t = 0.05
                self._burst(PLAYER_X - 40, g.y + 8, 1, [GOLD, WHITE], speed=30, life=0.5, gravity=0)
        if g.state == "win" and self.fx_rng.random() < 0.3:
            self._confetti(3)
        speed = g.level.speed if g.state == "playing" else 40
        for f in self.snow:
            f[1] += (40 + f[3] * 22) * dt
            f[0] += (-speed * 0.25 + math.sin(g.t + f[2]) * 18) * dt
            if f[1] > HEIGHT:
                f[1], f[0] = -5, self.fx_rng.uniform(0, WIDTH)
            if f[0] < -5:
                f[0] = WIDTH + 5
        for p in self.particles:
            p["vy"] += p["g"] * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["life"] -= dt
        self.particles = [p for p in self.particles if p["life"] > 0 and p["y"] < HEIGHT + 20]
        for f in self.floats:
            f["life"] -= dt * 1.1
            f["y"] -= 40 * dt
        self.floats = [f for f in self.floats if f["life"] > 0]

    # -------------------------------------------------------------- text
    def text(self, surf, font, s, color, pos, anchor="topleft", shadow=True):
        font = self.f[font]
        key = (id(font), s, color)
        img = self._tcache.get(key)
        if img is None:
            if len(self._tcache) > 500:
                self._tcache.clear()
            img = self._tcache[key] = font.render(s, True, color)
        w, h = img.get_size()
        x, y = pos
        if anchor in ("midtop", "center"):
            x -= w // 2
        elif anchor in ("topright", "midright"):
            x -= w
        if anchor in ("center", "midleft", "midright"):
            y -= h // 2
        if shadow:
            skey = (id(font), s, "shadow")
            sh = self._tcache.get(skey)
            if sh is None:
                sh = self._tcache[skey] = font.render(s, True, (6, 12, 26))
            surf.blit(sh, (x + 2, y + 2))
        surf.blit(img, (x, y))
        return w, h

    def panel(self, surf, rect, fill=DEEP_GREEN, border=GOLD):
        x, y, w, h = rect
        surf.blit(self.rr(w, h, (4, 10, 22, 120), None, 0, 24), (x + 6, y + 9))
        surf.blit(self.rr(w, h, fill, border, 4, 24), (x, y))

    # -------------------------------------------------------------- draw
    def theme_key(self):
        s = self.g.state
        if s in ("finale", "win"):
            return "aurora"
        if s in ("menu", "story"):
            return "day"
        return self.g.level.theme

    def draw(self, screen):
        g = self.g
        c = self.canvas
        self.draw_scene(c)
        self.draw_fx(c)  # snow, sparkles, floating text: behind all UI so text stays readable
        s = g.state
        fade = ease_out(self.state_time / 0.25)
        if s in ("playing", "ready"):
            self.draw_hud(c)
            if s == "ready":
                self.draw_ready(c)
        elif s == "menu":
            self.draw_menu(c)
        elif s == "finale":
            self.draw_hud(c, finale=True)
        else:
            dim = self.dim_light if s == "win" else self.dim
            dim.set_alpha(int(255 * fade))
            c.blit(dim, (0, 0))
            if s == "intro":
                self.draw_hud(c)
            target = c if fade >= 1 else self.layer
            if target is self.layer:
                self.layer.fill((0, 0, 0, 0))
            {"story": self.draw_story, "intro": self.draw_intro, "quiz": self.draw_quiz, "recap": self.draw_recap,
             "over": self.draw_over, "win": self.draw_win}[s](target)
            if target is self.layer:
                self.layer.set_alpha(int(255 * fade))
                c.blit(self.layer, (0, 0))
        if self.paused:
            c.blit(self.dim, (0, 0))
            self.text(c, "title", "PAUSED", WHITE, (WIDTH // 2, 230), "midtop")
            self.text(c, "body", "P or ESC: resume     Q: quit to menu     M: sound on/off", CREAM,
                      (WIDTH // 2, 340), "midtop")
        if self.flash > 0:
            self.flash_surf.set_alpha(int(110 * self.flash / 0.25))
            c.blit(self.flash_surf, (0, 0))
        ox = oy = 0
        if self.shake > 0:
            amp = 7 * self.shake / 0.35
            ox, oy = int(self.fx_rng.uniform(-amp, amp)), int(self.fx_rng.uniform(-amp, amp))
        if ox or oy:
            screen.fill((0, 0, 0))
        screen.blit(c, (ox, oy))

    @staticmethod
    def tile_blit(surf, img, offset, y):
        w = img.get_width()
        off = int(offset) % w
        surf.blit(img, (-off, y))
        if w - off < WIDTH:
            surf.blit(img, (w - off, y))

    def draw_scene(self, surf):
        g = self.g
        key = self.theme_key()
        th = art.THEMES[key]
        a = self.theme_assets(key)
        surf.blit(a["sky"], (0, 0))
        night = th["night"]
        for x, y, sz, ph in self.stars:
            spr = self.sparkles[sz]
            spr.set_alpha(int((70 + 170 * night) * (0.65 + 0.35 * math.sin(g.t * 2 + ph))))
            surf.blit(spr, (x - sz, y - sz))
        self.moon.set_alpha(int(150 + 105 * night))
        surf.blit(self.moon, (20, 66))
        if th["aurora"]:
            self.aurora.set_alpha(int(170 + 70 * math.sin(g.t * 0.8)))
            self.tile_blit(surf, self.aurora, g.t * 8, 20)
        self.tile_blit(surf, a["mount"], g.scroll * 0.05, GROUND_Y - 330)
        self.tile_blit(surf, a["pines"], g.scroll * 0.18, GROUND_Y + 8 - 280)
        self.tile_blit(surf, a["props"], g.scroll * 0.5, GROUND_Y + 6 - 294)
        for p in g.pipes:
            x = int(p.x)
            top_h = int(p.gap_y - p.gap / 2)
            bot_y = int(p.gap_y + p.gap / 2)
            if top_h > 0:
                surf.blit(self.cane, (x, 0), (0, 0, PIPE_W, top_h))
                surf.blit(self.cap, (x - 5, top_h - 28))
            surf.blit(self.cane, (x, bot_y), (0, 0, PIPE_W, GROUND_Y - bot_y))
            surf.blit(self.cap, (x - 5, bot_y))
        for i, gift in enumerate(g.gifts):
            img = self.gift_imgs[int(gift.x // 7) % 4]
            bob = math.sin(g.t * 4 + i) * 4
            surf.blit(img, (gift.x - 15, gift.y + bob - 17))
        self.tile_blit(surf, self.ground, g.scroll, GROUND_Y)
        if g.state in ("finale", "win"):
            self.draw_customers(surf)
        self.draw_sleigh(surf)

    def draw_sleigh(self, surf):
        g = self.g
        if g.state == "menu":
            x, y, angle = WIDTH // 2, 218 + math.sin(g.t * 3.2) * 8, 0
        elif g.state == "finale":
            x, y, angle = gl.finale_sleigh_x(g.finale_t), 170 + math.sin(g.finale_t * 3) * 8, -6
        elif g.state == "win":
            return
        else:
            x, y = PLAYER_X, g.y
            angle = 0 if g.state in ("ready", "intro", "story") else max(-35, min(25, -g.vy / 14))
        if g.state == "playing" and g.invuln > 0 and int(g.invuln * 10) % 2 == 0:
            return  # blink while protected
        img = pygame.transform.rotozoom(self.sleigh_img, angle, 1.0)
        surf.blit(img, (x - img.get_width() // 2, y - img.get_height() // 2))
        if DEBUG_HITBOX:
            pygame.draw.circle(surf, (0, 255, 0), (x, y), gl.PLAYER_R, 2)

    def draw_customers(self, surf):
        g = self.g
        t = g.finale_t if g.state == "finale" else 999.0
        feet = GROUND_Y + 26
        for i, x in enumerate(gl.FINALE_X):
            happy = g.delivered[i]
            surf.blit(self.cust[i][1 if happy else 0], (x - 75, feet - 178))
            if happy:
                surf.blit(self.tc_gift, (x - 78, feet - 46))
            since = t - gl.land_time(i)
            if g.state == "finale" and (not happy or since < 2.6):
                text, border = (gl.HAPPY_LINES[i], OK_GREEN) if happy else (gl.SAD_LINES[i], BAD_RED)
                b = self.bubble(text, border)
                surf.blit(b, (x - b.get_width() // 2, feet - 150 - b.get_height()))
            if gl.drop_time(i) <= t < gl.land_time(i):  # the present is falling
                s = (t - gl.drop_time(i)) / gl.FALL_T
                gx = gl.finale_sleigh_x(gl.drop_time(i)) + gl.FINALE_SPEED * (t - gl.drop_time(i))
                y0 = 170 + 28
                gy = y0 + (feet - 80 - y0) * s * s
                img = pygame.transform.rotozoom(self.tc_gift, math.sin(s * 6) * 12, 1.0)
                surf.blit(img, (gx - img.get_width() // 2, gy - img.get_height() // 2))

    def draw_fx(self, surf):
        for p in self.particles:
            k = max(0.0, p["life"] / p["max"])
            if p.get("conf"):
                pygame.draw.rect(surf, p["c"], (p["x"], p["y"], 8, 5))
            else:
                r = max(1.5, round(p["s"] * (0.4 + 0.6 * k) * 2) / 2)
                d = self.dot(p["c"], r)
                surf.blit(d, (p["x"] - d.get_width() / 2, p["y"] - d.get_height() / 2))
        for f in self.floats:
            self.text(surf, f["f"], f["t"], f["c"], (f["x"], f["y"]), "center")
        for x, y, _, sz in self.snow:
            d = self.dot(WHITE, sz)
            surf.blit(d, (x - sz, y - sz))

    # --------------------------------------------------------------- HUD
    def draw_hud(self, surf, finale=False):
        g = self.g
        surf.blit(self.hud_bg, (0, 0))
        for i in range(gl.MAX_LIVES):
            surf.blit(self.heart(30, (240, 56, 76) if i < g.lives else (60, 78, 108)), (22 + i * 36, 16))
        if finale:
            self.text(surf, "tiny", "DELIVERING TEAMCITY", WHITE, (WIDTH // 2, 12), "midtop")
            done = sum(g.delivered)
            self.text(surf, "tiny", "%d / %d happy customers" % (done, len(gl.CUSTOMERS)), WHITE,
                      (WIDTH // 2, 36), "midtop")
        else:
            self.text(surf, "tiny", "LEVEL %d  %s" % (g.level_idx + 1, g.level.name.upper()), WHITE,
                      (WIDTH // 2, 12), "midtop")
            bx, by, bw = WIDTH // 2 - 130, 36, 260
            surf.blit(self.rr(bw + 6, 22, (10, 20, 44, 200), None, 0, 11), (bx - 3, by - 3))
            frac = min(1.0, g.cleared / g.level.pipes)
            if frac > 0:
                fw = max(16, int(bw * frac / 4) * 4)
                surf.blit(self.rr(fw, 16, (98, 226, 134), None, 0, 8), (bx, by))
            self.text(surf, "tiny", "%d / %d gates" % (g.cleared, g.level.pipes), WHITE, (WIDTH // 2, by + 26), "midtop")
        self.text(surf, "tiny", "SCORE", CREAM, (WIDTH - 24, 12), "topright")
        self.text(surf, "h2", str(g.score), WHITE, (WIDTH - 24, 28), "topright")

    def draw_ready(self, surf):
        pulse = 0.5 + 0.5 * math.sin(self.g.t * 5)
        x, y, w = 236, 340, 380
        surf.blit(self.rr(w, 52, (10, 20, 44, 230), (255, int(190 + 50 * pulse), 90), 3, 26), (x, y))
        self.text(surf, "bodyb", "Press SPACE or click to flap", WHITE, (x + w // 2, y + 26), "center")

    # ------------------------------------------------------------ screens
    def draw_menu(self, surf):
        g = self.g
        self.text(surf, "title", "JINGLE FLAP", GOLD, (WIDTH // 2, 24), "midtop")
        self.text(surf, "body", "Santa delivers TeamCity to every unhappy CI", INK, (WIDTH // 2, 128), "midtop",
                  shadow=False)
        surf.blit(self.rr(660, 236, (8, 18, 44, 214), (255, 255, 255, 70), 3, 26), (120, 252))
        for i, line in enumerate(wrap_text(self.f["body"], "Fly through the candy-cane gates, then answer 3 Christmas "
                                                          "and TeamCity questions!", 620)):
            self.text(surf, "body", line, WHITE, (WIDTH // 2, 270 + i * 32), "midtop")
        bx, by, bw, bh = WIDTH // 2 - 120, 346, 240, 66
        hover = inside(self.mouse, (bx, by, bw, bh))
        surf.blit(self.rr(bw, bh, (46, 170, 100) if hover else (30, 132, 84), GOLD if hover else WHITE, 4, 33),
                  (bx, by))
        self.text(surf, "h1", "PLAY", WHITE, (WIDTH // 2, by + bh // 2), "center")
        self.text(surf, "small", "or press SPACE", CREAM, (WIDTH // 2, by + bh + 12), "midtop")
        if g.best:
            self.text(surf, "bodyb", "Best score: %d" % g.best, GOLD, (WIDTH // 2, 452), "midtop")
        self.text(surf, "smallb", "SPACE / click = flap     P = pause     M = sound on/off     ESC = quit", (36, 52, 84),
                  (WIDTH // 2, GROUND_Y + 30), "midtop", shadow=False)

    def draw_story(self, surf):
        self.panel(surf, (90, 36, 720, 528))
        surf.blit(self.logo_s[64], (122, 60))
        self.text(surf, "tiny", "CHRISTMAS EVE, 24 DECEMBER", GOLD, (210, 66))
        self.text(surf, "h1", "Santa's Special Delivery", WHITE, (210, 84))
        paras = ("Developers everywhere are stuck with slow, flaky, always-red builds.",
                 "Santa has one present for them all: TeamCity CI/CD by JetBrains.",
                 "Fly over the snowy rooftops, clear every level and answer the questions. "
                 "Then deliver TeamCity to five unhappy CI users!")
        y = 146
        for para in paras:
            for line in wrap_text(self.f["body"], para, 650):
                self.text(surf, "body", line, WHITE if para is not paras[1] else GOLD, (130, y))
                y += 30
            y += 8
        for i in range(len(gl.CUSTOMERS)):
            surf.blit(self.cust_small[i], (149 + i * 120, 394))
        self.text(surf, "bodyb", "Press SPACE to start the mission", GOLD, (WIDTH // 2, 520), "midtop")

    def draw_intro(self, surf):
        g = self.g
        self.panel(surf, (330, 130, 520, 250))
        self.text(surf, "bodyb", "LEVEL %d of %d" % (g.level_idx + 1, len(gl.LEVELS)), GOLD, (590, 156), "midtop")
        self.text(surf, "h1", g.level.name, WHITE, (590, 192), "midtop")
        self.text(surf, "body", "Fly through %d candy-cane gates" % g.level.pipes, CREAM, (590, 256), "midtop")
        self.text(surf, "small", "Grab gifts for bonus points. Then answer 3 questions!", CREAM, (590, 292), "midtop")
        self.text(surf, "bodyb", "Press SPACE to start", GOLD, (590, 332), "midtop")

    def draw_quiz(self, surf):
        g, quiz = self.g, self.g.quiz
        q = quiz.current
        self.panel(surf, (70, 24, 760, 552))
        self.text(surf, "h2", "LEVEL %d COMPLETE!" % (g.level_idx + 1), GOLD, (110, 44))
        self.text(surf, "small", "Quiz   Question %d of %d" % (quiz.index + 1, len(quiz.questions)), CREAM, (110, 86))
        for i in range(len(quiz.questions)):  # progress pips: shape + color, not color alone
            cx, cy = 700 + i * 38, 68
            if i < len(quiz.results):
                ok = quiz.results[i]
                surf.blit(self.rr(28, 28, OK_GREEN if ok else BAD_RED, None, 0, 14), (cx - 14, cy - 14))
                ic = self.icon("check" if ok else "cross", 28, WHITE, 3.4)
                surf.blit(ic, (cx - 14, cy - 14))
            else:
                surf.blit(self.rr(28, 28, DEEP_GREEN, CREAM, 3, 14), (cx - 14, cy - 14))
        top = 128
        if q.tc:  # TeamCity question badge
            surf.blit(self.rr(216, 26, (255, 255, 255), GOLD, 2, 13), (110, 114))
            surf.blit(self.logo_s[22], (114, 116))
            self.text(surf, "tiny", "TEAMCITY QUESTION", INK, (142, 119), shadow=False)
            top = 148
        for i, line in enumerate(wrap_text(self.f["h2"], q.text, 650)[:3]):
            self.text(surf, "h2", line, WHITE, (110, top + i * 38))
        for i, r in enumerate(self.option_rects()):
            self.draw_option(surf, i, r, q, quiz)
        if quiz.answered:
            ok = quiz.picked == q.answer
            head = "Correct! +%d" % gl.PTS_CORRECT if ok else "Not quite. It's: " + q.options[q.answer]
            self.text(surf, "bodyb", head, (130, 230, 160) if ok else (255, 176, 176), (110, 478))
            for i, line in enumerate(wrap_text(self.f["small"], q.fact, 680)[:2]):
                self.text(surf, "small", line, CREAM, (110, 514 + i * 26))
            if g.lock <= 0:
                last = quiz.index == len(quiz.questions) - 1
                self.text(surf, "smallb", "SPACE: %s" % ("see results" if last else "next question"), GOLD,
                          (790, 484), "topright")
        else:
            self.text(surf, "small", "Pick an answer: click it or press 1, 2 or 3", CREAM, (110, 482))

    def draw_option(self, surf, i, r, q, quiz):
        x, y, w, h = r
        answered = quiz.answered
        hover = not answered and inside(self.mouse, r)
        bg, fg, border, bw = (244, 248, 252), INK, (150, 170, 190), 2
        icon = None
        if hover:
            bg, border, bw = (255, 246, 214), GOLD, 4
        if answered:
            if i == q.answer:
                bg, fg, border, icon = OK_GREEN, WHITE, (170, 255, 200), "check"
            elif i == quiz.picked:
                bg, fg, border, icon = BAD_RED, WHITE, (255, 190, 190), "cross"
            else:
                bg, fg = (176, 190, 204), (82, 94, 108)
        surf.blit(self.rr(w, h, bg, border, bw, 16), (x, y))
        badge = INK if not answered or icon is None else WHITE
        surf.blit(self.rr(36, 36, badge, None, 0, 18), (x + 16, y + h // 2 - 18))
        badge_fg = WHITE if not answered or icon is None else (OK_GREEN if icon == "check" else BAD_RED)
        self.text(surf, "bodyb", str(i + 1), badge_fg, (x + 34, y + h // 2), "center", shadow=False)
        self.text(surf, "body", q.options[i], fg, (x + 68, y + h // 2), "midleft", shadow=False)
        if icon:
            surf.blit(self.icon(icon, 36, WHITE, 4.6), (x + w - 54, y + h // 2 - 18))

    def draw_recap(self, surf):
        g = self.g
        rw = g.reward
        cx = 320
        self.panel(surf, (40, 80, 560, 420))
        self.text(surf, "h1", "LEVEL %d CLEARED!" % (g.level_idx + 1), GOLD, (cx, 106), "midtop")
        for i in range(3):
            lit = i < rw["correct"]
            st = self.star(76, GOLD, False) if lit else self.star(76, (96, 128, 118), True)
            surf.blit(st, (cx - 90 + i * 90 - st.get_width() // 2, 212 - 40))
        self.text(surf, "bodyb", "Quiz: %d of %d correct" % (rw["correct"], gl.QUESTIONS_PER_LEVEL), WHITE,
                  (cx, 268), "midtop")
        if rw["perfect"]:
            self.text(surf, "bodyb", "Perfect! +%d bonus points" % gl.PTS_PERFECT, GOLD, (cx, 308), "midtop")
            if rw["heart"]:
                surf.blit(self.heart(30, (240, 56, 76)), (cx - 78, 346))
                self.text(surf, "bodyb", "+1 heart", WHITE, (cx - 40, 348))
            else:
                self.text(surf, "small", "Hearts are already full", CREAM, (cx, 350), "midtop")
        else:
            self.text(surf, "small", "Get all 3 right next time for a bonus heart!", CREAM, (cx, 312), "midtop")
        self.text(surf, "body", "Score: %d" % g.score, WHITE, (cx, 394), "midtop")
        nxt = "Press SPACE: deliver TeamCity!" if g.level_idx >= len(gl.LEVELS) - 1 else \
            "Press SPACE for Level %d: %s" % (g.level_idx + 2, gl.LEVELS[g.level_idx + 1].name)
        self.text(surf, "bodyb", nxt, GOLD, (cx, 446), "midtop")
        # this level's grumpy customer, still waiting for TeamCity (they all get it in the finale)
        i = g.level_idx
        feet, px = 486, 762
        surf.blit(self.rr(130, 20, (232, 242, 252), None, 0, 10), (px - 65, feet - 8))
        surf.blit(self.cust[i][0], (px - 75, feet - 178))
        b = self.bubble(gl.SAD_LINES[i], BAD_RED)
        surf.blit(b, (px - b.get_width() // 2, feet - 150 - b.get_height()))
        self.text(surf, "smallb", "Waiting for TeamCity...", CREAM, (px, feet + 40), "midtop")

    def draw_over(self, surf):
        g = self.g
        self.panel(surf, (230, 90, 440, 400), fill=(40, 22, 34), border=(255, 130, 130))
        self.text(surf, "h1", "SLEIGH DOWN!", (255, 140, 140), (WIDTH // 2, 118), "midtop")
        self.text(surf, "body", "The reindeer need a rest.", CREAM, (WIDTH // 2, 178), "midtop")
        self.text(surf, "small", "Reached level %d: %s" % (g.level_idx + 1, g.level.name), CREAM, (WIDTH // 2, 222), "midtop")
        self.text(surf, "tiny", "SCORE", CREAM, (WIDTH // 2, 262), "midtop")
        self.text(surf, "title", str(g.score), WHITE, (WIDTH // 2, 278), "midtop")
        if g.new_best:
            self.text(surf, "bodyb", "New best score!", GOLD, (WIDTH // 2, 376), "midtop")
        else:
            self.text(surf, "body", "Best: %d" % g.best, CREAM, (WIDTH // 2, 376), "midtop")
        self.text(surf, "small", "Questions right: %d of %d" % (g.total_correct, g.total_asked), CREAM,
                  (WIDTH // 2, 414), "midtop")
        if g.lock <= 0:
            self.text(surf, "smallb", "SPACE: try again      ESC: menu", GOLD, (WIDTH // 2, 448), "midtop")

    def draw_win(self, surf):
        g = self.g
        self.panel(surf, (140, 18, 620, 340))
        self.text(surf, "h1", "MERRY CHRISTMAS!", GOLD, (WIDTH // 2, 34), "midtop")
        surf.blit(self.logo_s[64], (143, 30))
        surf.blit(self.logo_s[64], (693, 30))
        self.text(surf, "bodyb", "Every customer is happy with TeamCity!", WHITE, (WIDTH // 2, 100), "midtop")
        title = ("Christmas Champion" if g.total_correct == g.total_asked else
                 "Santa's Best Helper" if g.total_correct >= g.total_asked * 0.7 else "Elf in Training")
        self.text(surf, "h2", title, GOLD, (WIDTH // 2, 142), "midtop")
        self.text(surf, "small", "Questions right: %d of %d" % (g.total_correct, g.total_asked), CREAM,
                  (WIDTH // 2, 184), "midtop")
        self.text(surf, "tiny", "FINAL SCORE", CREAM, (WIDTH // 2, 218), "midtop")
        w, _ = self.text(surf, "h1", str(g.score), WHITE, (WIDTH // 2, 234), "midtop")
        if g.new_best:
            self.text(surf, "smallb", "New best!", GOLD, (WIDTH // 2 + w // 2 + 18, 252))
        if g.lock <= 0:
            self.text(surf, "smallb", "Press SPACE to return to the menu", GOLD, (WIDTH // 2, 310), "midtop")


async def run():
    """Main loop. Async so the same code runs in a browser via pygbag."""
    pygame.init()
    try:
        flags = 0 if sys.platform == "emscripten" else (pygame.SCALED | pygame.RESIZABLE)
        screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
    except pygame.error:
        screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Jingle Flap - Santa delivers TeamCity")
    # a quick loading frame, because drawing all the vector art takes a moment
    screen.fill((20, 44, 88))
    lf = pygame.font.Font(os.path.join(ASSETS, "LiberationSans-Bold.ttf"), 34)
    msg = lf.render("Loading Santa's workshop...", True, (255, 255, 255))
    screen.blit(msg, ((WIDTH - msg.get_width()) // 2, HEIGHT // 2 - 20))
    pygame.display.flip()
    await asyncio.sleep(0.05)
    print("[jingle] building art...")
    app = App()
    print("[jingle] ready")
    clock = pygame.time.Clock()
    while app.running:
        dt = clock.tick(60) / 1000.0
        for e in pygame.event.get():
            app.handle(e)
        app.update(dt)
        app.draw(screen)
        pygame.display.flip()
        await asyncio.sleep(0)  # lets the browser breathe; a no-op on desktop
    app.save()
    pygame.quit()


if __name__ == "__main__":
    asyncio.run(run())
