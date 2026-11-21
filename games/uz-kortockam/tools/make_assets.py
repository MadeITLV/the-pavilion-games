"""Draws the high-definition sprites for Uz kortočkām into ../assets.

Sprites are authored at 4 pixels per lo unit, as the engine contract asks.
Each is drawn three times larger and smoothed down, which gives clean edges.
Run:  python tools/make_assets.py
"""
import math
import os
import pathlib

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

OUT = pathlib.Path(__file__).resolve().parent.parent / "assets"
SS = 3          # supersampling
U = 4 * SS      # drawing pixels per lo unit

BALSAM = (30, 26, 28)
DAUGAVA = (36, 54, 79)
TRAM = (63, 111, 168)
CARMINE = (158, 43, 53)
BRICK = (200, 85, 61)
AMBER = (226, 163, 58)
VERDIGRIS = (95, 168, 143)
CONCRETE = (142, 140, 132)
PLASTER = (239, 230, 207)
WHITE = (255, 255, 255)
SKIN = (236, 200, 170)
PINK = (226, 140, 130)


def lite(c, f=0.35):
    return tuple(int(v + (255 - v) * f) for v in c)


def dark(c, f=0.35):
    return tuple(int(v * (1 - f)) for v in c)


class Canvas:
    """Coordinates are lo units; shapes get a dark outline like the covers."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.s = pygame.Surface((int(w * U), int(h * U)), pygame.SRCALPHA)
        self.ol = 0.45  # outline width in lo units

    def _p(self, pts):
        return [(x * U, y * U) for x, y in pts]

    def poly(self, pts, col, outline=True):
        if outline:
            pygame.draw.polygon(self.s, BALSAM, self._p(pts), int(self.ol * 2 * U))
            for x, y in pts:
                pygame.draw.circle(self.s, BALSAM, (x * U, y * U), self.ol * U)
        pygame.draw.polygon(self.s, col, self._p(pts))

    def ell(self, cx, cy, rx, ry, col, outline=True):
        if outline:
            o = self.ol
            pygame.draw.ellipse(self.s, BALSAM, ((cx - rx - o) * U, (cy - ry - o) * U,
                                                 (rx + o) * 2 * U, (ry + o) * 2 * U))
        pygame.draw.ellipse(self.s, col, ((cx - rx) * U, (cy - ry) * U, rx * 2 * U, ry * 2 * U))

    def rect(self, x, y, w, h, col, outline=True, r=0.0):
        if outline:
            o = self.ol
            pygame.draw.rect(self.s, BALSAM, ((x - o) * U, (y - o) * U, (w + 2 * o) * U, (h + 2 * o) * U),
                             border_radius=int((r + o) * U))
        pygame.draw.rect(self.s, col, (x * U, y * U, w * U, h * U), border_radius=int(r * U))

    def line(self, a, b, col, w=0.5):
        pygame.draw.line(self.s, col, (a[0] * U, a[1] * U), (b[0] * U, b[1] * U), max(1, int(w * U)))
        for p in (a, b):
            pygame.draw.circle(self.s, col, (p[0] * U, p[1] * U), w * U / 2)

    def limb(self, a, b, col, w):
        self.line(a, b, BALSAM, w + self.ol * 2)
        self.line(a, b, col, w)

    def save(self, name):
        out = pygame.transform.smoothscale(self.s, (int(self.w * 4), int(self.h * 4)))
        pygame.image.save(out, str(OUT / name))


def seed():
    c = Canvas(5, 9)
    pts = [(2.5, 0.6), (4.2, 3.6), (4.0, 6.4), (2.5, 8.4), (1.0, 6.4), (0.8, 3.6)]
    c.poly(pts, BALSAM)
    for x in (1.7, 2.5, 3.3):
        c.line((x, 2.6 if x != 2.5 else 1.6), (x, 6.8 if x != 2.5 else 7.6), PLASTER, 0.35)
    c.save("seed.png")


def shell():
    c = Canvas(5, 4)
    c.poly([(0.6, 1.0), (4.4, 0.8), (3.6, 3.2), (1.2, 3.3)], PLASTER)
    c.line((1.4, 1.6), (3.6, 1.5), CONCRETE, 0.3)
    c.save("shell.png")


def tuta():
    """A newspaper cone of seeds, as sold at the market."""
    c = Canvas(14, 18)
    c.poly([(1, 5), (13, 5), (7.5, 17.4)], PLASTER)
    for i in range(4):
        y = 7 + i * 2.2
        half = (17.4 - y) / 12.4 * 5.0
        c.line((7.2 - half, y), (7.2 + half * 0.8, y), CONCRETE, 0.3)
    c.ell(7, 5, 6, 2.2, dark(PLASTER, 0.2))
    for x, y in [(3.5, 4.4), (5.2, 3.6), (7, 4.6), (8.8, 3.6), (10.5, 4.4), (6, 5.2), (8.2, 5.3), (4.6, 5.3)]:
        c.ell(x, y, 0.8, 1.3, BALSAM, outline=False)
        c.line((x, y - 0.7), (x, y + 0.7), PLASTER, 0.2)
    c.save("tuta.png")


def coin():
    c = Canvas(6, 6)
    c.ell(3, 3, 2.4, 2.4, AMBER)
    c.ell(3, 3, 1.5, 1.5, lite(AMBER), outline=False)
    c.line((3, 2.2), (3, 3.8), dark(AMBER), 0.4)
    c.save("coin.png")


def _pigeon_body(c, ox, oy, suit=False):
    grey = (126, 132, 146)
    # tail
    c.poly([(ox + 1, oy + 8), (ox + 5, oy + 7), (ox + 5, oy + 11), (ox + 0.5, oy + 11.5)], dark(grey, 0.3))
    # body
    c.ell(ox + 8, oy + 9, 5.2, 4.2, DAUGAVA if suit else grey)
    if suit:
        for dy in (-1.2, 0.2, 1.6):       # stripes on the tracksuit
            c.line((ox + 4.5, oy + 9 + dy), (ox + 9.5, oy + 9 + dy + 1.2), PLASTER, 0.35)
        c.line((ox + 10.6, oy + 6.2), (ox + 10.6, oy + 12.4), lite(DAUGAVA, 0.5), 0.35)   # zip
    else:
        c.ell(ox + 7, oy + 9.4, 3.2, 2.2, lite(grey, 0.3), outline=False)
        c.line((ox + 5, oy + 9), (ox + 9, oy + 10), dark(grey, 0.4), 0.4)
    # neck and head
    c.ell(ox + 12, oy + 5.6, 2.4, 3.4, VERDIGRIS if not suit else grey)
    c.ell(ox + 12.6, oy + 3.4, 2.5, 2.4, grey)
    if suit:                                # flat cap
        c.poly([(ox + 10.0, oy + 2.4), (ox + 15.8, oy + 2.2), (ox + 14.6, oy + 0.6), (ox + 11.0, oy + 0.7)], CONCRETE)
    c.ell(ox + 13.4, oy + 3.3, 0.75, 0.75, AMBER, outline=False)
    c.ell(ox + 13.5, oy + 3.3, 0.35, 0.35, BALSAM, outline=False)
    c.poly([(ox + 14.8, oy + 3.4), (ox + 17.2, oy + 4.2), (ox + 14.8, oy + 4.8)], AMBER)


def pigeon():
    c = Canvas(18, 16)
    _pigeon_body(c, 0, 0)
    for x in (7, 9.5):
        c.line((x, 12.8), (x, 15), BRICK, 0.5)
        c.line((x - 0.9, 15.2), (x + 1.4, 15.2), BRICK, 0.5)
    c.save("pigeon.png")


def pigeon_suit():
    """The pigeon in its own tracksuit, squatting: knees out, feet flat."""
    c = Canvas(18, 16)
    _pigeon_body(c, 0, 1, suit=True)
    for x, k in ((6.4, -1), (10.2, 1)):
        c.line((x, 13.6), (x + k * 1.8, 14.2), BRICK, 0.5)
        c.line((x + k * 1.8, 14.2), (x + k * 0.6, 15.3), BRICK, 0.5)
        c.line((x + k * 0.6 - 1, 15.4), (x + k * 0.6 + 1.2, 15.4), BRICK, 0.5)
    c.save("pigeon_suit.png")


def babushka(face="calm", name="babushka.png"):
    """face: calm, blink (eyes shut), glad (beaming at a polite squatter), cross (frowning)."""
    c = Canvas(26, 50)
    coat = (112, 78, 92)
    # legs, boots
    for x in (9.5, 15):
        c.rect(x, 40, 2.6, 6.5, (176, 150, 130))
        c.rect(x - 0.8, 45.6, 5, 3.4, BALSAM, r=1.2)
    # coat
    c.poly([(7, 16), (19, 16), (22, 41), (4, 41)], coat)
    c.line((13, 17), (13, 40.4), dark(coat), 0.4)
    for y in (22, 28, 34):
        c.ell(14.4, y, 0.7, 0.7, AMBER, outline=False)
    # arm in front, hand
    c.limb((17.5, 19), (20.5, 30), coat, 3.4)
    c.ell(20.8, 31.4, 1.6, 1.6, SKIN)
    # head with a headscarf
    c.ell(13, 10.5, 6.4, 6.6, CARMINE)
    c.poly([(8, 14.5), (18, 14.5), (15, 19.5), (11, 19.5)], CARMINE)
    c.ell(13.8, 11.4, 4.3, 4.5, SKIN)
    for x, y in [(10.2, 6.2), (15.6, 5.2), (8.2, 10), (17.9, 8.4), (12.6, 4.6)]:
        c.ell(x, y, 0.55, 0.55, PLASTER, outline=False)        # dots on the scarf
    if face in ("blink", "glad"):                               # shut, or smiling, eyes
        dy = -0.3 if face == "glad" else 0.0
        c.line((11.8, 11.0 + dy), (13.0, 11.0 - dy), BALSAM, 0.4)
        c.line((15.2, 11.0 - dy), (16.4, 11.0 + dy), BALSAM, 0.4)
    else:
        c.ell(12.4, 10.8, 0.6, 0.8, BALSAM, outline=False)
        c.ell(15.8, 10.8, 0.6, 0.8, BALSAM, outline=False)
    if face == "cross":                                         # brows down to the nose
        c.line((11.6, 9.0), (13.2, 9.7), BALSAM, 0.4)
        c.line((16.6, 9.0), (15.0, 9.7), BALSAM, 0.4)
    c.ell(11.3, 12.9, 1.0, 0.7, PINK, outline=False)
    c.ell(16.9, 12.9, 1.0, 0.7, PINK, outline=False)
    if face == "glad":                                          # a wide smile
        c.line((12.8, 13.2), (14.2, 14.2), BALSAM, 0.4)
        c.line((14.2, 14.2), (15.6, 13.2), BALSAM, 0.4)
    elif face == "cross":                                       # mouth turned down
        c.line((13.2, 14.0), (15.2, 14.0), BALSAM, 0.35)
        c.line((13.2, 14.0), (12.8, 14.4), BALSAM, 0.35)
        c.line((15.2, 14.0), (15.6, 14.4), BALSAM, 0.35)
    else:
        c.line((13.2, 13.6), (15.2, 13.6), BALSAM, 0.35)
        c.line((13.2, 13.6), (12.8, 13.2), BALSAM, 0.35)
        c.line((15.2, 13.6), (15.6, 13.2), BALSAM, 0.35)
    c.save(name)


def babushka_faces():
    babushka("blink", "babushka_mirkt.png")
    babushka("glad", "babushka_prieks.png")
    babushka("cross", "babushka_dusmas.png")


def tiklins():
    """A string shopping bag with a loaf and a bottle of kefir."""
    c = Canvas(14, 20)
    c.line((5, 0.6), (3, 7), BALSAM, 0.45)
    c.line((9, 0.6), (11, 7), BALSAM, 0.45)
    c.ell(7, 12.5, 5.6, 6.6, (222, 196, 150))
    c.rect(4, 8.5, 3.2, 8.5, WHITE, r=0.8)
    c.rect(4.6, 7.2, 2, 1.8, VERDIGRIS)
    c.ell(9.2, 13.4, 2.4, 3.6, BRICK)
    for i in range(-5, 7, 2):
        c.line((7 + i - 3, 7.4), (7 + i + 3, 18.4), BALSAM, 0.22)
        c.line((7 + i + 3, 7.4), (7 + i - 3, 18.4), BALSAM, 0.22)
    mask = Canvas(14, 20)
    mask.ell(7, 12.5, 6.0, 7.0, WHITE, outline=False)
    mask.rect(0, 0, 14, 7.6, WHITE, outline=False)
    c.s.blit(mask.s, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    c.save("tiklins.png")


def karpa():
    c = Canvas(34, 14)
    body = (150, 160, 150)
    c.poly([(27, 7), (33, 2), (32, 7), (33, 12)], dark(body, 0.2))
    c.poly([(12, 2.6), (19, 0.8), (21, 3)], dark(body, 0.2))
    c.ell(15, 7, 13, 5, body)
    c.ell(15, 8.6, 10.5, 2.8, lite(body, 0.45), outline=False)
    for x in range(9, 25, 3):
        for y in (5, 7.2):
            pygame.draw.arc(c.s, dark(body, 0.3), ((x - 1.4) * U, (y - 1.4) * U, 2.8 * U, 2.8 * U),
                            -1.2, 1.2, int(0.3 * U))
    c.ell(5.6, 5.8, 1.1, 1.1, PLASTER, outline=False)
    c.ell(5.4, 5.8, 0.5, 0.5, BALSAM, outline=False)
    c.line((2.2, 8.4), (4.4, 8.8), BALSAM, 0.35)
    c.save("karpa.png")


def paklajs():
    """A rolled carpet, carried on the shoulder."""
    c = Canvas(48, 10)
    c.rect(2, 1.6, 44, 6.8, CARMINE, r=3.2)
    for x in range(8, 42, 6):
        c.poly([(x, 5), (x + 2, 2.6), (x + 4, 5), (x + 2, 7.4)], AMBER, outline=False)
    c.ell(44, 5, 2.2, 3.3, PLASTER)
    pygame.draw.circle(c.s, CARMINE, (44 * U, 5 * U), 1.5 * U, int(0.4 * U))
    pygame.draw.circle(c.s, CARMINE, (44 * U, 5 * U), 0.6 * U)
    for x in (12, 34):
        c.line((x, 1.6), (x, 8.4), BALSAM, 0.4)
    c.save("paklajs.png")


def skapis():
    """A wardrobe. She carries it anyway."""
    c = Canvas(30, 58)
    wood = (150, 98, 58)
    c.rect(1, 1, 28, 54, wood, r=0.8)
    c.rect(0.4, 0.6, 29.2, 3, dark(wood, 0.25), r=0.8)
    for x in (2.6, 15.6):
        c.rect(x, 5.4, 11.8, 44, lite(wood, 0.18), r=0.5)
        c.rect(x + 1.8, 8, 8.2, 18, lite(wood, 0.32), outline=False, r=0.4)
        c.rect(x + 1.8, 29, 8.2, 17, lite(wood, 0.32), outline=False, r=0.4)
    c.ell(13.2, 28, 0.8, 0.8, AMBER)
    c.ell(16.8, 28, 0.8, 0.8, AMBER)
    for x in (3, 24):
        c.rect(x, 55, 3, 2.4, dark(wood, 0.4))
    c.save("skapis.png")


def skates():
    c = Canvas(12, 5)
    c.rect(0.8, 0.6, 10.4, 1.6, VERDIGRIS, r=0.4)
    for x in (2.6, 5, 7.4, 9.6):
        c.ell(x, 3.4, 1.15, 1.15, AMBER)
    c.save("skates.png")


def cat():
    """The tram driver, later on."""
    c = Canvas(14, 13)
    fur = (214, 138, 62)
    c.poly([(1.6, 5), (2.2, 0.8), (6, 3.4)], fur)
    c.poly([(12.4, 5), (11.8, 0.8), (8, 3.4)], fur)
    c.ell(7, 7.4, 5.8, 4.9, fur)
    c.rect(2.6, 2.6, 8.8, 1.8, DAUGAVA, r=0.6)          # driver's cap
    c.rect(1.8, 4.0, 10.4, 0.9, BALSAM, outline=False)
    c.ell(4.6, 7.2, 1.0, 1.3, VERDIGRIS, outline=False)
    c.ell(9.4, 7.2, 1.0, 1.3, VERDIGRIS, outline=False)
    c.ell(4.6, 7.2, 0.35, 1.0, BALSAM, outline=False)
    c.ell(9.4, 7.2, 0.35, 1.0, BALSAM, outline=False)
    c.poly([(6.3, 8.8), (7.7, 8.8), (7, 9.7)], PINK, outline=False)
    for k in (-1, 1):
        c.line((7 + k * 2.4, 9.6), (7 + k * 5.6, 9.0), BALSAM, 0.2)
        c.line((7 + k * 2.4, 10.2), (7 + k * 5.6, 10.6), BALSAM, 0.2)
    c.save("cat.png")


def flag():
    c = Canvas(10, 12)
    c.line((1, 0.8), (1, 11.4), BALSAM, 0.6)
    c.poly([(1.4, 1), (9.2, 2.4), (1.4, 5.6)], AMBER)
    c.save("flag.png")


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((1, 1))
    OUT.mkdir(exist_ok=True)
    for fn in (seed, shell, tuta, coin, pigeon, pigeon_suit, babushka, babushka_faces, tiklins, karpa,
               paklajs, skapis, skates, cat, flag):
        fn()
    print("sprites written to", OUT)
