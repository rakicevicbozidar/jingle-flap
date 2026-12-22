"""Pre-draw the game's sprites and save them as PNGs in assets/baked/ (used by build_web.py).

The web version loads these instead of drawing them at start-up, so the game opens much faster.
Run by hand with:  python bake_assets.py
"""
import os
import random
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def bake(out_dir=None):
    """Draw every sprite and write it to out_dir. Returns the number of PNG files written."""
    out_dir = out_dir or os.path.join(HERE, "assets", "baked")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)
    import pygame
    import art
    import game_logic as gl
    import jingle_flap as jf

    pygame.init()
    pygame.display.set_mode((gl.WIDTH, gl.HEIGHT))
    art.BAKE_DIR, art.BAKING = out_dir, True
    try:
        app = jf.App(save_path=os.path.join(tempfile.gettempdir(), "jingle_bake_save.json"), rng=random.Random(1), sound=False)
        for theme in art.THEMES:
            app.theme_assets(theme)
        for i in range(len(gl.CUSTOMERS)):
            app.bubble(gl.SAD_LINES[i], jf.BAD_RED)
            app.bubble(gl.HAPPY_LINES[i], jf.OK_GREEN)
    finally:
        art.BAKING = False
    return len([f for f in os.listdir(out_dir) if f.endswith(".png")])


if __name__ == "__main__":
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    sys.path.insert(0, HERE)
    print("Baked %d sprites into assets/baked" % bake())
