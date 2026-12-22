"""Build the browser version with pygbag (Python -> WebAssembly).

    pip install pygbag pygame-ce
    python build_web.py            # builds into web_build/build/web
    python build_web.py --serve    # builds, then serves it on http://localhost:8000
    python build_web.py --serve --bake   # experimental: pre-draw the sprites for a faster start-up

Only the game files are copied into a clean folder first, so tests and screenshots
do not end up in the web bundle. After pygbag has built the page, web/inject.* is added:
a responsive canvas (fits any window or phone, keeps the 3:2 shape) and the designed start screen.
The output in web_build/build/web is plain static files: upload it to itch.io, GitHub Pages, Netlify, ...
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "web_build")
SITE = os.path.join(OUT, "build", "web")
FILES = ["main.py", "jingle_flap.py", "game_logic.py", "questions.py", "art.py"]
PORT = 8000


def read(*parts):
    with open(os.path.join(HERE, *parts), encoding="utf-8") as f:
        return f.read()


def polish_page():
    """Add the responsive CSS, the start screen and a proper page title to pygbag's index.html."""
    path = os.path.join(SITE, "index.html")
    with open(path, encoding="utf-8") as f:
        html = f.read()
    css = "<style id=\"jf-style\">\n" + read("web", "inject.css") + "</style>\n"
    meta = "" if "viewport" in html else '<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">\n'
    head = meta + css
    html = html.replace("</head>", head + "</head>", 1) if "</head>" in html else head + html
    body = read("web", "inject.html") + "<script>\n" + read("web", "inject.js") + "</script>\n"
    html = html.replace("</body>", body + "</body>", 1) if "</body>" in html else html + body
    title = "<title>Jingle Flap - Santa delivers TeamCity</title>"
    html = re.sub(r"<title>.*?</title>", title, html, count=1, flags=re.S) if "<title>" in html else html.replace("<head>", "<head>" + title, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    shutil.copy(os.path.join(HERE, "assets", "teamcity.png"), os.path.join(SITE, "jf-logo.png"))
    open(os.path.join(SITE, ".nojekyll"), "w").close()  # lets GitHub Pages serve every file


def bake():
    """Pre-draw the sprites into assets/baked so the browser can load them instead of drawing at start-up."""
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    r = subprocess.run([sys.executable, os.path.join(HERE, "bake_assets.py")], env=env)
    if r.returncode != 0:
        print("WARNING: baking sprites failed; the game will draw them at start-up instead (slower to open).")
        shutil.rmtree(os.path.join(HERE, "assets", "baked"), ignore_errors=True)


def main():
    try:
        import pygbag  # noqa: F401
    except ImportError:
        sys.exit("pygbag is not installed. Run:  python -m pip install pygbag pygame-ce")
    shutil.rmtree(os.path.join(HERE, "assets", "baked"), ignore_errors=True)
    if "--bake" in sys.argv:   # experimental: faster start-up, but not yet verified in a real browser
        bake()
    else:
        print("Not baking sprites (add --bake to try the faster start-up).")
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    for name in FILES:
        shutil.copy(os.path.join(HERE, name), OUT)
    shutil.copytree(os.path.join(HERE, "assets"), os.path.join(OUT, "assets"))
    if "--serve" in sys.argv:
        serve()
        return
    cmd = [sys.executable, "-m", "pygbag", "--build", OUT]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    polish_page()
    print("\nDone. Static site files are in:", SITE)


def serve():
    """Use pygbag's own server (it also fetches the Python runtime and pygame files the page needs),
    and add the start screen to the page as soon as pygbag has written it."""
    import socket
    import threading
    import time
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit("Port %d is busy (an old server is still running). Stop it with Ctrl+C in its window, "
                     "or run:  lsof -ti :%d | xargs kill" % (PORT, PORT))

    def polish_when_ready():
        path = os.path.join(SITE, "index.html")
        for _ in range(600):
            time.sleep(0.2)
            try:
                with open(path, encoding="utf-8") as f:
                    html = f.read()
            except OSError:
                continue
            if "</html>" in html.lower():
                if "jf-splash" not in html:
                    polish_page()
                    print("[jingle] start screen added to the page")
                return
        print("[jingle] WARNING: could not add the start screen (pygbag's page never appeared)")

    threading.Thread(target=polish_when_ready, daemon=True).start()
    cmd = [sys.executable, "-m", "pygbag", OUT]
    print("Running:", " ".join(cmd), "\nOpen http://localhost:%d in Chrome. Press Ctrl+C here to stop." % PORT)
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
