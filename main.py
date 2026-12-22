"""Entry point:  python main.py   (also the file pygbag looks for when building for the web)."""
import asyncio
import sys
import traceback

print("[jingle] starting, python", sys.version.split()[0])


async def boot():
    try:
        import jingle_flap
        print("[jingle] modules imported")
        await jingle_flap.run()
    except BaseException:
        text = traceback.format_exc()
        print("[jingle] CRASH\n" + text)
        await show_error(text)


async def show_error(text):
    """If anything fails, show the error on the page instead of a blank screen."""
    import pygame
    pygame.init()
    screen = pygame.display.get_surface() or pygame.display.set_mode((900, 600))
    screen.fill((90, 10, 10))
    font = pygame.font.Font(None, 22)
    lines = ["Jingle Flap crashed. Please send a screenshot of this screen:", ""]
    for raw in text.splitlines()[-18:]:
        while len(raw) > 100:
            lines.append(raw[:100])
            raw = raw[100:]
        lines.append(raw)
    for i, ln in enumerate(lines[:26]):
        screen.blit(font.render(ln, True, (255, 255, 255)), (16, 12 + i * 22))
    while True:
        pygame.display.flip()
        await asyncio.sleep(0.1)
        pygame.event.pump()


asyncio.run(boot())
