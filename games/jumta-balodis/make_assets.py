"""Draws every high-definition sprite of Jumta balodis into assets/.

Run:  python make_assets.py
Sprites are authored at 4 pixels per low-res unit, as the engine expects.
Shapes are drawn at twice that and scaled down so the edges are smooth.
"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).parent / "assets"
K = 8                     # drawing pixels per lo unit (saved at 4)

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
GREY_D = (96, 94, 96)
GREY_L = (190, 188, 180)
FUR = (122, 62, 40)
FUR_D = (92, 44, 30)
PURPLE = (110, 70, 120)
SKIN = (232, 190, 160)
LW = 4                    # outline width in drawing pixels


class C:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * K, h * K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def s(self, pts):
        return [(x * K, y * K) for x, y in pts]

    def poly(self, pts, fill, outline=BALSAM):
        self.d.polygon(self.s(pts), fill=fill)
        if outline:
            p = self.s(pts)
            self.d.line(p + [p[0]], fill=outline, width=LW, joint="curve")

    def ell(self, x0, y0, x1, y1, fill, outline=BALSAM):
        self.d.ellipse([x0 * K, y0 * K, x1 * K, y1 * K], fill=fill,
                       outline=outline, width=LW if outline else 0)

    def rect(self, x0, y0, x1, y1, fill, outline=BALSAM, r=0):
        self.d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=r * K, fill=fill,
                                 outline=outline, width=LW if outline else 0)

    def line(self, pts, fill=BALSAM, w=LW):
        self.d.line(self.s(pts), fill=fill, width=w, joint="curve")

    def save(self, name):
        OUT.mkdir(exist_ok=True)
        self.im.resize((self.w * 4, self.h * 4), Image.LANCZOS).save(OUT / name)


# ---- the pigeon: 32 x 28 lo units, body centre at (15, 16) -----------------
def pigeon(wing, name, dazed=False):
    c = C(32, 28)
    c.poly([(8, 14), (1, 11), (0, 15), (2, 17), (7, 19)], GREY_D)                 # tail
    c.line([(13, 22), (12, 26)], BRICK, 5); c.line([(17, 22), (17, 26)], BRICK, 5)  # legs
    c.line([(10.5, 26), (13.5, 26)], BRICK, 5); c.line([(15.5, 26), (18.5, 26)], BRICK, 5)
    c.ell(5, 9, 25, 23, GREY_L)                                                   # body
    c.d.chord([5 * K, 9 * K, 25 * K, 23 * K], 20, 160, fill=PLASTER)              # pale belly
    c.ell(5, 9, 25, 23, None)
    c.poly([(19, 10), (25, 8), (26, 15), (21, 17)], VERDIGRIS)                    # neck sheen
    c.poly([(21, 13), (26, 12), (25, 17), (21, 17)], PURPLE)
    c.ell(19, 3, 28, 12, GREY_D)                                                  # head
    if dazed:
        c.line([(22.5, 6), (25, 8.5)], BALSAM, 5); c.line([(25, 6), (22.5, 8.5)], BALSAM, 5)
    else:
        c.ell(22.3, 5.4, 25.7, 8.8, AMBER); c.ell(23.4, 6.5, 24.8, 7.9, BALSAM, None)
    c.ell(26.2, 6.6, 28.2, 8.6, PLASTER)                                          # cere
    c.poly([(27.5, 7.6), (31.5, 9), (27.5, 10.2)], AMBER)                         # beak
    if wing == "up":
        c.poly([(9, 14), (11, 1), (17, 0), (21, 4), (20, 15), (13, 17)], CONCRETE)
        for y in (6, 9.5):
            c.line([(10.5, y), (20.5, y + 0.6)], BALSAM, 9)
        for x in (13, 15.5, 18):
            c.line([(x, 1.5), (x + 0.5, 4.5)], GREY_D, 3)
    elif wing == "down":
        c.poly([(9, 13), (20, 12), (21, 20), (16, 27), (10, 27), (8, 20)], CONCRETE)
        for y in (17.5, 21):
            c.line([(8.8, y), (20.4, y - 0.6)], BALSAM, 9)
        for x in (11, 13.5, 16):
            c.line([(x, 23.5), (x + 0.3, 26.3)], GREY_D, 3)
    else:   # glide: wing held flat, seen edge-on and a little from above
        c.poly([(3, 11.5), (22, 10), (24, 13), (20, 15.5), (5, 15)], CONCRETE)
        c.line([(6, 13), (21, 12.3)], BALSAM, 9)
        for x in (5, 8, 11):
            c.line([(x, 11.6), (x - 1.2, 14.6)], GREY_D, 3)
    c.save(name)


def ushanka():
    # drawn over the pigeon's head; same 32x28 canvas so it lines up at the same position
    c = C(32, 28)
    c.rect(18, 0.6, 28.6, 5.6, FUR, r=1.6)                                        # crown
    c.rect(19.4, 2.2, 29.2, 5.8, FUR_D, r=1.2)                                    # folded front flap
    c.rect(17.4, 3.4, 21, 11.4, FUR, r=1.4)                                       # ear flap
    for x, y in [(19.6, 2), (22.5, 1.6), (25.5, 2), (21, 4), (24, 4.2), (27, 4), (18.8, 6.5), (19.4, 9)]:
        c.line([(x, y), (x + 0.5, y + 1)], BRICK, 3)
    c.line([(23, 0.8), (22, -0.4)], PLASTER, 3)
    c.save("cepure.png")


def bread():
    c = C(10, 6)
    c.rect(0.4, 0.6, 9.6, 5.4, (104, 58, 38), r=2.4)
    for x in (2.6, 4.6, 6.6):
        c.line([(x, 1.8), (x + 0.8, 4.2)], (60, 34, 26), 4)
    c.save("maize.png")


def seed():
    c = C(8, 8)
    c.poly([(4, 0.6), (6.6, 3.4), (5.6, 6.8), (4, 7.5), (2.4, 6.8), (1.4, 3.4)], BALSAM)
    c.line([(3.2, 2.6), (2.9, 6)], PLASTER, 4)
    c.line([(4.9, 2.6), (5.2, 6)], PLASTER, 4)
    c.save("seklina.png")


def cat():
    # 20 x 22, sits on a chimney, anchor midbottom; paw reaches up
    for name, paw_up, shut in (("kakis.png", False, False), ("kakis_kepa.png", True, False),
                               ("kakis_mirkt.png", False, True)):
        c = C(20, 22)
        c.line([(14, 20), (18, 19), (18.5, 15)], BALSAM, 12)                     # tail
        c.line([(14, 20), (18, 19), (18.5, 15)], (84, 80, 86), 6)
        c.ell(4, 11, 16, 22.5, (84, 80, 86))                                      # body
        if paw_up:
            c.line([(6, 14), (3.5, 5)], BALSAM, 16); c.line([(6, 14), (3.5, 5)], (84, 80, 86), 10)
            c.ell(1.8, 2.5, 5.4, 6, PLASTER)
            for dx in (-0.8, 0, 0.8):
                c.line([(3.6 + dx, 2.8), (3.6 + dx * 1.6, 1.2)], BALSAM, 2)
        c.poly([(5.5, 7), (6.5, 2.5), (9, 5.5)], (84, 80, 86)); c.poly([(11, 5.5), (13.5, 2.5), (14.5, 7)], (84, 80, 86))
        c.ell(5, 4.5, 15, 13, (84, 80, 86))                                       # head
        if shut:                                                                  # a slow cat blink
            c.line([(6.6, 8.6), (9, 8.8)], BALSAM, 3); c.line([(11, 8.8), (13.4, 8.6)], BALSAM, 3)
        else:
            c.ell(6.6, 7, 9, 9.6, AMBER); c.ell(11, 7, 13.4, 9.6, AMBER)
            c.rect(7.5, 7.2, 8.1, 9.4, BALSAM, None); c.rect(11.9, 7.2, 12.5, 9.4, BALSAM, None)
        c.poly([(9.4, 10), (10.6, 10), (10, 10.9)], CARMINE, None)
        c.line([(4.5, 10.5), (1.5, 10)], PLASTER, 2); c.line([(15.5, 10.5), (18.5, 10)], PLASTER, 2)
        c.ell(7.5, 15, 12.5, 21.5, PLASTER, None)                                 # bib
        c.save(name)


def gull():
    # 26 x 16, flies left
    for name, up in (("kaija1.png", True), ("kaija2.png", False)):
        c = C(26, 16)
        c.poly([(20, 8), (25.5, 6.5), (25.5, 10)], GREY_L)                        # tail
        c.ell(6, 6, 22, 12.5, WHITE)                                              # body
        c.ell(3, 4.5, 10, 10.5, WHITE)                                            # head
        c.poly([(3.6, 7), (0, 8.4), (3.8, 9.2)], AMBER)                           # beak
        c.line([(1.2, 8.6), (2.6, 8.9)], CARMINE, 3)
        c.ell(5.2, 6.2, 6.8, 7.8, BALSAM, None)
        c.line([(4.4, 5.6), (7.4, 6.2)], BALSAM, 3)                               # angry brow
        if up:
            c.poly([(10, 7.5), (13, 0.5), (19, 1.5), (19, 8)], GREY_L)
            c.poly([(13, 0.5), (15.5, 0.9), (14.8, 3), (12.4, 2.4)], BALSAM, None)
        else:
            c.poly([(10, 8.5), (19, 8), (18, 15), (13, 15.5)], GREY_L)
            c.poly([(13, 15.5), (15.4, 15.2), (15, 13), (12.6, 13.4)], BALSAM, None)
        c.save(name)


def sweep():
    # 14 x 22, stands on a chimney, anchor midbottom. Also a blink and a frame
    # where he lifts his top hat to a pigeon that touched his buttons.
    for name, shut, hat_up in (("slaukis.png", False, False), ("slaukis_mirkt.png", True, False),
                               ("slaukis_sveic.png", False, True)):
        c = C(14, 22)
        c.line([(11.5, 1), (11.5, 16)], BALSAM, 4)                                # brush pole
        for a in range(-3, 4):
            c.line([(11.5, 2.5), (11.5 + a * 0.8, 0.2)], BALSAM, 3)
        c.rect(3.5, 9, 9.5, 17.5, BALSAM, r=1)                                    # coat
        c.rect(4, 17, 6.2, 21.6, BALSAM, None); c.rect(6.8, 17, 9, 21.6, BALSAM, None)
        for y in (10.6, 12.6, 14.6):
            c.ell(6, y, 7, y + 1, AMBER, None)                                    # lucky buttons
        c.line([(9, 10.5), (11.5, 12)], BALSAM, 9)
        c.ell(3.8, 4.4, 9.2, 9.6, SKIN)
        if shut:
            c.line([(5, 6.8), (5.9, 6.8)], BALSAM, 3); c.line([(7.2, 6.8), (8.1, 6.8)], BALSAM, 3)
        else:
            c.ell(5, 6.2, 5.9, 7.1, BALSAM, None); c.ell(7.2, 6.2, 8.1, 7.1, BALSAM, None)
        if hat_up:                                                                # a big grin
            c.d.arc([4.8 * K, 6.2 * K, 8.4 * K, 8.9 * K], 15, 165, fill=BALSAM, width=5)
        else:
            c.d.arc([5 * K, 6.4 * K, 8.2 * K, 8.8 * K], 20, 160, fill=BALSAM, width=3)
        c.ell(4.4, 7.4, 5.4, 8.2, (150, 140, 135), None)                          # soot
        if hat_up:                                                                # the hat lifted in his free hand
            c.line([(3.8, 11), (1.6, 6.5)], BALSAM, 8)
            c.rect(0.4, 0.4, 4.6, 3.8, BALSAM, r=0.3); c.rect(-0.6, 3.4, 5.6, 4.6, BALSAM, r=0.4)
            c.line([(4.4, 4.6), (8.6, 4.5)], BALSAM, 4)                           # hat hair
        else:
            c.rect(4, 0.6, 9, 4.6, BALSAM, r=0.3); c.rect(2.6, 4, 10.4, 5.2, BALSAM, r=0.4)  # top hat
        c.save(name)


def rooster():
    # 22 x 22, golden weather cock facing left, anchor midbottom on the spire tip
    c = C(22, 22)
    c.line([(11, 14), (11, 22)], AMBER, 5)
    c.ell(9.4, 16.5, 12.6, 19.5, AMBER)
    c.poly([(13, 12), (20, 3), (21, 9), (18, 9), (20, 13), (15, 14)], AMBER)      # tail
    c.ell(5, 7.5, 16, 15, AMBER)                                                  # body
    c.ell(2.6, 3, 8.6, 9.4, AMBER)                                                # head
    c.poly([(3.4, 3.6), (4, 0.6), (5.2, 2.6), (6.2, 0.4), (7, 2.8), (8.2, 1.4), (8, 4.4)], CARMINE)
    c.poly([(2.8, 5.6), (0, 6.6), (2.8, 7.4)], BRICK)
    c.ell(4.2, 4.8, 5.4, 6, BALSAM, None)
    c.poly([(3.6, 8.6), (4.6, 11), (5.6, 8.8)], CARMINE)
    c.line([(18.5, 1.5), (18.5, 4.5)], WHITE, 3); c.line([(17, 3), (20, 3)], WHITE, 3)   # glint
    c.save("gailis.png")


def laundry():
    # hangs from a wire, anchor midtop. Each 22 wide.
    c = C(22, 18)                                                                 # 0: enormous underpants
    c.poly([(1, 1), (21, 1), (21, 8), (17, 16.5), (12.5, 16.5), (11, 9), (9.5, 16.5), (5, 16.5), (1, 8)], PLASTER)
    for x, y in [(5, 5), (10, 4), (16, 5.5), (6.5, 11), (15.5, 11.5)]:
        c.poly([(x, y + 0.8), (x + 0.9, y - 0.4), (x + 1.8, y + 0.8), (x + 0.9, y + 2.2)], CARMINE, None)
    c.rect(1, 1, 21, 2.8, VERDIGRIS)
    c.save("vela0.png")
    c = C(22, 18)                                                                 # 1: striped sailor shirt
    c.poly([(5, 1), (17, 1), (21.5, 6), (19, 8.5), (17, 7), (17, 16), (5, 16), (5, 7), (3, 8.5), (0.5, 6)], PLASTER)
    for y in (4, 7, 10, 13):
        c.line([(5.2, y), (16.8, y)], DAUGAVA, 7)
    c.poly([(5, 1), (17, 1), (21.5, 6), (19, 8.5), (17, 7), (17, 16), (5, 16), (5, 7), (3, 8.5), (0.5, 6)], None)
    c.save("vela1.png")
    c = C(22, 18)                                                                 # 2: long johns
    c.poly([(4, 1), (18, 1), (18.5, 17), (13, 17), (11, 7), (9, 17), (3.5, 17)], (214, 120, 110))
    c.line([(11, 1.5), (11, 6)], BALSAM, 3)
    for y in (2.4, 4.2):
        c.ell(11.6, y, 12.6, y + 1, PLASTER, None)
    c.rect(3.5, 15.2, 9, 17, CARMINE); c.rect(13, 15.2, 18.5, 17, CARMINE)
    c.save("vela2.png")
    c = C(22, 18)                                                                 # 3: two socks, one with a hole
    for x0, col in ((2, AMBER), (12, TRAM)):
        c.poly([(x0 + 1, 1), (x0 + 6, 1), (x0 + 6, 9), (x0 + 9, 12.5), (x0 + 7, 15.5), (x0 + 1, 12)], col)
        c.line([(x0 + 1.2, 3), (x0 + 5.8, 3)], PLASTER, 6)
    c.ell(16.5, 9.5, 19, 12, BALSAM, None)
    c.save("vela3.png")
    c = C(3, 4)                                                                   # clothes peg
    c.rect(0.6, 0.2, 2.4, 3.8, AMBER, r=0.4)
    c.save("knagis.png")


def zhiguli():
    # 40 x 18, a boxy little sedan, anchor midbottom
    for name, dirty in (("zigulis.png", False), ("zigulis_netirs.png", True)):
        c = C(40, 18)
        body = (214, 198, 96)                                                     # that yellow
        c.poly([(9, 8), (12.5, 1.5), (27, 1.5), (31.5, 8)], body)                 # cabin
        c.poly([(11.6, 7.2), (13.6, 3), (19, 3), (19, 7.2)], TRAM, None)
        c.poly([(20.4, 3), (26, 3), (29, 7.2), (20.4, 7.2)], TRAM, None)
        c.line([(13.5, 6.6), (15.5, 3.6)], WHITE, 3)
        c.rect(1.5, 7.5, 38.5, 14, body, r=1.2)                                   # body
        c.rect(0.6, 12, 4, 13.6, CONCRETE); c.rect(36, 12, 39.4, 13.6, CONCRETE)  # bumpers
        c.rect(36.6, 9, 38.4, 11, PLASTER); c.rect(1.6, 9, 3, 11, CARMINE)
        c.line([(19.7, 8), (19.7, 13.6)], BALSAM, 2)
        c.line([(21.5, 9.8), (23.5, 9.8)], BALSAM, 3)
        for x in (9, 30):
            c.ell(x - 3.6, 10.4, x + 3.6, 17.6, BALSAM); c.ell(x - 1.6, 12.4, x + 1.6, 15.6, GREY_L, None)
        if dirty:
            c.poly([(14, 0.4), (20, -0.4), (25, 1), (26.5, 3.4), (23, 5), (24, 8.5), (21, 6), (17, 7), (17.5, 4), (13, 3)], WHITE)
            c.ell(27, 6.5, 29.6, 9, WHITE); c.ell(11, 5.5, 12.8, 7.2, WHITE)
        else:
            for x, y in [(6, 5), (33, 4.5), (35, 1)]:
                c.line([(x, y - 1.4), (x, y + 1.4)], WHITE, 3); c.line([(x - 1.4, y), (x + 1.4, y)], WHITE, 3)
        c.save(name)


def granny():
    # 30 x 28, an open window with granny shaking a carpet out of it; anchor center
    for name, f in (("vecmamina1.png", 0), ("vecmamina2.png", 1), ("vecmamina_dusmas.png", 2)):
        c = C(30, 28)
        c.rect(6, 1, 24, 15, PLASTER); c.rect(7.6, 2.6, 22.4, 13.4, DAUGAVA)       # window
        c.ell(11, 4.6, 19, 13, SKIN)                                              # face
        c.d.pieslice([10 * K, 3 * K, 20 * K, 12 * K], 180, 360, fill=CARMINE, outline=BALSAM, width=LW)  # kerchief
        c.poly([(13.6, 12), (15, 13.8), (16.4, 12)], CARMINE)
        c.ell(12.8, 8, 13.8, 9, BALSAM, None); c.ell(16.2, 8, 17.2, 9, BALSAM, None)
        if f == 2:                                                                # cross: brows down, mouth open
            c.line([(12.2, 6.6), (14.4, 7.8)], BALSAM, 3); c.line([(17.8, 6.6), (15.6, 7.8)], BALSAM, 3)
            c.ell(14.2, 10.2, 15.8, 11.8, BALSAM, None)
        else:
            c.line([(12.2, 7), (14.2, 7.6)], BALSAM, 3); c.line([(17.8, 7), (15.8, 7.6)], BALSAM, 3)
            c.line([(14, 10.8), (16, 10.8)], BALSAM, 3)
        c.rect(5, 13.4, 25, 15.4, CONCRETE)                                       # sill
        if f == 2:                                                                # one hand holds the carpet, one shakes a fist
            c.line([(9, 14), (9, 16)], SKIN, 10)
            c.line([(21, 14), (24, 7)], SKIN, 9); c.ell(22.4, 4.2, 26.2, 8, SKIN)
            c.poly([(6, 15.5), (12, 15.5), (12, 27), (6, 27)], CARMINE)
            c.line([(6.6, 19), (11.4, 19)], AMBER, 6); c.line([(6.6, 23.5), (11.4, 23.5)], AMBER, 6)
            c.save(name)
            continue
        c.line([(9, 14), (9, 16)], SKIN, 10); c.line([(21, 14), (21, 16)], SKIN, 10)
        if f == 0:
            pts = [(6, 15.5), (24, 15.5), (24, 27), (6, 27)]
        else:
            pts = [(6, 15.5), (24, 15.5), (27, 26), (9, 27.4)]
        c.poly(pts, CARMINE)
        (x0, y0), (x1, _), (x2, y2), (x3, y3) = pts
        for t in (0.3, 0.7):
            a = (x0 + (x3 - x0) * t + 2, y0 + (y3 - y0) * t)
            b = (x1 + (x2 - x1) * t - 2, y0 + (y2 - y0) * t)
            c.line([a, b], AMBER, 6)
        c.ell(13 + f * 1.5, 19.5, 17 + f * 1.5, 23.5, AMBER, None)
        c.save(name)


def puffs():
    c = C(26, 20)                                                                 # dust cloud
    for x, y, r in [(7, 12, 6), (14, 8, 7), (20, 12, 5.5), (12, 14, 5), (18, 6, 4)]:
        c.ell(x - r, y - r, x + r, y + r, (201, 190, 168), None)
    for x, y, r in [(8, 11, 3), (15, 7, 3.5), (19, 12, 2.5)]:
        c.ell(x - r, y - r, x + r, y + r, PLASTER, None)
    c.save("putekli.png")
    c = C(8, 4)                                                                   # feather
    c.poly([(0.3, 2), (3, 0.4), (7.6, 1.6), (3.4, 3.6)], GREY_L)
    c.line([(0.6, 2), (7, 1.8)], GREY_D, 2)
    c.save("spalva.png")
    c = C(5, 6)                                                                   # the present
    c.ell(0.6, 1.4, 4.4, 5.6, WHITE)
    c.ell(1.6, 0.3, 3.4, 2.4, WHITE, None)
    c.save("davana.png")
    c = C(9, 9)                                                                   # luck: four-leaf clover
    for x, y in [(2.8, 2.8), (6.2, 2.8), (2.8, 6.2), (6.2, 6.2)]:
        c.ell(x - 2.2, y - 2.2, x + 2.2, y + 2.2, VERDIGRIS)
    c.ell(3.6, 3.6, 5.4, 5.4, (60, 120, 100), None)
    c.save("laime.png")
    c = C(7, 7)                                                                   # dazed star
    c.poly([(3.5, 0.2), (4.4, 2.6), (6.8, 2.7), (4.9, 4.2), (5.6, 6.6), (3.5, 5.2), (1.4, 6.6), (2.1, 4.2), (0.2, 2.7), (2.6, 2.6)], AMBER)
    c.save("zvaigzne.png")


if __name__ == "__main__":
    pigeon("up", "balodis_augsa.png")
    pigeon("down", "balodis_leja.png")
    pigeon("glide", "balodis_plane.png")
    pigeon("down", "balodis_apdullis.png", dazed=True)
    ushanka(); bread(); seed(); cat(); gull(); sweep(); rooster()
    laundry(); zhiguli(); granny(); puffs()
    print("sprites written to", OUT)
