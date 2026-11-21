"""Draws Baravika's high-definition sprites. Usage: python3 make_assets.py [OUTDIR]
Sprites are authored at 4 pixels per backdrop unit and drawn at twice that, then
smoothed down. Colours come from the shared 90s Riga palette."""
import math
import os
import sys
from PIL import Image, ImageDraw

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
SS = 2
P = dict(
    balsam=(30, 26, 28), daugava=(36, 54, 79), tram=(63, 111, 168),
    carmine=(158, 43, 53), brick=(200, 85, 61), amber=(226, 163, 58),
    verdigris=(95, 168, 143), concrete=(142, 140, 132), plaster=(239, 230, 207),
)
INK = (24, 18, 24)


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def lite(c, f=0.35):
    return mix(c, (255, 250, 235), f)


def dark(c, f=0.35):
    return mix(c, (20, 14, 22), f)


class Sp:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def _s(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, pts, fill, ow=5):
        self.d.polygon(self._s(pts), fill=fill)
        if ow:
            self.d.line(self._s(pts + [pts[0]]), fill=INK, width=ow * SS, joint="curve")

    def ell(self, box, fill, ow=5):
        x0, y0, x1, y1 = [v * SS for v in box]
        self.d.ellipse((x0, y0, x1, y1), fill=fill, outline=INK if ow else None, width=ow * SS)

    def chord(self, box, a0, a1, fill, ow=5):
        x0, y0, x1, y1 = [v * SS for v in box]
        self.d.chord((x0, y0, x1, y1), a0, a1, fill=fill, outline=INK if ow else None, width=ow * SS)

    def arc(self, box, a0, a1, color, w=5):
        x0, y0, x1, y1 = [v * SS for v in box]
        self.d.arc((x0, y0, x1, y1), a0, a1, fill=color, width=w * SS)

    def line(self, pts, color, w=4):
        self.d.line(self._s(pts), fill=color, width=w * SS, joint="curve")

    def rect(self, box, fill, ow=5, r=0):
        x0, y0, x1, y1 = [v * SS for v in box]
        self.d.rounded_rectangle((x0, y0, x1, y1), radius=r * SS, fill=fill,
                                 outline=INK if ow else None, width=ow * SS)

    def paste(self, other, x, y, scale=1.0):
        im = other.im
        if scale != 1.0:
            im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
        self.im.alpha_composite(im, (int(x * SS), int(y * SS)))

    def save(self, name):
        im = self.im.resize((self.w, self.h), Image.LANCZOS)
        im.save(os.path.join(OUT, name + ".png"))


def bolete(worm=False):
    s = Sp(400, 400)
    cream, brown = P["plaster"], (128, 58, 44)
    # stem: fat and barrel shaped
    s.poly([(150, 190), (250, 190), (278, 300), (270, 372), (236, 392), (164, 392), (130, 372),
            (122, 300)], cream)
    s.poly([(236, 196), (250, 196), (274, 300), (266, 368), (238, 386), (246, 300)], dark(cream, 0.18), ow=0)
    for r in range(7):
        for q in range(4):
            x, y = 150 + q * 24 + (r % 2) * 12, 220 + r * 22
            s.line([(x, y), (x + 9, y + 9)], dark(cream, 0.3), 2)
    s.line([(146, 230), (140, 340)], (255, 255, 250), 5)
    # pores under the cap
    s.rect((22, 176, 378, 216), (232, 200, 140), r=20)
    for q in range(22):
        s.ell((40 + q * 15, 193, 45 + q * 15, 198), dark((232, 200, 140), 0.3), ow=0)
    # cap
    s.chord((18, 20, 382, 360), 180, 360, brown)
    s.chord((60, 34, 382, 360), 285, 360, dark(brown, 0.25), ow=0)
    s.chord((18, 20, 382, 360), 180, 360, None)
    s.arc((40, 40, 300, 330), 190, 250, lite(brown, 0.45), 7)
    s.ell((92, 72, 128, 92), lite(brown, 0.5), ow=0)
    s.ell((236, 56, 248, 66), dark(brown, 0.4), ow=0)
    if worm:
        pink = (236, 150, 140)
        s.ell((270, 108, 300, 128), dark(brown, 0.6), ow=0)
        pts = [(285, 118), (300, 90), (290, 62), (310, 38), (334, 30)]
        s.line(pts, INK, 22)
        s.line(pts, pink, 13)
        s.ell((318, 12, 358, 48), pink, 5)
        s.ell((328, 22, 336, 30), INK, 0)
        s.ell((342, 22, 350, 30), INK, 0)
        s.arc((328, 26, 350, 42), 20, 160, INK, 3)
        for k in range(1, 4):
            a, b = pts[k - 1], pts[k]
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            s.line([(mx - 6, my), (mx + 6, my)], dark(pink, 0.3), 2)
    return s


def fly_agaric():
    s = Sp(400, 400)
    white, red = (246, 240, 226), P["carmine"]
    s.ell((150, 340, 250, 396), white)                       # bulb
    s.poly([(176, 170), (224, 170), (232, 360), (168, 360)], white)
    s.poly([(212, 176), (224, 176), (230, 356), (214, 356)], dark(white, 0.15), ow=0)
    s.poly([(146, 238), (254, 238), (240, 270), (160, 270)], white)   # ring
    s.line([(160, 254), (240, 254)], dark(white, 0.2), 2)
    s.chord((40, 40, 360, 330), 180, 360, red)
    s.chord((90, 50, 360, 330), 290, 360, dark(red, 0.25), ow=0)
    s.chord((40, 40, 360, 330), 180, 360, None)
    s.rect((40, 176, 360, 194), dark(red, 0.2), r=8)
    for x, y, r in [(110, 110, 16), (170, 70, 13), (236, 96, 18), (290, 140, 13), (150, 150, 11),
                    (210, 150, 10), (84, 156, 9), (262, 62, 8), (322, 164, 8)]:
        s.ell((x - r, y - r, x + r, y + r), white, 3)
    s.arc((58, 58, 300, 300), 195, 240, lite(red, 0.5), 6)
    return s


def chanterelle():
    s = Sp(180, 220)
    am = P["amber"]
    s.poly([(74, 214), (106, 214), (150, 70), (30, 70)], am)
    for q in range(7):
        x = 44 + q * 15
        s.line([(x, 78), (78 + (q - 3) * 4, 206)], dark(am, 0.3), 2)
    s.poly([(110, 210), (106, 214), (150, 70), (134, 70)], dark(am, 0.2), ow=0)
    s.ell((6, 30, 174, 104), lite(am, 0.15))
    s.ell((40, 50, 140, 88), dark(am, 0.22), ow=0)
    s.arc((20, 36, 120, 96), 180, 260, lite(am, 0.6), 5)
    return s


def chanterelles():
    s = Sp(400, 300)
    one = chanterelle()
    s.paste(one, 20, 110, 0.82)
    s.paste(one, 236, 122, 0.78)
    s.paste(one, 110, 78, 1.0)
    return s


def face():
    """Laid over a mushroom while the fly agaric is at work."""
    s = Sp(400, 400)
    for x in (168, 232):
        s.ell((x - 20, 232, x + 20, 272), (255, 255, 255), 4)
        s.ell((x - 6, 248, x + 8, 262), INK, 0)
    s.arc((160, 262, 240, 330), 20, 160, INK, 6)
    s.ell((184, 302, 216, 326), P["carmine"], 3)
    return s


def boot():
    s = Sp(240, 280)
    g = dark(P["verdigris"], 0.45)
    s.poly([(60, 20), (150, 20), (150, 170), (220, 200), (226, 250), (60, 250)], g)
    s.rect((50, 244, 232, 270), dark(g, 0.4), r=8)
    s.rect((54, 14, 156, 44), lite(g, 0.15), r=6)
    s.line([(76, 60), (76, 200)], lite(g, 0.35), 6)
    for q in range(5):
        s.line([(74 + q * 32, 262), (74 + q * 32, 270)], INK, 3)
    return s


def cassette():
    s = Sp(320, 220)
    s.rect((10, 20, 310, 210), dark(P["concrete"], 0.5), r=14)
    s.rect((34, 40, 286, 150), P["plaster"], 4, r=6)
    s.rect((34, 40, 286, 70), P["carmine"], 4, r=6)
    s.line([(50, 88), (270, 88)], P["tram"], 3)
    s.rect((84, 96, 236, 142), dark(P["concrete"], 0.3), 4, r=20)
    for x in (116, 204):
        s.ell((x - 18, 101, x + 18, 137), P["plaster"], 4)
        s.ell((x - 6, 113, x + 6, 125), INK, 0)
    s.poly([(80, 210), (100, 166), (220, 166), (240, 210)], dark(P["concrete"], 0.2), 4)
    for x in (120, 160, 200):
        s.ell((x - 5, 186, x + 5, 196), INK, 0)
    return s


def coin():
    s = Sp(220, 220)
    c = (176, 120, 74)
    s.ell((14, 14, 206, 206), c, 6)
    s.ell((32, 32, 188, 188), lite(c, 0.25), 3)
    s.line([(134, 64), (92, 64), (88, 104), (120, 100), (136, 116), (132, 148), (108, 158), (86, 148)],
           dark(c, 0.55), 12)
    s.arc((30, 30, 150, 150), 190, 250, (255, 240, 210), 5)
    return s


def basket():
    s = Sp(400, 290)
    wick = (196, 138, 62)
    o = 90
    s.arc((60, 8, 340, 250), 180, 360, INK, 24)
    s.arc((60, 8, 340, 250), 180, 360, dark(wick, 0.2), 13)
    s.poly([(30, 60 + o), (370, 60 + o), (330, 190 + o), (70, 190 + o)], wick)
    for r in range(5):
        y = 78 + r * 24 + o
        inset = 6 + r * 8
        s.line([(34 + inset, y), (366 - inset, y)], dark(wick, 0.3), 3)
        for q in range(12):
            x = 52 + q * 27 + (r % 2) * 13
            if 40 + inset < x < 360 - inset:
                s.line([(x, y - 10), (x, y + 10)], dark(wick, 0.4), 3)
    s.rect((18, 44 + o, 382, 74 + o), lite(wick, 0.2), r=14)
    for q in range(14):
        s.line([(34 + q * 25, 50 + o), (46 + q * 25, 68 + o)], dark(wick, 0.3), 3)
    return s


def granny(face="open"):
    """Omīte. face: "open" (stern, watching), "blink" (eyes shut a moment),
    "glee" (got your mushroom: brows up, eyes squeezed, a smile)."""
    s = Sp(300, 440)
    coat, scarf, skin = P["tram"], P["carmine"], (232, 190, 160)
    # boots and legs
    s.rect((96, 380, 146, 432), dark(P["balsam"], 0.0), r=10)
    s.rect((158, 380, 214, 432), dark(P["balsam"], 0.0), r=10)
    # coat
    s.poly([(96, 150), (204, 150), (236, 392), (64, 392)], coat)
    s.poly([(180, 156), (204, 156), (232, 388), (196, 388)], dark(coat, 0.25), ow=0)
    s.line([(150, 160), (150, 388)], dark(coat, 0.4), 3)
    for y in (200, 250, 300, 350):
        s.ell((142, y - 7, 158, y + 9), P["amber"], 3)
    # arm reaching forward with a basket
    s.poly([(110, 170), (140, 176), (86, 282), (58, 268)], dark(coat, 0.12))
    s.ell((48, 262, 86, 296), skin, 4)
    s.arc((4, 250, 124, 370), 180, 360, INK, 14)
    s.arc((4, 250, 124, 370), 180, 360, (150, 100, 50), 7)
    for x, c in [(34, (128, 58, 44)), (64, P["amber"]), (92, (128, 58, 44))]:
        s.chord((x - 20, 286, x + 20, 336), 180, 360, c, 4)
    s.poly([(6, 310), (122, 310), (106, 376), (22, 376)], (196, 138, 62))
    for r in range(3):
        s.line([(14 + r * 5, 326 + r * 16), (114 - r * 5, 326 + r * 16)], dark((196, 138, 62), 0.35), 3)
    # head, scarf, glasses
    s.ell((92, 42, 208, 160), scarf)
    s.ell((104, 70, 190, 156), skin, 4)
    s.poly([(120, 150), (180, 150), (166, 188), (150, 168), (134, 188)], scarf, 4)
    for q in range(4):
        s.ell((106 + q * 26, 50 + (q % 2) * 10, 116 + q * 26, 60 + (q % 2) * 10), P["plaster"], 0)
    for x in (128, 166):
        s.ell((x - 15, 96, x + 15, 126), (240, 244, 240), 4)
        if face == "open":
            s.ell((x - 5, 108, x + 3, 116), INK, 0)
        elif face == "blink":
            s.line([(x - 9, 113), (x + 8, 113)], INK, 4)
        else:                                        # squeezed shut with glee: ^ ^
            s.line([(x - 9, 116), (x - 1, 107), (x + 8, 116)], INK, 4)
    s.line([(143, 110), (151, 110)], INK, 4)
    if face == "glee":
        s.line([(108, 84), (140, 80)], INK, 4)      # brows up
        s.line([(154, 80), (186, 84)], INK, 4)
        s.ell((138, 120, 154, 134), dark(skin, 0.12), 3)
        s.chord((132, 124, 162, 146), 0, 180, dark(skin, 0.55), 3)    # a grin
    else:
        s.line([(108, 92), (140, 86)], INK, 4)      # stern brows
        s.line([(154, 86), (186, 92)], INK, 4)
        s.line([(134, 140), (160, 138)], dark(skin, 0.5), 4)
        s.ell((138, 120, 154, 134), dark(skin, 0.12), 3)
    return s


def moose():
    s = Sp(520, 400)
    fur, pale = (104, 70, 52), (176, 150, 124)
    for x in (150, 196, 356, 398):                   # long pale legs
        s.poly([(x, 210), (x + 30, 210), (x + 24, 384), (x + 4, 384)], pale)
        s.rect((x, 372, x + 30, 394), INK, 0, r=4)
    s.ell((110, 112, 450, 262), fur)                 # body
    s.ell((120, 96, 250, 200), dark(fur, 0.12))      # shoulder hump
    s.chord((150, 190, 420, 270), 0, 180, dark(fur, 0.3), 0)
    # neck and head, turned to stare out at the player
    s.poly([(150, 120), (226, 120), (200, 220), (130, 200)], fur)
    s.poly([(64, 60), (196, 60), (188, 150), (150, 232), (100, 232), (70, 150)], fur)
    s.ell((84, 176, 168, 250), lite(fur, 0.3))       # big soft nose
    s.ell((100, 208, 116, 224), INK, 0)
    s.ell((136, 208, 152, 224), INK, 0)
    s.poly([(118, 240), (136, 240), (130, 282), (122, 282)], dark(fur, 0.2), 4)   # the bell
    for x in (96, 160):
        s.ell((x - 15, 98, x + 15, 128), (255, 255, 250), 4)
        s.ell((x - 5, 108, x + 5, 118), INK, 0)
    s.poly([(52, 70), (20, 52), (16, 82), (60, 96)], fur)         # ears
    s.poly([(204, 70), (240, 52), (244, 82), (200, 96)], fur)
    ant = (214, 190, 150)                            # palmate antlers
    s.poly([(88, 64), (60, 40), (14, 44), (4, 6), (28, 24), (40, 2), (58, 22), (74, 2), (88, 26), (110, 50)], ant)
    s.poly([(172, 64), (200, 40), (246, 44), (256, 6), (232, 24), (220, 2), (202, 22), (186, 2), (172, 26),
            (150, 50)], ant)
    s.poly([(446, 150), (470, 160), (462, 190), (444, 180)], fur, 4)   # tail
    return s


FRAMES = {"omite_mirkst": lambda: granny("blink"), "omite_prieks": lambda: granny("glee")}


def frames():
    """Only the extra animation frames of omīte, already digitized onto the grid
    tools/digitize_games.py gives the drawn people (so no photos are needed).
    Usage: python3 make_assets.py --frames   (needs pillow and numpy)"""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, os.path.join(root, "tools"))
    import digitize_games as dg
    import photosprite as ps
    dst = os.path.join(root, "games", "baravika", "assets")
    for name, draw in FRAMES.items():
        im = draw().im.resize((300, 440), Image.LANCZOS)
        cell = dg.cell_for(im.height, dg.HEIGHT["baravika"]["omite"])
        out = dg.fitted(ps.pixelate(dg.fitted(im, dg.canvas_for(im.size, cell)), cell), im.size)
        out.save(os.path.join(dst, name + ".png"), optimize=True)
        print(f"baravika/{name}: drawn, pixel {cell}")


if __name__ == "__main__" and "--frames" in sys.argv:
    frames()
elif __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    bolete().save("baravika")
    bolete(worm=True).save("tarpaina")
    fly_agaric().save("musmire")
    chanterelles().save("gailenes")
    face().save("seja")
    boot().save("zabaks")
    cassette().save("kasete")
    coin().save("santims")
    basket().save("grozs")
    granny().save("omite")
    for name, draw in FRAMES.items():               # animation frames (omīte blinks, gloats)
        draw().save(name)
    moose().save("alnis")
    print("sprites written to", OUT)
