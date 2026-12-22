# Jingle Flap: Santa delivers TeamCity

A Christmas flying game written only in Python (pygame-ce).

**Story:** It's Christmas Eve and developers are stuck with slow, flaky, always-red builds.
Santa has one present for them all: TeamCity CI/CD by JetBrains. Fly the sleigh through
5 levels of candy-cane gates, answer Christmas and TeamCity questions after each level,
then deliver TeamCity to five unhappy CI users (Jenkins, GitLab CI, CircleCI, GitHub
Actions, Bamboo) and turn them all happy.


After every level, that level's grumpy customer (Jenkins, GitLab CI, CircleCI, GitHub Actions, Bamboo) appears on the recap screen, still waiting for TeamCity. In the finale, Santa delivers TeamCity to all five.

## Run it on your computer

```
python3 -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install pygame-ce
python main.py
```

(It needs `pygame-ce`, a drop-in replacement for pygame that has wheels for newer Pythons
and is the version pygbag supports for the web.)

## Put it on the web (still 100% Python)

```
pip install pygbag pygame-ce
python build_web.py            # builds static files into web_build/build/web
python build_web.py --serve    # same, plus a local test server at http://localhost:8000
```

`web_build/build/web` is a plain static site. Upload its contents to itch.io, GitHub Pages,
Netlify or any web host. Test in a Chromium-based browser first. The first load takes a few
seconds because pygbag downloads its Python runtime, and the game then draws its art.

## How to play

| Input | Action |
|---|---|
| SPACE / UP / W / click / tap | Flap (also: continue on every screen) |
| 1, 2, 3 (or click) | Pick a quiz answer |
| P or ESC | Pause |
| M | Sound on/off |

- 5 levels, each faster and narrower: Snowy Village, Frozen Forest, Gingerbread Lane,
  North Pole, Aurora Night.
- 3 hearts (max 5). A crash costs a heart. 0 hearts = game over.
- Gate +10, gift +25, correct answer +100, perfect quiz +200 and +1 heart, each happy customer +100.
- Every quiz has 3 questions: 1 TeamCity question on levels 1 to 3, 2 on levels 4 and 5.
- Best score is saved. `JINGLE_REDUCE_MOTION=1` turns off screen shake and flashes.

## Files

- `game_logic.py`: all rules (physics, levels, lives, scoring, quiz flow, finale). No pygame needed.
- `questions.py`: 31 Christmas questions plus 13 TeamCity questions (`TC_QUESTIONS`). Add your own.
- `art.py`: all graphics, drawn as shapes at high resolution and smooth-scaled (vector look).
- `jingle_flap.py`: drawing, input, effects, synthesized sound. `main.py`: entry point.
- `assets/`: TeamCity logo (supplied by you) and the Liberation Sans font (SIL OFL license).
- `tests/`: unit tests (`python -m unittest discover -s tests`) and `tests/preview.py`, which plays
  the whole game through a Pillow stand-in for pygame and saves screenshots (needs Pillow).

## Web build, Git and release

- `python build_web.py --serve` builds the browser version and serves it on http://localhost:8000.
  The page is responsive: the game scales to any window or phone screen and keeps its 3:2 shape.
  The start screen is in `web/inject.*` (added to pygbag's page after the build).
- Publish: push to GitHub, set Settings > Pages > Source to "GitHub Actions". Every push to `main` runs
  the tests, builds the game and deploys it to GitHub Pages.
- Release: `git tag v1.0.0 && git push origin v1.0.0` also creates a GitHub Release with
  `jingle-flap-web.zip` (the static site, for itch.io or any host).
- Experimental fast start-up (`python build_web.py --serve --bake`, off by default): it first runs `bake_assets.py`, which draws all sprites once and saves them as PNGs in `assets/baked/`. The browser loads those instead of drawing them (slow in WebAssembly). If `art.py` changes, stale PNGs are ignored automatically.
