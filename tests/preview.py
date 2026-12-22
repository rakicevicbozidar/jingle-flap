"""Drive the real UI code through a full playthrough using the Pillow stand-in for pygame.

Usage: python preview.py OUTDIR    -> writes PNG screenshots and exits non-zero on any crash.
"""
import os
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import fakepygame  # noqa: E402

sys.modules["pygame"] = fakepygame
import game_logic as gl  # noqa: E402
import jingle_flap as jf  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
os.makedirs(out, exist_ok=True)
P = fakepygame
screen = P.Surface((gl.WIDTH, gl.HEIGHT))
t0 = time.time()
app = jf.App(save_path=os.path.join(out, "save.json"), rng=random.Random(11))
print("App built in %.1fs" % (time.time() - t0))
DT = 1 / 60


def key(k):
    app.handle(P.event.Event(P.KEYDOWN, key=k))


def click(pos):
    app.handle(P.event.Event(P.MOUSEBUTTONDOWN, pos=pos, button=1))


def move(pos):
    app.handle(P.event.Event(P.MOUSEMOTION, pos=pos))


def frames(n):
    for _ in range(n):
        app.update(DT)
        app.draw(screen)


def shot(name):
    app.draw(screen)
    screen.img.convert("RGB").save(os.path.join(out, name + ".png"))
    print("saved", name)


def steer():
    up = [p for p in g.pipes if p.x + gl.PIPE_W > gl.PLAYER_X - gl.PLAYER_R]
    target = up[0].gap_y + 25 if up else gl.HOVER_Y
    if g.state == "playing" and g.y > target and g.vy > -50:
        key(P.K_SPACE)


def bot_until(states, limit=60 * 120):
    for _ in range(limit):
        if g.state in states:
            return
        if g.state == "ready":
            key(P.K_SPACE)
        steer()
        frames(1)
    raise SystemExit("bot timed out in state " + g.state)


g = app.g
frames(30)
move((450, 390))
shot("01_menu")
key(P.K_SPACE)
frames(40)
assert g.state == "story"
shot("02_story")
key(P.K_SPACE)
frames(40)
assert g.state == "intro"
shot("03_intro")
key(P.K_SPACE)
frames(30)
shot("04_ready")
key(P.K_SPACE)
for _ in range(60 * 6):  # fly a few gates with the bot
    if g.cleared >= 3:
        break
    steer()
    frames(1)
shot("05_playing")
for _ in range(180):  # crash into the ground on purpose
    frames(1)
    if g.state == "ready":
        break
frames(6)
shot("06_crash_feedback")
frames(40)
bot_until(("quiz",))
frames(20)
shot("07_quiz_unanswered")
q = g.quiz.current
move((300, app.option_rects()[1][1] + 20))
frames(2)
shot("08_quiz_hover")
key(P.K_1 + q.answer)
frames(40)
shot("09_quiz_correct")
key(P.K_SPACE)
frames(20)
q = g.quiz.current
click((300, app.option_rects()[(q.answer + 1) % 3][1] + 20))
frames(40)
shot("10_quiz_wrong")
key(P.K_SPACE)
frames(20)
q = g.quiz.current
key(P.K_1 + q.answer)
frames(40)
key(P.K_SPACE)
frames(30)
shot("11_recap")
key(P.K_SPACE)
frames(30)
assert g.level_idx == 1 and g.state == "intro", (g.level_idx, g.state)

# every theme mid-flight, and a TeamCity quiz question on each level
tc_seen = 0
for i, lvl in enumerate(gl.LEVELS):
    g.level_idx = i
    g._begin_level()
    g.state, g.lock = "ready", 0
    key(P.K_SPACE)
    for _ in range(60 * 4):
        steer()
        frames(1)
    shot("12_theme_%d_%s" % (i + 1, lvl.theme))
    bot_until(("quiz",))
    tc_seen += sum(q.tc for q in g.quiz.questions)
    if i in (0, 3):
        frames(30)
        for n in range(3):
            if g.quiz.current.tc:
                shot("13_quiz_tc_level%d" % (i + 1))
                break
            key(P.K_1 + g.quiz.current.answer)
            frames(30)
            g.lock = 0
            key(P.K_SPACE)
            frames(5)
print("TeamCity questions seen across levels:", tc_seen)
assert tc_seen >= 7

# pause
g.start_run()
g.state, g.lock = "ready", 0
frames(2)
key(P.K_p)
frames(2)
shot("14_paused")
key(P.K_p)

# game over
g.state, g.lives, g.invuln, g.y = "playing", 1, 0, gl.GROUND_Y
frames(3)
assert g.state == "over", g.state
frames(70)
shot("15_game_over")
key(P.K_ESCAPE)
assert g.state == "menu"

# finale and win
g.start_run()
g.level_idx = len(gl.LEVELS) - 1
g.total_asked, g.total_correct, g.score = 15, 14, 4321
g.reward = {"perfect": True, "heart": False, "correct": 3}
g.state, g.lock = "recap", 0
frames(30)
shot("16_recap_last")
key(P.K_SPACE)
assert g.state == "finale"
for step, tt in enumerate((0.5, 2.0, 3.2, 4.4, 5.6, 7.2, 9.0)):
    while g.finale_t < tt:
        frames(1)
    shot("17_finale_%d" % step)
while g.state == "finale":
    frames(1)
assert g.state == "win" and all(g.delivered)
frames(90)
shot("18_win")
app.save()
assert app.load_best() == g.score, (app.load_best(), g.score)
key(P.K_SPACE)
assert g.state == "menu"

assert app.snd.enabled and len(app.snd.cache) == len(app.snd.SPECS)
assert sum(s.plays for s in app.snd.cache.values()) > 3
print("ALL OK")
