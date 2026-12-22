"""Baked sprites: baking writes PNGs, and an app started from them looks identical but starts much faster."""
import os
import random
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import fakepygame  # noqa: E402

sys.modules["pygame"] = fakepygame
import art  # noqa: E402
import bake_assets  # noqa: E402
import jingle_flap as jf  # noqa: E402


class BakeTest(unittest.TestCase):
    def test_bake_and_load(self):
        d = tempfile.mkdtemp()
        n = bake_assets.bake(d)
        self.assertGreater(n, 25)
        self.assertFalse(art.BAKING)
        kw = dict(save_path=os.path.join(d, "s.json"), rng=random.Random(2), sound=False)
        art.BAKE_DIR = None
        t = time.time()
        plain = jf.App(**kw)
        t_plain = time.time() - t
        art.BAKE_DIR = d
        t = time.time()
        fast = jf.App(**kw)
        t_fast = time.time() - t
        art.BAKE_DIR = None
        print("start-up: drawn %.1fs, baked %.1fs" % (t_plain, t_fast))
        self.assertLess(t_fast, t_plain / 2)
        # identical pixels
        for a, b in ((plain.sleigh_img, fast.sleigh_img), (plain.cust[2][1], fast.cust[2][1]),
                     (plain.assets["day"]["sky"], fast.assets["day"]["sky"])):
            self.assertEqual(a.img.tobytes(), b.img.tobytes())

    def test_stale_files_ignored(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "moon_00000000_00000000_a.png"), "wb").write(b"junk")
        art.BAKE_DIR = d
        try:
            self.assertGreater(art.moon().get_width(), 10)  # falls back to drawing
        finally:
            art.BAKE_DIR = None


if __name__ == "__main__":
    unittest.main()
