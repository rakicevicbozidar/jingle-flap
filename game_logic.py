"""Game rules for Jingle Flap: physics, levels, lives, scoring and the quiz.

Pure Python (no pygame), so it can be unit-tested without a screen.
The pygame layer in jingle_flap.py only draws this state and feeds it input.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import questions

# --- Playfield ---------------------------------------------------------
WIDTH, HEIGHT = 900, 600
GROUND_H = 70
GROUND_Y = HEIGHT - GROUND_H
PLAYER_X = 240
HOVER_Y = 245

# --- Sleigh physics (px and seconds) -----------------------------------
PLAYER_R = 16  # hitbox radius; the drawn sprite is a little bigger = forgiving
GRAVITY = 1500.0
FLAP_V = -450.0
MAX_FALL = 720.0

# --- Candy-cane gates, gifts, lives ------------------------------------
PIPE_W = 78
GIFT_R = 16
START_LIVES = 3
MAX_LIVES = 5
QUESTIONS_PER_LEVEL = 3
INVULN_AFTER_CRASH = 1.6

# --- Scoring ------------------------------------------------------------
PTS_GATE, PTS_GIFT, PTS_CORRECT, PTS_PERFECT = 10, 25, 100, 200


@dataclass(frozen=True)
class Level:
    name: str
    pipes: int  # gates to clear before the quiz
    speed: float  # px/s the world scrolls
    gap: int  # opening height in px
    spacing: int  # px between gates
    theme: str


# --- Finale: Santa delivers TeamCity to unhappy CI users -----------------
CUSTOMERS = ("Jenkins", "GitLab CI", "CircleCI", "GitHub Actions", "Bamboo")
SAD_LINES = ("My builds are always red!", "Setting this up took ages...", "Which test failed? Nobody knows!",
             "My pipelines are a tangled mess!", "Every build is so slow...")
HAPPY_LINES = ("Green builds at last!", "Set up in minutes!", "It spotted my flaky tests!",
               "Pipelines made simple!", "Fast and reliable!")
FINALE_X = (95, 275, 455, 635, 815)  # where each customer stands
FINALE_T0 = 1.2  # seconds before the first present is dropped
FINALE_DT = 1.5  # seconds between stops
FALL_T = 0.8  # present fall time
FINALE_END = 10.2
FINALE_SPEED = (FINALE_X[1] - FINALE_X[0]) / FINALE_DT  # sleigh px/s
PTS_CUSTOMER = 100


def drop_time(i: int) -> float:
    return FINALE_T0 + i * FINALE_DT


def land_time(i: int) -> float:
    return drop_time(i) + FALL_T


def finale_sleigh_x(t: float) -> float:
    """The sleigh arrives from the left; a present dropped at stop i lands on customer i."""
    return FINALE_X[0] - FINALE_SPEED * FALL_T - FINALE_SPEED * FINALE_T0 + FINALE_SPEED * t


LEVELS = [
    Level("Snowy Village", 6, 170, 240, 330, "day"),
    Level("Frozen Forest", 8, 190, 226, 320, "sunrise"),
    Level("Gingerbread Lane", 10, 205, 214, 310, "candy"),
    Level("North Pole", 12, 222, 203, 300, "polar"),
    Level("Aurora Night", 14, 240, 192, 295, "aurora"),
]


@dataclass
class Pipe:
    x: float
    gap_y: float  # vertical centre of the opening
    gap: float
    passed: bool = False

    def rects(self):
        """(x, y, w, h) of the top and bottom candy canes."""
        top_h = self.gap_y - self.gap / 2
        bot_y = self.gap_y + self.gap / 2
        return [(self.x, 0, PIPE_W, top_h), (self.x, bot_y, PIPE_W, GROUND_Y - bot_y)]


@dataclass
class Gift:
    x: float
    y: float
    taken: bool = False


def circle_hits_rect(cx, cy, r, rx, ry, rw, rh) -> bool:
    nx = max(rx, min(cx, rx + rw))
    ny = max(ry, min(cy, ry + rh))
    return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r


class Quiz:
    def __init__(self, qs):
        self.questions = list(qs)
        self.index = 0
        self.picked = None
        self.results = []  # True/False per answered question

    @property
    def current(self):
        return self.questions[self.index]

    @property
    def answered(self) -> bool:
        return self.picked is not None

    @property
    def correct(self) -> int:
        return sum(self.results)

    def answer(self, i: int) -> bool:
        self.picked = i
        ok = i == self.current.answer
        self.results.append(ok)
        return ok

    def advance(self) -> bool:
        """Move on; False when there are no more questions."""
        self.index += 1
        self.picked = None
        return self.index < len(self.questions)


class Game:
    """States: menu, story, intro, ready, playing, quiz, recap, finale, over, win."""

    def __init__(self, rng=None, best: int = 0):
        self.rng = rng or random.Random()
        self.best = best
        self.state = "menu"
        self.events = []  # (kind, *data) tuples; the UI drains this each frame
        self.t = 0.0
        self.scroll = 0.0
        self.lock = 0.0  # ignore the main action briefly (prevents accidental skips)
        self._reset_run()
        self.y, self.vy = HOVER_Y, 0.0

    # ------------------------------------------------------------ setup
    def _reset_run(self):
        self.level_idx = 0
        self.score = 0
        self.lives = START_LIVES
        self.total_correct = 0
        self.total_asked = 0
        self.quiz = None
        self.reward = None
        self.new_best = False
        self.pipes, self.gifts = [], []
        self.cleared = self.spawned = 0
        self.invuln = 0.0
        self.finale_t = 0.0
        self.delivered = [False] * len(CUSTOMERS)

    @property
    def level(self) -> Level:
        return LEVELS[self.level_idx]

    def start_run(self):
        self._reset_run()
        self.y, self.vy = HOVER_Y, 0.0
        self.state = "story"
        self.lock = 0.3

    def to_menu(self):
        self._reset_run()
        self.state = "menu"
        self.lock = 0.25

    def _begin_level(self):
        self.cleared = self.spawned = 0
        self._reset_field()
        self.state = "intro"
        self.lock = 0.3

    def _reset_field(self):
        self.y, self.vy = HOVER_Y, 0.0
        self.pipes, self.gifts = [], []
        self.spawned = self.cleared
        self._spawn_pipe(PLAYER_X + 440)

    def _spawn_pipe(self, x):
        lvl = self.level
        lo = 60 + lvl.gap / 2
        hi = GROUND_Y - 60 - lvl.gap / 2
        prev = self.pipes[-1].gap_y if self.pipes else HOVER_Y
        shift = 120 + 15 * self.level_idx  # limit how far gates jump = fair
        gap_y = max(lo, min(hi, prev + self.rng.uniform(-shift, shift)))
        self.pipes.append(Pipe(x, gap_y, lvl.gap))
        self.spawned += 1
        if self.rng.random() < 0.45:
            gy = gap_y + self.rng.uniform(-lvl.gap * 0.22, lvl.gap * 0.22)
            self.gifts.append(Gift(x + PIPE_W / 2, gy))

    # ------------------------------------------------------------ input
    def action(self):
        """The one 'primary' input: flap / confirm / continue."""
        if self.lock > 0:
            return
        s = self.state
        if s == "menu":
            self.start_run()
        elif s == "story":
            self._begin_level()
        elif s == "finale":
            self._finish_finale()
        elif s == "intro":
            self.state = "ready"
        elif s == "ready":
            self.state = "playing"
            self._flap()
        elif s == "playing":
            self._flap()
        elif s == "quiz":
            if self.quiz.answered:
                self._advance_quiz()
        elif s == "recap":
            self._next_level()
        elif s == "over":
            self.start_run()
        elif s == "win":
            self.to_menu()

    def _flap(self):
        self.vy = FLAP_V
        self.events.append(("flap",))

    def answer(self, i: int):
        if self.state != "quiz" or self.quiz.answered or not 0 <= i < 3:
            return
        ok = self.quiz.answer(i)
        self.total_asked += 1
        if ok:
            self.total_correct += 1
            self.score += PTS_CORRECT
        self.events.append(("correct" if ok else "wrong", i))
        self.lock = 0.45

    def _advance_quiz(self):
        if self.quiz.advance():
            return
        perfect = self.quiz.correct == len(self.quiz.questions)
        heart = False
        if perfect:
            self.score += PTS_PERFECT
            if self.lives < MAX_LIVES:
                self.lives += 1
                heart = True
            self.events.append(("perfect",))
        self.reward = {"perfect": perfect, "heart": heart, "correct": self.quiz.correct}
        self.state = "recap"
        self.lock = 0.3

    def _next_level(self):
        if self.level_idx >= len(LEVELS) - 1:
            self.state = "finale"
            self.finale_t = 0.0
            self.delivered = [False] * len(CUSTOMERS)
            self.lock = 1.0
            self.events.append(("finale",))
        else:
            self.level_idx += 1
            self._begin_level()

    def _deliver(self, i: int):
        if not self.delivered[i]:
            self.delivered[i] = True
            self.score += PTS_CUSTOMER
            self.events.append(("deliver", i))

    def _finish_finale(self):
        for i in range(len(CUSTOMERS)):
            self._deliver(i)
        self._commit_best()
        self.state = "win"
        self.lock = 0.8
        self.events.append(("win",))

    def _commit_best(self):
        if self.score > self.best:
            self.best = self.score
            self.new_best = True

    # ----------------------------------------------------------- update
    def update(self, dt: float):
        self.t += dt
        self.lock = max(0.0, self.lock - dt)
        if self.state == "playing":
            self.scroll += self.level.speed * dt
            self._step(dt)
        else:
            self.scroll += 40 * dt
            if self.state in ("menu", "story", "intro", "ready"):
                self.y = HOVER_Y + math.sin(self.t * 3.2) * 8
                self.vy = 0.0
            elif self.state == "finale":
                self.finale_t += dt
                for i in range(len(CUSTOMERS)):
                    if self.finale_t >= land_time(i):
                        self._deliver(i)
                if self.finale_t >= FINALE_END:
                    self._finish_finale()

    def _step(self, dt: float):
        lvl = self.level
        self.invuln = max(0.0, self.invuln - dt)

        self.vy = min(self.vy + GRAVITY * dt, MAX_FALL)
        self.y += self.vy * dt
        if self.y < PLAYER_R:  # bonk the ceiling, but don't die
            self.y, self.vy = PLAYER_R, max(self.vy, 0.0)

        dx = lvl.speed * dt
        for p in self.pipes:
            p.x -= dx
        for g in self.gifts:
            g.x -= dx

        # spawn the next gate at a constant spacing, just off-screen
        if self.spawned < lvl.pipes and self.pipes:
            nx = self.pipes[-1].x + lvl.spacing
            if nx <= WIDTH + PIPE_W:
                self._spawn_pipe(nx)

        # scoring
        for p in self.pipes:
            if not p.passed and p.x + PIPE_W < PLAYER_X - PLAYER_R:
                p.passed = True
                self.cleared += 1
                self.score += PTS_GATE
                self.events.append(("pass", p.x))
        for g in self.gifts:
            if not g.taken and (g.x - PLAYER_X) ** 2 + (g.y - self.y) ** 2 < (PLAYER_R + GIFT_R + 6) ** 2:
                g.taken = True
                self.score += PTS_GIFT
                self.events.append(("gift", g.x, g.y))
        self.pipes = [p for p in self.pipes if p.x + PIPE_W > -20]
        self.gifts = [g for g in self.gifts if not g.taken and g.x > -40]

        # crashing
        if self.invuln <= 0 and self._collides():
            self._crash()
            return

        if self.cleared >= lvl.pipes:
            self.state = "quiz"
            self.quiz = Quiz(questions.pick(self.level_idx, self.rng, QUESTIONS_PER_LEVEL))
            self.lock = 0.5
            self.events.append(("level_complete",))

    def _collides(self) -> bool:
        if self.y + PLAYER_R >= GROUND_Y:
            return True
        for p in self.pipes:
            for rx, ry, rw, rh in p.rects():
                if circle_hits_rect(PLAYER_X, self.y, PLAYER_R, rx, ry, rw, rh):
                    return True
        return False

    def _crash(self):
        self.lives -= 1
        self.events.append(("crash", PLAYER_X, self.y))
        if self.lives <= 0:
            self._commit_best()
            self.state = "over"
            self.lock = 0.8
            self.events.append(("game_over",))
        else:
            self._reset_field()
            self.invuln = INVULN_AFTER_CRASH
            self.state = "ready"
            self.lock = 0.35
