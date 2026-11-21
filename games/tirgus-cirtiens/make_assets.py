"""Draws every image Tirgus cirtiens uses. Usage: python3 make_assets.py [OUTDIR]

Two kinds of image, following the project's art rule:
  assets/hd/*.png  detailed sprites the player must recognise (goods, kettlebell, dishes)
  assets/lo/*.png  8-bit pieces on the 320x180 grid (backdrop, counter, tante, scales).
                   The renderer scales these up four times without smoothing.
Goods also get two halves, NAME_a.png and NAME_b.png, split down the middle.

Goods that have a fitting photograph are digitized from it (see PHOTOS and
tools/photosprite.py); everything else on the sprite layer is drawn here and
then brought onto the same pixel grid and colour depth.
"""
import math
import os
import random
import sys
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "assets")
SS = 4  # supersampling for HD sprites
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import photosprite as ps  # noqa: E402

# name: (Open Images photo, object box as xmin xmax ymin ymax, size the object is fitted to, extra options)
PHOTOS = dict(
    silke=("validation/3a959dcaa12481df", (0.044, 0.932, 0.151, 0.859), (146, 70), dict(contrast=1.5, colour=0.8)),
    maize=("validation/e4358aa6077c0a31", (0.077, 0.969, 0.113, 0.925), (130, 80), dict(contrast=1.1, colour=0.75)),
    kaposts=("test/5dca9e0492bb814e", (0.195, 0.781, 0.084, 0.936), (120, 116), {}),
    arbuzs=("test/15af9b72490c2251", (0.088, 0.697, 0.186, 0.753), (140, 130), {}),
    banans=("test/c7d1b8d77ca90b86", (0.074, 0.417, 0.304, 0.915), (120, 130), {}),
    gurkis=("test/287909df1719f47e", (0.126, 0.964, 0.357, 0.69), (140, 60), {}),
    kartupelis=("test/49503fe11acb5f7a", (0.094, 0.668, 0.304, 0.897), (110, 100), {}),
)

P = dict(
    balsam=(30, 26, 28), daugava=(36, 54, 79), tram=(63, 111, 168),
    carmine=(158, 43, 53), brick=(200, 85, 61), amber=(226, 163, 58),
    verdigris=(95, 168, 143), concrete=(142, 140, 132), plaster=(239, 230, 207),
)
INK = (24, 18, 24)


def mix(c, t, f):
    return tuple(round(a + (b - a) * f) for a, b in zip(c, t))


def lite(c, f=0.35):
    return mix(c, (255, 250, 235), f)


def dark(c, f=0.35):
    return mix(c, (20, 14, 22), f)


# ------------------------------------------------------------------ HD canvas
class HD:
    """A square canvas in sprite units, drawn SS times larger and scaled down."""

    def __init__(self, size):
        self.size = size
        self.im = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def _p(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, pts, fill, outline=INK, w=3):
        self.d.polygon(self._p(pts), fill=fill)
        if outline:
            self.d.line(self._p(pts + [pts[0]]), fill=outline, width=int(w * SS), joint="curve")

    def ell(self, cx, cy, rx, ry, fill, outline=INK, w=3):
        box = [(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS]
        self.d.ellipse(box, fill=fill, outline=outline, width=int(w * SS) if outline else 0)

    def line(self, pts, fill, w=3):
        self.d.line(self._p(pts), fill=fill, width=int(w * SS), joint="curve")
        r = w * SS / 2
        for x, y in (self._p(pts)[0], self._p(pts)[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def arc(self, cx, cy, rx, ry, a0, a1, fill, w=3):
        box = [(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS]
        self.d.arc(box, a0, a1, fill=fill, width=int(w * SS))

    def rrect(self, x, y, w, h, r, fill, outline=INK, ow=3):
        self.d.rounded_rectangle([x * SS, y * SS, (x + w) * SS, (y + h) * SS], radius=r * SS,
                                 fill=fill, outline=outline, width=int(ow * SS) if outline else 0)

    def done(self):
        return self.im.resize((self.size, self.size), Image.LANCZOS)


def blob(cx, cy, rx, ry, n=40, wob=0.0, seed=0, rot=0.0):
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + wob * (math.sin(2 * a + ph[0]) + 0.6 * math.sin(3 * a + ph[1]) + 0.4 * math.sin(5 * a + ph[2])) / 2
        x, y = rx * k * math.cos(a), ry * k * math.sin(a)
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)))
    return pts


S = 160  # goods canvas


def silke():
    c = HD(S)
    blue, belly = P["tram"], (232, 232, 224)
    # tail
    c.poly([(128, 80), (154, 56), (148, 80), (154, 104)], dark(blue, 0.25))
    # body
    body = [(10, 82), (22, 66), (48, 56), (84, 56), (112, 66), (132, 80), (112, 94), (84, 104), (48, 106), (22, 98)]
    c.poly(body, belly)
    back = [(12, 78), (22, 66), (48, 56), (84, 56), (112, 66), (132, 80), (100, 78), (60, 74), (30, 76)]
    c.poly(back, blue, outline=None)
    c.line(body + [body[0]], INK, 3)
    c.poly([(60, 56), (78, 42), (92, 58)], dark(blue, 0.2))           # fin
    c.poly([(66, 104), (76, 116), (86, 103)], lite(blue, 0.3))
    for x in (58, 74, 90, 104):                                        # scales
        c.arc(x, 82, 9, 12, -70, 70, mix(belly, blue, 0.45), 2)
    c.arc(34, 80, 8, 14, -80, 80, INK, 2)                              # gill
    c.ell(24, 76, 6, 6, (255, 255, 255), INK, 2)
    c.ell(25, 76, 2.5, 2.5, INK, None)
    c.line([(40, 64), (86, 61)], lite(blue, 0.5), 2.5)
    return c.done()


def maize():
    c = HD(S)
    crust = (92, 52, 34)
    c.rrect(14, 48, 132, 66, 30, crust)
    c.rrect(22, 54, 112, 20, 10, lite(crust, 0.18), None)
    for x in (44, 66, 88, 110):
        c.line([(x, 60), (x + 10, 96)], (196, 132, 70), 4)
    rnd = random.Random(4)
    for _ in range(26):                                                # caraway seeds
        x, y = rnd.uniform(26, 134), rnd.uniform(62, 106)
        a = rnd.uniform(0, 3.14)
        c.line([(x, y), (x + 4 * math.cos(a), y + 4 * math.sin(a))], (226, 190, 120), 1.6)
    return c.done()


def kaposts():
    c = HD(S)
    g = (150, 196, 120)
    c.poly(blob(80, 82, 58, 54, wob=0.05, seed=2), g)
    c.poly(blob(64, 90, 40, 40, wob=0.08, seed=5), lite(g, 0.25), outline=dark(g, 0.35), w=2)
    c.poly(blob(96, 76, 34, 36, wob=0.08, seed=7), lite(g, 0.12), outline=dark(g, 0.35), w=2)
    for a in (-0.9, -0.3, 0.3, 0.9):                                   # leaf veins
        c.line([(78, 118), (78 + 40 * math.sin(a), 118 - 62 * math.cos(a))], lite(g, 0.5), 2)
    c.arc(80, 82, 58, 54, 200, 250, lite(g, 0.6), 4)
    return c.done()


def biete():
    c = HD(S)
    r = (128, 28, 62)
    for dx, col in ((-14, P["verdigris"]), (2, dark(P["verdigris"], 0.2)), (16, P["verdigris"])):
        c.line([(80, 48), (80 + dx, 14)], dark(P["carmine"], 0.1), 4)
        c.ell(80 + dx * 1.3, 12, 9, 12, col, INK, 2)
    c.poly([(40, 60), (80, 44), (120, 60), (126, 86), (104, 116), (84, 132), (80, 152), (76, 132), (56, 116), (34, 86)], r)
    c.arc(80, 86, 34, 34, 190, 250, lite(r, 0.45), 5)
    c.line([(62, 104), (98, 104)], dark(r, 0.25), 2)
    c.line([(68, 116), (92, 116)], dark(r, 0.25), 2)
    return c.done()


def gurkis():
    c = HD(S)
    g = (62, 132, 96)
    c.rrect(10, 56, 140, 48, 24, g)
    c.rrect(20, 62, 120, 12, 6, lite(g, 0.3), None)
    rnd = random.Random(9)
    for _ in range(22):
        x, y = rnd.uniform(24, 136), rnd.uniform(74, 96)
        c.ell(x, y, 2.2, 2.2, lite(g, 0.55), None)
    c.ell(16, 80, 5, 7, dark(g, 0.3), None)
    return c.done()


def dilles():
    c = HD(S)
    g = (74, 150, 84)
    for a, ln in ((-0.5, 96), (-0.2, 110), (0.1, 112), (0.4, 98), (0.65, 84)):
        x1, y1 = 80 + ln * math.sin(a), 140 - ln * math.cos(a)
        c.line([(80, 140), (x1, y1)], dark(g, 0.3), 3)
        for k in range(7):                                             # umbel
            b = a + (k - 3) * 0.32
            c.line([(x1, y1), (x1 + 20 * math.sin(b), y1 - 20 * math.cos(b))], g, 2)
            c.ell(x1 + 22 * math.sin(b), y1 - 22 * math.cos(b), 3.4, 3.4, (214, 206, 92), None)
        for k in (0.35, 0.55, 0.75):                                   # feathery leaves
            mx, my = 80 + ln * k * math.sin(a), 140 - ln * k * math.cos(a)
            c.line([(mx - 12, my - 5), (mx, my), (mx + 12, my - 5)], lite(g, 0.2), 1.6)
    c.rrect(66, 112, 28, 12, 3, P["carmine"], INK, 2)                  # rubber band
    return c.done()


def arbuzs():
    c = HD(S)
    g = (44, 110, 70)
    c.ell(80, 80, 70, 66, g)
    for k in (-44, -22, 0, 22, 44):
        pts = [(80 + k * math.cos(t) * 1.0 + 3 * math.sin(6 * t + k), 80 + 62 * math.sin(t))
               for t in [i / 20 * math.pi - math.pi / 2 for i in range(21)]]
        c.line(pts, dark(g, 0.4), 6)
    c.arc(80, 80, 60, 56, 200, 250, lite(g, 0.6), 6)
    c.ell(80, 80, 70, 66, None, INK, 3)
    c.line([(80, 14), (84, 6)], dark(g, 0.5), 4)
    return c.done()


def kartupelis():
    c = HD(S)
    b = (190, 150, 96)
    c.poly(blob(80, 82, 56, 40, wob=0.12, seed=11, rot=-0.2), b)
    for x, y in ((56, 72), (92, 96), (106, 70), (70, 100)):
        c.ell(x, y, 3.5, 2.5, dark(b, 0.4), None)
    c.arc(76, 80, 46, 30, 200, 260, lite(b, 0.5), 4)
    c.ell(112, 92, 7, 5, dark(b, 0.18), None)                          # a bit of soil
    return c.done()


def banans():
    c = HD(S)
    y = (244, 206, 66)
    outer = [(80 + 62 * math.cos(t), 54 + 62 * math.sin(t)) for t in [math.radians(a) for a in range(20, 161, 10)]]
    inner = [(80 + 40 * math.cos(t), 44 + 46 * math.sin(t)) for t in [math.radians(a) for a in range(160, 19, -10)]]
    c.poly(outer + inner, y)
    mid = [(80 + 52 * math.cos(t), 50 + 55 * math.sin(t)) for t in [math.radians(a) for a in range(30, 151, 10)]]
    c.line(mid, dark(y, 0.2), 2)
    c.ell(140, 74, 5, 6, (70, 50, 30), INK, 2)
    c.ell(20, 74, 4, 5, (70, 50, 30), INK, 2)
    for i in range(3):                                                 # sparkle, it is a miracle
        sx, sy = (30 + i * 46, 30 + (i % 2) * 14)
        c.poly([(sx, sy - 9), (sx + 3, sy - 3), (sx + 9, sy), (sx + 3, sy + 3), (sx, sy + 9), (sx - 3, sy + 3), (sx - 9, sy), (sx - 3, sy - 3)],
               (255, 255, 255), outline=P["amber"], w=1.5)
    return c.done()


def bumba():
    """The svaru bumba: a 16 kg kettlebell."""
    c = HD(S)
    iron = (54, 54, 64)
    c.d.arc([44 * SS, 8 * SS, 116 * SS, 80 * SS], 180, 360, fill=INK, width=20 * SS)
    c.d.arc([47 * SS, 11 * SS, 113 * SS, 77 * SS], 180, 360, fill=iron, width=14 * SS)
    c.rrect(40, 42, 20, 24, 4, iron)
    c.rrect(100, 42, 20, 24, 4, iron)
    c.ell(80, 100, 54, 52, iron)
    c.arc(80, 100, 44, 42, 195, 255, lite(iron, 0.45), 6)
    c.rrect(54, 88, 52, 26, 5, P["carmine"], INK, 2)
    # "16" in fat strokes
    c.line([(64, 96), (68, 93), (68, 108)], P["plaster"], 3.5)
    c.line([(90, 93), (80, 100), (80, 106)], P["plaster"], 3.5)
    c.ell(86, 104, 6, 5, None, P["plaster"], 3.5)
    return c.done()


FLESH = dict(silke=(236, 170, 160), maize=(120, 78, 48), kaposts=(232, 240, 200), biete=(184, 40, 96),
             gurkis=(190, 224, 160), dilles=(150, 200, 120), arbuzs=(226, 60, 70), kartupelis=(244, 230, 180),
             banans=(252, 244, 200))


def halves(im, flesh):
    """Split a sprite down the middle and paint the cut face."""
    w, h = im.size
    px = im.load()
    out = []
    for side in (0, 1):
        half = im.copy()
        hp = half.load()
        for y in range(h):
            for x in range(w):
                if (x >= w // 2) == (side == 0):
                    hp[x, y] = (0, 0, 0, 0)
            if px[w // 2, y][3] > 128:
                rng = range(w // 2 - 8, w // 2) if side == 0 else range(w // 2, w // 2 + 8)
                for x in rng:
                    if px[x, y][3] > 128:
                        edge = (x >= w // 2 - 2) if side == 0 else (x < w // 2 + 2)
                        hp[x, y] = INK + (255,) if edge else flesh + (255,)
        out.append(half)
    return out


# ------------------------------------------------------------------ dishes
D = 120


def plate(c, y=92):
    c.ell(60, y, 54, 16, (250, 248, 240))
    c.ell(60, y - 2, 40, 10, (228, 226, 216), None)


def kazoka():
    c = HD(D)
    plate(c)
    for i, col in enumerate(((244, 230, 180), (236, 170, 160), (240, 160, 70), (184, 40, 96))):
        c.rrect(22 + i * 2, 76 - i * 12, 76 - i * 4, 14, 5, col, INK, 2)
    c.rrect(26, 32, 68, 12, 6, (250, 246, 236), INK, 2)                 # mayonnaise coat
    c.line([(46, 30), (52, 22), (58, 30)], (74, 150, 84), 3)            # dill on top, of course
    return c.done()


def burka(fill, bits):
    c = HD(D)
    c.rrect(30, 28, 60, 80, 10, (214, 234, 230))
    c.rrect(34, 44, 52, 60, 7, fill, None)
    rnd = random.Random(sum(fill))
    for _ in range(14):
        x, y = rnd.uniform(38, 82), rnd.uniform(50, 98)
        c.line([(x, y), (x + rnd.uniform(-8, 8), y + rnd.uniform(-5, 5))], bits, 3)
    c.rrect(28, 18, 64, 14, 4, P["amber"], INK, 2.5)
    c.line([(40, 40), (40, 96)], (255, 255, 255), 3)
    c.rrect(30, 28, 60, 80, 10, None, INK, 3)
    return c.done()


def maizes_zupa():
    c = HD(D)
    c.poly([(12, 62), (108, 62), (94, 102), (26, 102)], P["plaster"])
    c.ell(60, 62, 48, 13, (84, 46, 30))
    c.ell(54, 60, 18, 6, (250, 246, 236), None)                         # cream
    c.ell(74, 64, 3, 2, P["amber"], None)
    c.line([(20, 76), (100, 76)], P["tram"], 3)
    return c.done()


def arbuza_skeles():
    c = HD(D)
    plate(c)
    for x, r in ((34, -12), (60, 0), (86, 12)):
        pts = [(x - 20, 86), (x + 20, 86), (x + r * 0.4, 36)]
        c.poly(pts, (226, 60, 70))
        c.line([(x - 20, 86), (x + 20, 86)], (44, 110, 70), 5)
        for sx, sy in ((x - 4, 70), (x + 6, 62), (x, 54)):
            c.ell(sx, sy, 1.8, 2.6, INK, None)
    return c.done()


# ------------------------------------------------------------------ small HD bits
def dilles_zars():
    c = HD(40)
    g = (74, 150, 84)
    c.line([(20, 36), (20, 12)], dark(g, 0.2), 2)
    for a in (-0.9, -0.45, 0, 0.45, 0.9):
        c.line([(20, 16), (20 + 13 * math.sin(a), 16 - 13 * math.cos(a))], g, 1.6)
    for k in (22, 28):
        c.line([(12, k - 4), (20, k), (28, k - 4)], lite(g, 0.2), 1.4)
    return c.done()


def sirds():
    c = HD(48)
    pts = [(24, 42), (6, 22), (8, 10), (18, 8), (24, 16), (30, 8), (40, 10), (42, 22)]
    c.poly(pts, (236, 90, 120), INK, 2.5)
    c.arc(16, 17, 6, 6, 180, 270, (255, 220, 228), 2)
    return c.done()


def cimds():
    """The hand cursor: a knitted mitten with a Latvian pattern."""
    c = HD(96)
    wool = P["plaster"]
    c.rrect(26, 14, 44, 62, 20, wool)
    c.poly(blob(22, 52, 12, 16, n=20, rot=0.5), wool)
    c.rrect(28, 66, 40, 20, 4, P["carmine"], INK, 3)
    for y in (72, 80):
        c.line([(32, y), (64, y)], P["plaster"], 1.5)
    for x in (38, 48, 58):                                             # a row of diamonds
        c.poly([(x, 36), (x + 5, 42), (x, 48), (x - 5, 42)], P["carmine"], None)
    c.line([(32, 54), (64, 54)], P["tram"], 2)
    c.line([(32, 30), (64, 30)], P["tram"], 2)
    return c.done()


def zvaigzne():
    c = HD(64)
    pts = [(32, 2), (38, 26), (62, 32), (38, 38), (32, 62), (26, 38), (2, 32), (26, 26)]
    c.poly(pts, (255, 255, 255), P["amber"], 2.5)
    return c.done()


# ------------------------------------------------------------------ 8-bit pieces
class Lo:
    def __init__(self, w, h, bg=None):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0) if bg is None else bg + (255,))
        self.px = self.im.load()

    def r(self, x, y, w, h, c):
        for yy in range(max(0, y), min(self.h, y + h)):
            for xx in range(max(0, x), min(self.w, x + w)):
                self.px[xx, yy] = c + (255,)


def fons():
    """Backdrop: sky, the market pavilions, and the stall awning."""
    c = Lo(320, 180, lite(P["plaster"], 0.2))
    for x in (30, 150, 250):                                           # clouds
        c.r(x, 14 + x % 9, 34, 4, (255, 255, 255))
        c.r(x + 6, 10 + x % 9, 18, 4, (255, 255, 255))
    for i in range(5):                                                 # five hangars, like the real ones
        x0 = -14 + i * 68
        for k in range(14):                                            # stepped arch
            inset = int(30 * (1 - math.sqrt(1 - ((13 - k) / 14) ** 2)))
            c.r(x0 + inset, 30 + k * 2, 62 - 2 * inset, 2, P["concrete"])
        c.r(x0, 58, 62, 62, P["concrete"])
        c.r(x0, 58, 62, 2, dark(P["concrete"], 0.15))
        for k in range(7):                                             # tall windows
            c.r(x0 + 6 + k * 8, 64, 4, 26, P["daugava"])
        c.r(x0 + 24, 96, 14, 24, P["balsam"])
        c.r(x0 + 62, 62, 6, 58, lite(P["concrete"], 0.3))
    c.r(0, 118, 320, 62, P["daugava"])                                 # dark space behind the counter
    return c.im


def lete():
    """Counter front and the floor. Drawn over the flying goods, so they vanish behind it."""
    c = Lo(320, 180)
    for x in range(0, 320, 16):                                        # awning valance along the counter top
        c.r(x, 118, 16, 7, P["carmine"] if (x // 16) % 2 == 0 else P["plaster"])
    c.r(0, 116, 320, 2, P["balsam"])
    c.r(0, 125, 320, 1, P["balsam"])
    c.r(0, 126, 320, 26, P["brick"])
    for x in range(0, 320, 40):
        c.r(x, 126, 1, 26, dark(P["brick"], 0.3))
    c.r(0, 126, 320, 2, lite(P["brick"], 0.25))
    c.r(0, 150, 320, 2, P["balsam"])
    c.r(0, 152, 320, 28, dark(P["concrete"], 0.25))                    # floor
    for x in range(0, 320, 32):
        c.r(x, 152, 1, 28, dark(P["concrete"], 0.45))
    c.r(0, 165, 320, 1, dark(P["concrete"], 0.45))
    for fx in (135, 185):                                              # painted foot marks
        c.r(fx - 6, 160, 12, 14, P["amber"])
        c.r(fx - 4, 162, 8, 10, dark(P["concrete"], 0.25))
        c.r(fx - 2, 164, 4, 6, P["amber"])
    c.r(232, 129, 80, 20, P["balsam"])                                 # the bill board
    c.r(233, 130, 78, 18, P["plaster"])
    return c.im


def tante(throw=False, pose=None, blink=False):
    """The market tante, 48 x 64. pose: idle, throw, windup (arm cocked low before a
    throw), talk (mouth open), clap (hands together, pleased), scold (finger up)."""
    pose = pose or ("throw" if throw else "idle")
    c = Lo(48, 64)
    skin, scarf, dress, apron = (236, 190, 160), P["carmine"], P["verdigris"], P["plaster"]
    c.r(12, 30, 24, 34, dress)                                         # body
    c.r(16, 34, 16, 30, apron)
    c.r(16, 34, 16, 1, P["balsam"])
    c.r(20, 40, 8, 6, lite(P["tram"], 0.3))                            # apron pocket
    c.r(14, 6, 20, 10, scarf)                                          # headscarf
    c.r(12, 10, 24, 16, scarf)
    for x, y in ((16, 8), (24, 7), (30, 9), (14, 14), (33, 15)):
        c.r(x, y, 1, 1, P["plaster"])
    c.r(16, 12, 16, 14, skin)                                          # face
    if blink:
        c.r(19, 17, 3, 1, P["balsam"])
        c.r(26, 17, 3, 1, P["balsam"])
    elif pose == "windup":                                             # eyes narrowed on the target
        c.r(19, 17, 3, 1, P["balsam"])
        c.r(26, 16, 3, 2, P["balsam"])
    else:
        c.r(19, 16, 3, 2, P["balsam"])
        c.r(26, 16, 3, 2, P["balsam"])
    if pose == "clap":                                                 # brows up, pleased
        c.r(18, 13, 5, 1, P["balsam"])
        c.r(25, 13, 5, 1, P["balsam"])
    elif pose == "scold":                                              # brows down to the nose
        c.r(18, 14, 2, 1, P["balsam"])
        c.r(20, 15, 3, 1, P["balsam"])
        c.r(25, 15, 3, 1, P["balsam"])
        c.r(28, 14, 2, 1, P["balsam"])
    else:
        c.r(18, 14, 5, 1, P["balsam"])                                 # stern brows
        c.r(25, 14, 5, 1, P["balsam"])
    c.r(17, 19, 3, 2, (232, 140, 130))                                 # rosy cheeks
    c.r(28, 19, 3, 2, (232, 140, 130))
    if pose in ("throw", "talk", "scold"):
        c.r(21, 21, 6, 3, P["balsam"])                                 # shouting
        c.r(22, 22, 4, 1, P["carmine"])
    elif pose == "clap":
        c.r(20, 21, 8, 1, P["balsam"])                                 # a broad smile
        c.r(21, 22, 6, 1, P["balsam"])
        c.r(22, 22, 4, 1, (250, 250, 240))
    else:
        c.r(21, 22, 6, 1, P["balsam"])
    c.r(20, 26, 8, 6, scarf)                                           # knot under the chin
    if pose == "clap":                                                 # both hands meet at the chest
        c.r(10, 32, 5, 8, dress)
        c.r(13, 37, 9, 4, dress)
        c.r(33, 32, 5, 8, dress)
        c.r(26, 37, 9, 4, dress)
        c.r(21, 33, 6, 6, skin)
        c.r(24, 33, 1, 6, dark(skin, 0.25))
        return c.im
    c.r(8, 32, 5, 14, dress)                                           # left arm, on the hip
    c.r(8, 46, 5, 4, skin)
    if pose == "throw":
        c.r(35, 18, 5, 16, dress)                                      # right arm flung up
        c.r(36, 12, 5, 7, skin)
    elif pose == "windup":
        c.r(35, 32, 6, 10, dress)                                      # arm cocked back and low
        c.r(38, 40, 6, 8, dress)
        c.r(40, 47, 5, 4, skin)
    elif pose == "scold":
        c.r(35, 22, 5, 12, dress)                                      # forearm up, finger raised
        c.r(36, 17, 4, 6, skin)
        c.r(37, 12, 2, 5, skin)
    else:
        c.r(35, 32, 5, 14, dress)
        c.r(35, 46, 5, 4, skin)
    return c.im


def svari():
    c = Lo(40, 32)
    c.r(4, 26, 32, 6, P["tram"])
    c.r(4, 26, 32, 1, lite(P["tram"], 0.4))
    c.r(16, 10, 8, 16, P["tram"])
    c.r(8, 0, 24, 16, P["plaster"])
    c.r(8, 0, 24, 1, P["balsam"])
    c.r(8, 15, 24, 1, P["balsam"])
    c.r(8, 0, 1, 16, P["balsam"])
    c.r(31, 0, 1, 16, P["balsam"])
    for x in range(11, 30, 3):
        c.r(x, 2, 1, 2, P["balsam"])
    c.r(19, 4, 2, 9, P["carmine"])                                     # needle
    c.r(0, 22, 40, 2, P["concrete"])                                   # pan
    c.r(2, 24, 36, 2, dark(P["concrete"], 0.3))
    return c.im


def kaste(full):
    c = Lo(14, 12)
    col = P["amber"] if full else dark(P["concrete"], 0.4)
    c.r(0, 0, 14, 12, P["balsam"])
    c.r(1, 1, 12, 10, col)
    c.r(1, 4, 12, 1, dark(col, 0.35))
    c.r(1, 8, 12, 1, dark(col, 0.35))
    c.r(4, 1, 1, 10, dark(col, 0.35))
    c.r(9, 1, 1, 10, dark(col, 0.35))
    if not full:
        for i in range(8):
            c.r(3 + i, 2 + i, 1, 1, P["carmine"])
            c.r(10 - i, 2 + i, 1, 1, P["carmine"])
    return c.im


def main():
    hd, lo = os.path.join(OUT, "hd"), os.path.join(OUT, "lo")
    os.makedirs(hd, exist_ok=True)
    os.makedirs(lo, exist_ok=True)
    goods = dict(silke=silke, maize=maize, kaposts=kaposts, biete=biete, gurkis=gurkis, dilles=dilles,
                 arbuzs=arbuzs, kartupelis=kartupelis, banans=banans)
    for name, fn in goods.items():
        if name in PHOTOS:
            ref, box, fit, opts = PHOTOS[name]
            im = ps.from_photo(ref, box, canvas=(S, S), fit=fit, **opts)
        else:
            im = ps.pixelate(fn())
        im.save(os.path.join(hd, name + ".png"))
        a, b = halves(im, FLESH[name])
        a.save(os.path.join(hd, name + "_a.png"))
        b.save(os.path.join(hd, name + "_b.png"))
    ps.pixelate(bumba()).save(os.path.join(hd, "bumba.png"))
    ps.pixelate(kazoka()).save(os.path.join(hd, "silke_kazoka.png"))
    ps.pixelate(burka((226, 226, 170), (250, 250, 220))).save(os.path.join(hd, "skabeti_kaposti.png"))
    ps.pixelate(burka((150, 190, 130), (62, 132, 96))).save(os.path.join(hd, "mazsaliti_gurki.png"))
    ps.pixelate(maizes_zupa()).save(os.path.join(hd, "maizes_zupa.png"))
    ps.pixelate(arbuza_skeles()).save(os.path.join(hd, "arbuza_skeles.png"))
    ps.pixelate(dilles_zars()).save(os.path.join(hd, "dilles_zars.png"))
    ps.pixelate(sirds()).save(os.path.join(hd, "sirds.png"))
    ps.pixelate(cimds()).save(os.path.join(hd, "cimds.png"))
    ps.pixelate(zvaigzne()).save(os.path.join(hd, "zvaigzne.png"))
    fons().save(os.path.join(lo, "fons.png"))
    counter = lete()
    counter.save(os.path.join(lo, "lete.png"))
    # the same counter at 4 pixels per unit: drawn on the sprite layer so flying goods pass behind it
    counter.resize((1280, 720), Image.NEAREST).save(os.path.join(hd, "lete_hd.png"))
    tante(False).save(os.path.join(lo, "tante.png"))
    tante(True).save(os.path.join(lo, "tante_met.png"))
    for name, pose, blink in (("tante_mirkt", "idle", True), ("tante_vezas", "windup", False),
                              ("tante_runa", "talk", False), ("tante_plauksti", "clap", False),
                              ("tante_bar", "scold", False)):
        tante(pose=pose, blink=blink).save(os.path.join(lo, name + ".png"))
    svari().save(os.path.join(lo, "svari.png"))
    kaste(True).save(os.path.join(lo, "kaste.png"))
    kaste(False).save(os.path.join(lo, "kaste_tuksa.png"))
    print("assets written to", OUT)


if __name__ == "__main__":
    main()
