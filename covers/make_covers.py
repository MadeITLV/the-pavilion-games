"""Latvian 8-bit covers with high-def sprites. Usage: python3 make_covers.py OUTDIR
Frames, type and backdrops sit on a chunky 120x160 grid. Detailed objects are
sprites drawn on a grid four times finer. Palette: 90s Riga."""
import sys, os
from PIL import Image, ImageDraw

OUT = sys.argv[1]
W, H, K = 120, 160, 4
SX, SY, SW, SH = 6, 60, 108, 68          # scene box, chunky pixels
LW, LH = SW * K, SH * K                  # scene size, fine pixels (432 x 272)

P = dict(
    balsam=(30, 26, 28), daugava=(36, 54, 79), tram=(63, 111, 168),
    carmine=(158, 43, 53), brick=(200, 85, 61), amber=(226, 163, 58),
    verdigris=(95, 168, 143), concrete=(142, 140, 132), plaster=(239, 230, 207),
)

FONT = {
 'A':["01110","10001","10001","11111","10001","10001","10001"],
 'B':["11110","10001","10001","11110","10001","10001","11110"],
 'C':["01111","10000","10000","10000","10000","10000","01111"],
 'D':["11110","10001","10001","10001","10001","10001","11110"],
 'E':["11111","10000","10000","11110","10000","10000","11111"],
 'F':["11111","10000","10000","11110","10000","10000","10000"],
 'G':["01111","10000","10000","10011","10001","10001","01111"],
 'H':["10001","10001","10001","11111","10001","10001","10001"],
 'I':["11111","00100","00100","00100","00100","00100","11111"],
 'J':["00111","00001","00001","00001","00001","10001","01110"],
 'K':["10001","10010","10100","11000","10100","10010","10001"],
 'L':["10000","10000","10000","10000","10000","10000","11111"],
 'M':["10001","11011","10101","10101","10001","10001","10001"],
 'N':["10001","11001","10101","10011","10001","10001","10001"],
 'O':["01110","10001","10001","10001","10001","10001","01110"],
 'P':["11110","10001","10001","11110","10000","10000","10000"],
 'R':["11110","10001","10001","11110","10100","10010","10001"],
 'S':["01111","10000","10000","01110","00001","00001","11110"],
 'T':["11111","00100","00100","00100","00100","00100","00100"],
 'U':["10001","10001","10001","10001","10001","10001","01110"],
 'V':["10001","10001","10001","10001","10001","01010","00100"],
 'Z':["11111","00001","00010","00100","01000","10000","11111"],
 '1':["00100","01100","00100","00100","00100","00100","01110"],
 '8':["01110","10001","10001","01110","10001","10001","01110"],
 '9':["01110","10001","10001","01111","00001","00001","01110"],
 'X':["10001","10001","01010","00100","01010","10001","10001"],
 '-':["00000","00000","00000","11111","00000","00000","00000"],
 '!':["00100","00100","00100","00100","00100","00000","00100"],
 ' ':["00000"]*7,
}
# Latvian letters: base glyph plus a mark (macron, caron, cedilla)
MARKS = {'Ā':('A','m'),'Ē':('E','m'),'Ī':('I','m'),'Ū':('U','m'),
         'Č':('C','c'),'Š':('S','c'),'Ž':('Z','c'),
         'Ķ':('K','d'),'Ļ':('L','d'),'Ņ':('N','d'),'Ģ':('G','d')}
MARK_ROWS = {'m': {-2: "01110"}, 'c': {-3: "01010", -2: "00100"}, 'd': {8: "00100", 9: "01000"}}


def mix(c, t, f):
    return tuple(round(a + (b - a) * f) for a, b in zip(c, t))


def col(c):
    return P[c] if isinstance(c, str) else c


def lite(c, f=0.35):
    return mix(col(c), (255, 250, 235), f)


def dark(c, f=0.35):
    return mix(col(c), (20, 14, 22), f)


INK = dark('balsam', 0.3)
WHITE = (255, 255, 255)


class Cv:
    """Chunky canvas."""
    def __init__(self, bg):
        self.im = Image.new('RGB', (W, H), P[bg])
        self.px = self.im.load()

    def r(self, x, y, w, h, c):
        c = P[c]
        for yy in range(max(0, y), min(H, y + h)):
            for xx in range(max(0, x), min(W, x + w)):
                self.px[xx, yy] = c

    def s(self, x, y, w, h, c):          # rect in scene coordinates, clipped to the scene
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(SW, x + w), min(SH, y + h)
        if x1 > x0 and y1 > y0:
            self.r(SX + x0, SY + y0, x1 - x0, y1 - y0, c)

    def text(self, t, x, y, c, sc=1, shadow=None):
        if shadow:
            self.text(t, x + sc, y + sc, shadow, sc)
        for i, ch in enumerate(t):
            b, m = MARKS.get(ch, (ch, None))
            rows = dict(enumerate(FONT[b]))
            if m:
                rows.update(MARK_ROWS[m])
            for gy, row in rows.items():
                for gx, bit in enumerate(row):
                    if bit == '1':
                        self.r(x + (i * 6 + gx) * sc, y + gy * sc, sc, sc, c)

    def ctext(self, t, y, c, sc=1, shadow=None):
        self.text(t, (W - (len(t) * 6 - 1) * sc) // 2, y, c, sc, shadow)


def frame(c, lines, tcol, tshadow, strip, textc, move, movec, frame_c, tag_bg, tag_fg):
    for a in ((0, 0, W, 2), (0, H - 2, W, 2), (0, 0, 2, H), (W - 2, 0, 2, H)):
        c.r(*a, frame_c)
    c.r(6, 4, 47, 11, tag_bg)
    c.text("KUSTIES", 9, 6, tag_fg)
    c.text("REALSENSE", 61, 6, textc)
    if len(lines) == 1:
        c.ctext(lines[0], 30, tcol, 2, tshadow)
    else:
        c.ctext(lines[0], 21, tcol, 2, tshadow)
        c.ctext(lines[1], 41, tcol, 2, tshadow)
    for a in ((SX - 1, SY - 1, SW + 2, 1), (SX - 1, SY + SH, SW + 2, 1), (SX - 1, SY - 1, 1, SH + 2), (SX + SW, SY - 1, 1, SH + 2)):
        c.r(*a, frame_c)
    c.r(6, 131, 108, 15, strip)
    c.ctext(move, 135, movec)
    c.ctext("8 BITI - RĪGA 199X", 149, textc)


def finish(c, name, hd):
    im = c.im.resize((W * K, H * K), Image.NEAREST)
    layer = Image.new('RGBA', (LW, LH), (0, 0, 0, 0))
    hd(layer, ImageDraw.Draw(layer))
    im.paste(layer, (SX * K, SY * K), layer)
    big = im.resize((W * K * 2, H * K * 2), Image.NEAREST)
    big.save(os.path.join(OUT, name + '.png'))
    return big


# ------------------------------------------------------------ sprite helpers
def capsule(d, a, b, w, c, hi=True, stripe=None):
    c = col(c)

    def seg(p, q, ww, cc):
        d.line([p, q], fill=cc, width=ww)
        r = ww / 2
        for (x, y) in (p, q):
            d.ellipse([x - r, y - r, x + r, y + r], fill=cc)
    seg(a, b, w + 6, INK)
    seg(a, b, w, c)
    if hi and w >= 8:
        o = -w / 4
        seg((a[0] + o, a[1] + o), (b[0] + o, b[1] + o), max(2, w // 4), lite(c, 0.3))
    if stripe:
        o = w / 4
        d.line([(a[0] + o, a[1]), (b[0] + o, b[1])], fill=col(stripe), width=2)


def sparkle(d, x, y, r, c):
    d.polygon([(x, y - r), (x + r * .25, y - r * .25), (x + r, y), (x + r * .25, y + r * .25),
               (x, y + r), (x - r * .25, y + r * .25), (x - r, y), (x - r * .25, y - r * .25)], fill=c)


POSES = {
    'run': dict(el=(-7, -6), hl=(-4, -1), er=(7, -8), hr=(11, -12),
                kl=(-5, 5), fl=(-10, 8), kr=(5, 5), fr=(7, 12)),
    'guard': dict(el=(-6.5, -5), hl=(-6.5, 0.5), er=(10, -9.5), hr=(5.2, -16.5),
                  kl=(-2.6, 6.5), fl=(-2.8, 13), kr=(2.6, 6.5), fr=(2.8, 13)),
    'squat': dict(el=(-8, -5), hl=(-8, 1), er=(8, -8), hr=(3.5, -13.5),
                  kl=(-8, -2), fl=(-6.5, 5), kr=(8, -2), fr=(6.5, 5)),
}


def person(d, pose, ox, oy, u, shirt, pants, shoes='plaster', cap=None, stripe=None, lean=0.0, hare=False):
    J = POSES[pose]
    skin = lite('concrete', 0.55) if hare else lite('plaster', 0.1)
    shirt, pants = col(shirt), col(pants)

    def pt(p):
        return (ox + (p[0] - lean * p[1]) * u, oy + p[1] * u)
    lw, aw = round(3.4 * u), round(2.8 * u)
    for hip, k, f in (((-2.5, 0), 'kl', 'fl'), ((2.5, 0), 'kr', 'fr')):
        capsule(d, pt(hip), pt(J[k]), lw, pants, stripe=stripe)
        capsule(d, pt(J[k]), pt(J[f]), lw, pants, stripe=stripe)
        fx, fy = pt(J[f])
        d.rounded_rectangle([fx - 2.6 * u, fy - 0.6 * u, fx + 2.6 * u, fy + 2.2 * u], radius=u, fill=INK)
        d.rounded_rectangle([fx - 2.0 * u, fy - 0.1 * u, fx + 2.0 * u, fy + 1.6 * u], radius=u * .8, fill=col(shoes))
    capsule(d, pt((0, -8.5)), pt((0, -1.5)), round(9.5 * u), shirt)
    tx, ty = pt((0, -1.2))
    d.rectangle([tx - 4.4 * u, ty - 0.2 * u, tx + 4.4 * u, ty + 0.9 * u], fill=dark(shirt, 0.3))
    zx, zy = pt((0, -11))
    d.line([(zx, zy), (tx, ty - u)], fill=dark(shirt, 0.4), width=2)                       # zip
    for sh, e, h in (((-4.5, -10.5), 'el', 'hl'), ((4.5, -10.5), 'er', 'hr')):
        capsule(d, pt(sh), pt(J[e]), aw, shirt, stripe=stripe)
        capsule(d, pt(J[e]), pt(J[h]), aw, shirt, stripe=stripe)
        hx, hy = pt(J[h])
        r = 1.9 * u
        d.ellipse([hx - r - 3, hy - r - 3, hx + r + 3, hy + r + 3], fill=INK)
        d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=skin)
    hx, hy = pt((0, -17))
    r = 4.6 * u
    if hare:
        for s_, tip in ((-1, (-5.5, -31)), (1, (1.5, -32))):
            a, b = pt((s_ * 2.2, -20)), pt(tip)
            capsule(d, a, b, round(2.6 * u), skin, hi=False)
            d.line([((a[0] * 2 + b[0]) / 3, (a[1] * 2 + b[1]) / 3), b], fill=mix(skin, P['brick'], 0.5), width=max(2, round(u)))
    d.ellipse([hx - r - 3, hy - r - 3, hx + r + 3, hy + r + 3], fill=INK)
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=skin)
    d.chord([hx - r, hy - r, hx + r, hy + r], 20, 110, fill=dark(skin, 0.18))
    top = col(cap) if cap else P['balsam']
    if not hare:
        d.chord([hx - r, hy - r, hx + r, hy + r], 180, 360, fill=top)
        d.arc([hx - r * .7, hy - r * .85, hx + r * .3, hy - r * .1], 190, 280, fill=lite(top, 0.4), width=3)
    else:
        d.arc([hx - r * .7, hy - r * .85, hx + r * .3, hy - r * .1], 190, 280, fill=WHITE, width=3)
        d.polygon([(hx - u, hy + u * 1.6), (hx + u, hy + u * 1.6), (hx, hy + u * 2.6)], fill=P['carmine'])
        d.rectangle([hx - u * .9, hy + u * 3.2, hx + u * .9, hy + u * 4.6], fill=WHITE, outline=INK)
        d.line([(hx, hy + u * 3.2), (hx, hy + u * 4.6)], fill=INK, width=1)
    if cap:                                                                                # flat cap peak
        d.rounded_rectangle([hx - r - 4, hy - u * 1.1, hx + r * .5, hy + u * .5], radius=u * .6, fill=INK)
        d.rounded_rectangle([hx - r - 1, hy - u * .7, hx + r * .5 - 3, hy + u * .1], radius=u * .4, fill=dark(top, 0.25))
    for ex in (-1.7, 1.7):
        d.rectangle([hx + ex * u - u * .55, hy + u * .7, hx + ex * u + u * .55, hy + u * 2.1], fill=INK)
        d.point((hx + ex * u - u * .3, hy + u * .9), fill=WHITE)
    for ex in (-3.0, 3.0):
        d.ellipse([hx + ex * u - u * .7, hy + u * 2.2, hx + ex * u + u * .7, hy + u * 3.1], fill=mix(skin, P['brick'], .45))
    d.arc([hx - u * 1.2, hy + u * 1.8, hx + u * 1.2, hy + u * 3.5], 20, 160, fill=INK, width=2)


def tile(w, h):
    t = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    return t, ImageDraw.Draw(t)


def put(layer, t, x, y, flip=False, angle=0):
    if flip:
        t = t.transpose(Image.FLIP_LEFT_RIGHT)
    if angle:
        t = t.rotate(angle, resample=Image.NEAREST, expand=True)
    layer.paste(t, (int(x), int(y)), t)


# ------------------------------------------------------------ 1. PĒDĒJAIS TRAMVAJS
def tramvajs():
    c = Cv('daugava')
    c.s(0, 0, SW, SH, 'balsam')
    for x, y in [(6, 4), (30, 9), (52, 3), (70, 12), (98, 5), (18, 16)]:
        c.s(x, y, 1, 1, 'plaster')
    for bx, by, bw in [(0, 22, 26), (30, 14, 22), (58, 26, 30)]:
        c.s(bx, by, bw, 52 - by, 'daugava')
        for wy in range(by + 4, 48, 7):
            for wx in range(bx + 3, bx + bw - 4, 6):
                if (wx * 5 + wy * 3) % 7 < 3:
                    c.s(wx, wy, 3, 3, 'amber')
    c.s(0, 52, SW, 16, 'concrete')
    c.s(0, 52, SW, 1, 'plaster')
    for y in range(55, 68, 4):
        for x in range((y % 8) // 2, SW, 8):
            c.s(x, y, 4, 1, 'balsam')
    c.s(0, 61, SW, 1, 'balsam')
    frame(c, ["PĒDĒJAIS", "TRAMVAJS"], 'amber', 'carmine', 'carmine', 'plaster', "LEC UN PIETUPIES", 'plaster',
          'balsam', 'amber', 'balsam')

    def hd(L, d):
        d.line([(0, 26), (LW, 30)], fill=P['concrete'], width=2)                            # overhead wire
        # the tram, pulling away to the right
        x0, y0, x1, y1 = 236, 84, 470, 226
        d.line([(300, y0), (322, 30), (344, y0)], fill=INK, width=4)                         # pantograph
        d.line([(308, 30), (336, 30)], fill=INK, width=5)
        d.rounded_rectangle([x0 - 3, y0 - 3, x1, y1 + 3], radius=20, fill=INK)
        d.rounded_rectangle([x0, y0, x1, y1], radius=17, fill=lite('plaster', 0.1))
        d.rectangle([x0 + 8, y0, x1, y0 + 9], fill=P['concrete'])
        d.rectangle([x0, 158, x1, y1 - 10], fill=P['tram'])
        d.rounded_rectangle([x0, y1 - 26, x1, y1], radius=12, fill=P['tram'])
        d.rectangle([x0, 158, x1, 164], fill=P['carmine'])
        d.rectangle([x0, 164, x1, 170], fill=lite('tram', 0.3))
        d.rectangle([x0, y1 - 10, x1, y1], fill=dark('tram', 0.3))
        for wx in range(x0 + 16, x1, 50):                                                    # windows
            d.rounded_rectangle([wx, 100, wx + 40, 148], radius=5, fill=INK)
            d.rounded_rectangle([wx + 3, 103, wx + 37, 145], radius=3, fill=P['amber'])
            d.polygon([(wx + 3, 145), (wx + 3, 128), (wx + 20, 103), (wx + 30, 103)], fill=lite('amber', 0.45))
            d.ellipse([wx + 14, 122, wx + 28, 136], fill=dark('amber', 0.55))                # passenger
            d.rounded_rectangle([wx + 10, 134, wx + 32, 146], radius=4, fill=dark('amber', 0.55))
        d.rounded_rectangle([x0 + 4, 176, x0 + 14, 190], radius=3, fill=P['carmine'])        # tail light
        d.rectangle([x0 + 6, 178, x0 + 9, 181], fill=lite('carmine', 0.6))
        for wx in (x0 + 52, x0 + 170):                                                       # wheels
            d.ellipse([wx - 19, y1 - 14, wx + 19, y1 + 24], fill=INK)
            d.ellipse([wx - 13, y1 - 8, wx + 13, y1 + 18], fill=P['concrete'])
            d.ellipse([wx - 5, y1, wx + 5, y1 + 10], fill=INK)
            d.arc([wx - 13, y1 - 8, wx + 13, y1 + 18], 180, 280, fill=lite('concrete', 0.5), width=3)
        for i, ly in enumerate((112, 150, 196)):                                             # speed lines
            d.line([(x0 - 44 + i * 8, ly), (x0 - 12, ly)], fill=P['plaster'], width=4)
        # crate to jump
        d.rectangle([150, 198, 198, 246], fill=INK)
        d.rectangle([153, 201, 195, 243], fill=dark('amber', 0.25))
        for py in (201, 215, 229):
            d.rectangle([153, py, 195, py + 11], fill=dark('amber', 0.12))
            d.line([(153, py), (195, py)], fill=lite('amber', 0.4), width=2)
        d.line([(155, 203), (193, 241)], fill=INK, width=4)
        d.line([(155, 203), (193, 241)], fill=dark('amber', 0.4), width=2)
        for nx, ny in [(157, 205), (190, 205), (157, 238), (190, 238)]:
            d.rectangle([nx, ny, nx + 2, ny + 2], fill=lite('plaster', 0.2))
        # puddle
        d.ellipse([8, 250, 92, 268], fill=INK)
        d.ellipse([11, 252, 89, 266], fill=P['tram'])
        d.arc([20, 254, 70, 264], 190, 330, fill=lite('tram', 0.6), width=2)
        d.ellipse([60, 258, 78, 263], fill=lite('tram', 0.35))
        # the runner
        person(d, 'run', 84, 190, 3.5, 'carmine', 'carmine', lean=0.18, hare=True, stripe='plaster')
        for dx, dy in [(40, 150), (34, 172), (44, 196)]:
            d.line([(dx - 22, dy), (dx, dy)], fill=P['plaster'], width=3)
    return finish(c, 'pedejais-tramvajs', hd)


# ------------------------------------------------------------ 2. JUMTA BALODIS
def balodis():
    c = Cv('carmine')
    c.s(0, 0, SW, SH, 'tram')
    for cx, cy, cw in [(8, 8, 22), (14, 5, 12), (70, 14, 26), (78, 11, 12)]:
        c.s(cx, cy, cw, 3, 'plaster')
    # tiled roofs
    for rx, ry, rw in [(0, 50, 40), (36, 56, 40), (72, 46, 36)]:
        for i in range(SH - ry):
            c.s(rx, ry + i, rw, 1, 'brick' if i % 4 else 'carmine')
        c.s(rx, ry, rw, 1, 'plaster')
    for i in range(34):
        wd = 1 + i // 5
        c.s(100 - wd // 2, 16 + i, wd, 1, 'verdigris')
    for hx, hy in [(8, 38), (78, 34)]:
        c.s(hx, hy, 9, 16, 'concrete'); c.s(hx - 1, hy, 11, 2, 'balsam'); c.s(hx + 6, hy + 2, 3, 14, 'balsam')
    frame(c, ["JUMTA", "BALODIS"], 'plaster', 'balsam', 'balsam', 'plaster', "VICINI ROKAS", 'amber',
          'balsam', 'plaster', 'carmine')

    def hd(L, d):
        for a, b in [((0, 150), (LW, 120)), ((0, 176), (LW, 150))]:                          # tram wires
            d.line([a, b], fill=INK, width=3)
        for sx, sy in [(52, 138)]:                                                # chimney smoke
            for i, r in enumerate((10, 14, 18)):
                d.ellipse([sx - r + i * 6, sy - i * 22 - r, sx + r + i * 6, sy - i * 22 + r], fill=lite('concrete', 0.55))
        g, gd, gl = P['concrete'], dark('concrete', 0.35), lite('concrete', 0.4)
        # tail
        d.polygon([(110, 150), (58, 168), (62, 150), (50, 142), (104, 124)], fill=gd, outline=INK, width=3)
        d.line([(60, 156), (104, 140)], fill=INK, width=2)
        # far wing
        d.polygon([(190, 110), (252, 112), (296, 30), (262, 20), (226, 44)], fill=gd, outline=INK, width=3)
        # body
        d.ellipse([92, 92, 290, 196], fill=g, outline=INK, width=3)
        d.chord([96, 96, 286, 192], 20, 160, fill=lite(g, 0.5))
        d.arc([100, 98, 250, 170], 190, 260, fill=gl, width=4)
        # neck and head
        d.polygon([(232, 104), (262, 60), (306, 78), (288, 150)], fill=P['verdigris'], outline=INK, width=3)
        d.polygon([(250, 120), (272, 92), (296, 104), (286, 146)], fill=mix(P['carmine'], P['tram'], 0.45))
        for i in range(4):                                                                   # iridescent flecks
            d.line([(246 + i * 10, 96 + i * 4), (252 + i * 10, 88 + i * 4)], fill=lite('verdigris', 0.55), width=2)
        d.ellipse([256, 34, 324, 98], fill=gd, outline=INK, width=3)
        d.arc([262, 40, 308, 84], 190, 280, fill=lite(gd, 0.4), width=4)
        d.polygon([(320, 60), (352, 70), (320, 78)], fill=P['amber'], outline=INK, width=3)  # beak
        d.ellipse([312, 54, 326, 66], fill=lite('plaster', 0.3), outline=INK, width=2)
        d.ellipse([288, 50, 308, 70], fill=INK)
        d.ellipse([291, 53, 305, 67], fill=P['amber'])
        d.ellipse([295, 57, 301, 63], fill=INK)
        d.rectangle([293, 55, 295, 57], fill=WHITE)
        # bread in the beak
        d.rounded_rectangle([340, 56, 392, 88], radius=14, fill=dark('brick', 0.45), outline=INK, width=3)
        d.rounded_rectangle([346, 60, 384, 70], radius=5, fill=mix(P['brick'], P['amber'], 0.4))
        for sx in (354, 366, 378):
            d.line([(sx, 62), (sx + 4, 80)], fill=dark('brick', 0.7), width=3)
        # ushanka
        fur, furl = dark('brick', 0.55), dark('brick', 0.3)
        d.rounded_rectangle([250, 16, 328, 56], radius=16, fill=fur, outline=INK, width=3)
        d.rounded_rectangle([268, 34, 328, 56], radius=8, fill=furl, outline=INK, width=2)
        d.rounded_rectangle([248, 40, 272, 92], radius=10, fill=furl, outline=INK, width=3)
        for sx, sy in [(260, 24), (276, 22), (294, 24), (310, 26), (256, 58), (262, 72), (284, 42), (304, 44)]:
            d.line([(sx, sy), (sx + 4, sy + 5)], fill=lite('brick', 0.2), width=2)
        d.line([(260, 90), (256, 104)], fill=INK, width=2)
        # golden rooster on the spire
        rx, ry = 400, 46
        d.line([(rx, ry + 18), (rx, ry + 4)], fill=INK, width=3)
        d.ellipse([rx - 5, ry + 8, rx + 5, ry + 18], fill=P['amber'], outline=INK, width=2)
        d.polygon([(rx - 20, ry - 2), (rx - 30, ry - 26), (rx - 16, ry - 16), (rx - 12, ry - 30), (rx - 4, ry - 10)], fill=P['amber'], outline=INK, width=2)
        d.ellipse([rx - 16, ry - 14, rx + 14, ry + 6], fill=P['amber'], outline=INK, width=2)
        d.ellipse([rx + 6, ry - 28, rx + 22, ry - 12], fill=P['amber'], outline=INK, width=2)
        d.polygon([(rx + 10, ry - 28), (rx + 14, ry - 36), (rx + 18, ry - 28)], fill=P['carmine'])
        d.polygon([(rx + 21, ry - 22), (rx + 30, ry - 19), (rx + 21, ry - 16)], fill=P['brick'], outline=INK, width=1)
        d.arc([rx - 12, ry - 12, rx + 8, ry + 2], 190, 280, fill=lite('amber', 0.6), width=2)
        sparkle(d, rx + 24, ry - 40, 8, WHITE)
        # near wing, raised, with the two dark bars
        wing = [(128, 128), (236, 132), (212, 34), (176, 4), (150, 18), (134, 60)]
        d.polygon(wing, fill=gl, outline=INK, width=3)
        d.polygon([(140, 100), (228, 104), (224, 88), (138, 84)], fill=INK)
        d.polygon([(138, 70), (220, 74), (216, 58), (140, 54)], fill=INK)
        for fx in range(150, 216, 14):                                                       # feathers
            d.line([(fx, 46), (fx + 6, 8 + abs(fx - 180) // 2)], fill=g, width=2)
        d.line([(134, 62), (150, 20), (176, 6)], fill=lite(gl, 0.6), width=3)
        # tucked feet
        for fx in (176, 200):
            d.line([(fx, 192), (fx - 8, 208)], fill=INK, width=7)
            d.line([(fx, 192), (fx - 8, 208)], fill=P['brick'], width=3)
            for t in (-10, -2, 6):
                d.line([(fx - 8, 208), (fx - 8 + t, 218)], fill=P['brick'], width=3)
        # flap marks
        for a, b in [((108, 20), (124, 38)), ((92, 44), (114, 56)), ((300, 12), (286, 28))]:
            d.line([a, b], fill=P['plaster'], width=4)
    return finish(c, 'jumta-balodis', hd)


# ------------------------------------------------------------ 3. TIRGUS CIRTIENS
def tirgus():
    c = Cv('amber')
    c.s(0, 0, SW, SH, 'plaster')
    # market pavilions
    for i in range(4):
        x = i * 27
        for j, wd in enumerate((7, 13, 17, 21, 23, 25, 25)):
            c.s(x + (27 - wd) // 2, 14 + j * 2, wd, 2, 'concrete')
        c.s(x + 1, 28, 25, 22, 'concrete')
        for wx in range(x + 4, x + 22, 5):
            c.s(wx, 22, 3, 14, 'daugava')
        c.s(x + 10, 38, 7, 12, 'balsam')
    # awning
    for x in range(0, SW, 12):
        c.s(x, 50, 6, 7, 'carmine'); c.s(x + 6, 50, 6, 7, 'plaster')
    c.s(0, 57, SW, 11, 'brick'); c.s(0, 57, SW, 1, 'balsam')
    frame(c, ["TIRGUS", "CIRTIENS"], 'carmine', 'balsam', 'carmine', 'balsam', "CĒRT AR ROKĀM", 'plaster',
          'balsam', 'balsam', 'amber')

    def hd(L, d):
        # the cut
        d.polygon([(20, 248), (214, 132), (416, 20), (222, 146)], fill=INK)
        d.polygon([(34, 238), (214, 136), (402, 30), (220, 142)], fill=lite('plaster', 0.6))
        # rye loaf
        t, e = tile(150, 90)
        e.rounded_rectangle([4, 14, 146, 84], radius=34, fill=INK)
        e.rounded_rectangle([7, 17, 143, 81], radius=31, fill=dark('brick', 0.5))
        e.rounded_rectangle([14, 20, 136, 44], radius=14, fill=dark('brick', 0.3))
        for sx in range(30, 124, 22):
            e.line([(sx, 26), (sx + 14, 62)], fill=dark('brick', 0.7), width=6)
            e.line([(sx + 2, 26), (sx + 15, 60)], fill=mix(P['amber'], P['brick'], 0.5), width=2)
        for sx, sy in [(24, 60), (60, 70), (100, 66), (124, 52), (46, 48)]:
            e.rectangle([sx, sy, sx + 2, sy + 1], fill=lite('amber', 0.4))                   # caraway
        put(L, t, 16, 44, angle=14)
        # cucumber
        t, e = tile(140, 50)
        e.rounded_rectangle([4, 8, 136, 44], radius=18, fill=INK)
        e.rounded_rectangle([7, 11, 133, 41], radius=15, fill=dark('verdigris', 0.4))
        e.rounded_rectangle([14, 14, 124, 22], radius=4, fill=P['verdigris'])
        for sx in range(20, 124, 12):
            e.rectangle([sx, 28 + (sx // 12) % 2 * 5, sx + 2, 30 + (sx // 12) % 2 * 5], fill=lite('verdigris', 0.4))
        put(L, t, 262, 150, angle=-24)
        # apple, cut in two
        for (ax, ay, a0, a1) in [(206, 26, 150, 330), (236, 54, 330, 150)]:
            d.chord([ax - 3, ay - 3, ax + 83, ay + 83], a0, a1, fill=INK)
            d.chord([ax, ay, ax + 80, ay + 80], a0, a1, fill=P['carmine'])
        d.arc([216, 34, 270, 90], 200, 290, fill=lite('carmine', 0.5), width=5)
        d.polygon([(246, 130), (310, 94), (316, 104), (252, 140)], fill=lite('plaster', 0.5))   # flesh of the lower half
        d.ellipse([276, 110, 286, 120], fill=INK)
        d.line([(232, 30), (226, 10)], fill=INK, width=5)
        d.polygon([(228, 14), (252, 2), (246, 22)], fill=P['verdigris'], outline=INK, width=2)
        # sprat
        t, e = tile(170, 70)
        e.polygon([(128, 34), (166, 8), (158, 34), (166, 62)], fill=dark('tram', 0.2), outline=INK, width=3)
        e.ellipse([6, 12, 140, 58], fill=P['tram'], outline=INK, width=3)
        e.chord([9, 15, 137, 55], 0, 180, fill=lite('plaster', 0.3))
        e.arc([12, 16, 120, 50], 190, 300, fill=lite('tram', 0.5), width=3)
        for sx in range(54, 120, 14):
            e.arc([sx, 24, sx + 16, 46], 270, 90, fill=dark('tram', 0.35), width=2)
        e.arc([28, 18, 48, 52], 300, 60, fill=INK, width=3)
        e.ellipse([18, 24, 32, 38], fill=WHITE, outline=INK, width=2)
        e.ellipse([22, 28, 28, 34], fill=INK)
        e.polygon([(70, 14), (96, 2), (104, 16)], fill=dark('tram', 0.2), outline=INK, width=2)
        put(L, t, 30, 150, angle=20)
        # juice and sparks
        for jx, jy, r in [(300, 60), (330, 96), (190, 110), (170, 150)] and [(300, 60, 5), (332, 92, 4), (190, 108, 4), (170, 150, 6)]:
            d.ellipse([jx - r - 2, jy - r - 2, jx + r + 2, jy + r + 2], fill=INK)
            d.ellipse([jx - r, jy - r, jx + r, jy + r], fill=lite('carmine', 0.3))
        for sx, sy, r in [(392, 44, 14), (48, 232, 12)]:
            sparkle(d, sx, sy, r + 3, INK); sparkle(d, sx, sy, r, P['amber'])
    return finish(c, 'tirgus-cirtiens', hd)


# ------------------------------------------------------------ 4. KANĀLA PĪLES
def duck_tile():
    t, e = tile(170, 110)
    e.arc([6, 70, 164, 108], 10, 170, fill=lite('tram', 0.6), width=3)
    e.polygon([(24, 62), (2, 46), (10, 66), (4, 76), (30, 78)], fill=INK)
    e.ellipse([18, 44, 136, 98], fill=P['concrete'], outline=INK, width=3)
    e.chord([21, 47, 133, 95], 300, 80, fill=dark('brick', 0.35))                            # chest
    e.ellipse([36, 50, 108, 84], fill=dark('concrete', 0.3), outline=INK, width=2)           # wing
    e.polygon([(52, 74), (92, 74), (88, 82), (56, 82)], fill=P['tram'])
    e.line([(52, 73), (92, 73)], fill=WHITE, width=2)
    e.arc([40, 52, 100, 80], 190, 280, fill=lite('concrete', 0.4), width=3)
    e.polygon([(104, 48), (112, 30), (140, 34), (136, 66)], fill=dark('verdigris', 0.45), outline=INK, width=3)
    e.line([(108, 56), (136, 60)], fill=WHITE, width=4)                                      # neck ring
    e.ellipse([104, 6, 146, 46], fill=dark('verdigris', 0.45), outline=INK, width=3)
    e.arc([110, 10, 136, 36], 190, 280, fill=P['verdigris'], width=4)
    e.rounded_rectangle([140, 22, 168, 36], radius=5, fill=P['amber'], outline=INK, width=2)
    e.line([(144, 26), (160, 26)], fill=lite('amber', 0.6), width=2)
    e.ellipse([124, 16, 134, 26], fill=INK); e.rectangle([126, 18, 128, 20], fill=WHITE)
    return t


def swan_tile():
    t, e = tile(190, 190)
    e.arc([4, 144, 176, 188], 10, 170, fill=lite('tram', 0.6), width=3)
    w, sh = lite('plaster', 0.6), dark('plaster', 0.18)
    e.ellipse([8, 96, 150, 172], fill=w, outline=INK, width=3)
    e.chord([11, 99, 147, 169], 20, 160, fill=sh)
    e.polygon([(20, 124), (10, 78), (40, 96), (50, 70), (74, 96), (92, 78), (112, 128)], fill=w, outline=INK, width=3)
    for a, b in [((36, 104), (46, 128)), ((60, 100), (68, 128)), ((86, 100), (90, 126))]:
        e.line([a, b], fill=sh, width=3)
    pts = [(128, 124), (148, 96), (140, 66), (128, 44), (140, 22)]
    for ww, cc in ((24, INK), (18, w)):
        e.line(pts, fill=cc, width=ww, joint='curve')
        for (x, y) in pts:
            e.ellipse([x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2], fill=cc)
    e.line([(134, 110), (144, 94), (136, 68)], fill=sh, width=4)
    e.ellipse([128, 6, 160, 36], fill=w, outline=INK, width=3)
    e.polygon([(156, 16), (186, 28), (158, 32)], fill=P['brick'], outline=INK, width=3)
    e.ellipse([150, 10, 162, 22], fill=INK)
    e.ellipse([142, 16, 150, 24], fill=INK); e.point((144, 18), fill=WHITE)
    return t


def piles():
    c = Cv('tram')
    c.s(0, 0, SW, SH, 'tram')
    c.s(0, 0, SW, 9, 'verdigris'); c.s(0, 9, SW, 4, 'concrete'); c.s(0, 13, SW, 1, 'balsam')
    for x in range(4, SW, 16):
        c.s(x, 9, 1, 4, 'balsam')
    for y in range(18, SH, 6):
        for x in range((y * 5) % 14, SW, 14):
            c.s(x, y, 5, 1, 'daugava')
    frame(c, ["KANĀLA", "PĪLES"], 'plaster', 'daugava', 'daugava', 'plaster', "ĶER PĪLES", 'amber',
          'balsam', 'amber', 'balsam')

    def hd(L, d):
        for bx in (40, 150, 330):                                                            # bushes on the bank
            for ox, r in ((0, 16), (18, 12), (-16, 11)):
                d.ellipse([bx + ox - r, 20 - r, bx + ox + r, 20 + r], fill=dark('verdigris', 0.4), outline=INK, width=2)
            d.ellipse([bx - 8, 8, bx + 2, 16], fill=P['verdigris'])
        put(L, duck_tile(), 20, 60)
        put(L, duck_tile(), 236, 40, flip=True)
        put(L, swan_tile(), 240, 96)
        # warning mark over the swan
        d.ellipse([400, 100, 428, 128], fill=INK); d.ellipse([403, 103, 425, 125], fill=P['carmine'])
        d.rectangle([412, 107, 416, 117], fill=WHITE); d.rectangle([412, 119, 416, 122], fill=WHITE)
        # the reaching hand
        skin = lite('plaster', 0.1)
        capsule(d, (118, 300), (120, 250), 54, 'carmine')                                    # sleeve
        d.rectangle([88, 236, 152, 246], fill=INK); d.rectangle([91, 238, 149, 244], fill=lite('plaster', 0.4))
        capsule(d, (120, 226), (120, 204), 58, skin)                                         # palm
        for (bx, by), (tx, ty) in [((96, 196), (78, 150)), ((112, 190), (106, 134)), ((130, 190), (136, 134)), ((146, 196), (162, 152))]:
            capsule(d, (bx, by), (tx, ty), 16, skin)
        capsule(d, (150, 222), (182, 196), 17, skin)                                         # thumb
        d.arc([100, 204, 142, 236], 20, 160, fill=dark(skin, 0.3), width=3)
        for a, b in [((60, 132), (48, 116)), ((120, 112), (120, 94)), ((180, 134), (194, 118))]:
            d.line([a, b], fill=P['plaster'], width=4)
    return finish(c, 'kanala-piles', hd)


# ------------------------------------------------------------ 5. UZ KORTOČKĀM
def kortockam():
    c = Cv('concrete')
    c.s(0, 0, SW, SH, 'daugava')
    c.s(0, 6, 44, 46, 'concrete'); c.s(0, 6, 44, 1, 'plaster')
    for wy in range(11, 48, 8):
        for wx in range(3, 40, 8):
            c.s(wx, wy, 5, 5, 'amber' if (wx + wy) % 3 == 0 else 'balsam')
        c.s(0, wy + 6, 44, 1, 'balsam')
    # kiosk
    c.s(66, 20, 42, 32, 'verdigris'); c.s(64, 17, 46, 4, 'carmine'); c.s(64, 21, 46, 1, 'balsam')
    c.s(70, 26, 26, 14, 'amber'); c.s(70, 26, 26, 1, 'balsam'); c.s(70, 39, 26, 2, 'plaster')
    c.s(99, 26, 7, 26, 'balsam')
    for x in range(72, 94, 5):
        c.s(x, 29, 3, 4, 'brick'); c.s(x, 34, 3, 4, 'tram')
    c.s(0, 52, SW, 16, 'balsam'); c.s(0, 52, SW, 1, 'concrete')
    for x in range(0, SW, 14):
        c.s(x, 53, 1, 15, 'daugava')
    c.s(0, 60, SW, 1, 'daugava')
    frame(c, ["UZ", "KORTOČKĀM"], 'balsam', 'amber', 'balsam', 'balsam', "TUPI UN GRAUZ", 'amber',
          'balsam', 'balsam', 'amber')

    def hd(L, d):
        d.ellipse([130, 228, 300, 252], fill=dark('balsam', 0.5))                            # ground shadow
        person(d, 'squat', 214, 214, 4.1, 'daugava', 'daugava', shoes='plaster', cap='concrete', stripe='plaster')
        # seed between the fingers and husks in the air
        def husk(x, y, a):
            t, e = tile(22, 12)
            e.polygon([(1, 6), (10, 1), (21, 6), (10, 11)], fill=INK)
            e.polygon([(4, 6), (10, 3), (18, 6), (10, 9)], fill=lite('plaster', 0.2))
            e.line([(6, 6), (16, 6)], fill=INK, width=1)
            put(L, t, x, y, angle=a)
        for x, y, a in [(250, 150, 20), (268, 176, -30), (286, 204, 50), (300, 236, 10), (262, 240, -20),
                        (322, 246, 70), (150, 244, 35), (120, 250, -10), (96, 240, 60), (176, 252, 0)]:
            husk(x, y, a)
        # sunflower head resting by the kerb
        sx, sy = 366, 216
        for i in range(12):
            import math
            a = i * math.pi / 6
            px, py = sx + math.cos(a) * 36, sy + math.sin(a) * 36
            d.ellipse([px - 12, py - 12, px + 12, py + 12], fill=INK)
        for i in range(12):
            a = i * math.pi / 6
            px, py = sx + math.cos(a) * 36, sy + math.sin(a) * 36
            d.ellipse([px - 9, py - 9, px + 9, py + 9], fill=P['amber'])
            d.ellipse([px - 6, py - 7, px, py - 1], fill=lite('amber', 0.5))
        d.ellipse([sx - 30, sy - 30, sx + 30, sy + 30], fill=INK)
        d.ellipse([sx - 26, sy - 26, sx + 26, sy + 26], fill=dark('brick', 0.6))
        for gx in range(-20, 21, 8):
            for gy in range(-20, 21, 8):
                if gx * gx + gy * gy < 500:
                    d.rectangle([sx + gx - 2, sy + gy - 2, sx + gx + 1, sy + gy + 1], fill=dark('balsam', 0.2) if (gx + gy) % 16 else P['concrete'])
        d.arc([sx - 22, sy - 22, sx + 10, sy + 10], 190, 270, fill=mix(P['brick'], P['amber'], 0.4), width=3)
        d.line([(sx - 30, sy + 26), (sx - 60, sy + 44)], fill=INK, width=9)
        d.line([(sx - 30, sy + 26), (sx - 60, sy + 44)], fill=dark('verdigris', 0.3), width=5)
        # crack sound
        for a, b in [((246, 120), (262, 108)), ((252, 134), (272, 130)), ((236, 110), (244, 94))]:
            d.line([a, b], fill=P['amber'], width=4)
    return finish(c, 'uz-kortockam', hd)


# ------------------------------------------------------------ 6. BARAVIKA
def baravika():
    c = Cv('verdigris')
    c.s(0, 0, SW, SH, 'daugava')
    for tx, tw in [(6, 7), (26, 5), (48, 8), (74, 5), (94, 7)]:
        c.s(tx, 0, tw, 52, 'brick'); c.s(tx, 0, 2, 52, 'amber'); c.s(tx + tw - 2, 0, 2, 52, 'carmine')
        for y in range(5, 50, 9):
            c.s(tx + 2, y + (tx % 4), tw - 4, 1, 'carmine')
    for x in range(0, SW, 9):
        c.s(x, 0, 9, 5 + (x * 7) % 6, 'verdigris')
    c.s(0, 50, SW, 18, 'verdigris')
    for y in range(52, SH, 3):
        for x in range((y * 3) % 7, SW, 7):
            c.s(x, y, 2, 1, 'daugava')
    frame(c, ["BARAVIKA"], 'plaster', 'balsam', 'balsam', 'balsam', "LASI SĒNES", 'amber',
          'balsam', 'balsam', 'plaster')

    def hd(L, d):
        cream, cs = lite('plaster', 0.25), dark('plaster', 0.22)

        def tuft(x, y, n=5, h=26):
            for i in range(n):
                d.polygon([(x + i * 7 - 3, y), (x + i * 7 + 1 + (i - n // 2) * 4, y - h + abs(i - n // 2) * 6), (x + i * 7 + 5, y)],
                          fill=dark('verdigris', 0.25 if i % 2 else 0.45))

        # fly agaric at the back: do not pick
        d.rounded_rectangle([344, 96, 372, 196], radius=10, fill=cream, outline=INK, width=3)
        d.rectangle([362, 100, 368, 192], fill=cs)
        d.polygon([(340, 128), (376, 128), (382, 142), (334, 142)], fill=cream, outline=INK, width=2)
        d.chord([296, 40, 420, 164], 180, 360, fill=P['carmine'], outline=INK, width=3)
        d.rectangle([298, 100, 418, 104], fill=INK)
        d.arc([310, 52, 400, 150], 190, 260, fill=lite('carmine', 0.45), width=6)
        for sx, sy, r in [(326, 78, 7), (356, 56, 8), (388, 76, 7), (346, 88, 5), (374, 92, 5), (404, 94, 4), (312, 94, 4)]:
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=WHITE, outline=dark('carmine', 0.3), width=1)
        d.line([(396, 20), (420, 44)], fill=INK, width=9); d.line([(420, 20), (396, 44)], fill=INK, width=9)
        d.line([(396, 20), (420, 44)], fill=P['amber'], width=4); d.line([(420, 20), (396, 44)], fill=P['amber'], width=4)

        # the bolete
        bx = 150
        d.polygon([(bx - 34, 250), (bx - 46, 208), (bx - 40, 160), (bx - 24, 120), (bx + 24, 120), (bx + 40, 160), (bx + 46, 208), (bx + 34, 250)],
                  fill=cream, outline=INK, width=3)
        d.polygon([(bx + 14, 124), (bx + 24, 124), (bx + 38, 162), (bx + 43, 208), (bx + 32, 247), (bx + 16, 247), (bx + 26, 206), (bx + 22, 160)], fill=cs)
        for i, y in enumerate(range(134, 240, 14)):                                           # net pattern on the stem
            for x in range(bx - 30 + (i % 2) * 8, bx + 14, 16):
                d.line([(x, y), (x + 6, y + 8)], fill=dark('plaster', 0.3), width=2)
        d.line([(bx - 30, 164), (bx - 36, 206), (bx - 28, 240)], fill=WHITE, width=4)
        cap = dark('brick', 0.42)
        d.chord([bx - 122, 14, bx + 122, 214], 180, 360, fill=cap, outline=INK, width=3)
        d.rounded_rectangle([bx - 122, 108, bx + 122, 132], radius=12, fill=INK)
        d.rounded_rectangle([bx - 118, 111, bx + 118, 129], radius=9, fill=mix(P['amber'], P['plaster'], 0.55))   # pores
        for x in range(bx - 108, bx + 112, 9):
            d.rectangle([x, 118 + (x // 9) % 2 * 3, x + 2, 120 + (x // 9) % 2 * 3], fill=dark('amber', 0.3))
        d.chord([bx - 100, 22, bx + 60, 170], 190, 300, fill=mix(cap, P['brick'], 0.55))
        d.arc([bx - 104, 26, bx + 40, 180], 195, 265, fill=lite('brick', 0.35), width=7)
        d.ellipse([bx - 70, 46, bx - 50, 58], fill=lite('brick', 0.55))
        d.chord([bx - 119, 17, bx + 119, 211], 300, 360, fill=dark(cap, 0.3))
        d.polygon([(bx + 64, 60), (bx + 84, 54), (bx + 76, 70)], fill=dark('verdigris', 0.35), outline=INK, width=2)  # leaf stuck on the cap
        d.ellipse([bx + 20, 34, bx + 28, 40], fill=dark(cap, 0.35))

        # chanterelles
        for (x, y, s) in [(262, 252, 1.0), (300, 256, 0.7)]:
            am = P['amber']
            d.polygon([(x - 10 * s, y), (x - 26 * s, y - 52 * s), (x + 26 * s, y - 52 * s), (x + 10 * s, y)], fill=am, outline=INK, width=3)
            for gx in (-14, -5, 5, 14):
                d.line([(x + gx * s, y - 50 * s), (x + gx * 0.4 * s, y - 8 * s)], fill=dark('amber', 0.3), width=2)
            d.ellipse([x - 40 * s, y - 70 * s, x + 40 * s, y - 42 * s], fill=am, outline=INK, width=3)
            d.ellipse([x - 20 * s, y - 62 * s, x + 20 * s, y - 50 * s], fill=dark('amber', 0.25))
            d.arc([x - 34 * s, y - 67 * s, x + 20 * s, y - 46 * s], 180, 270, fill=lite('amber', 0.6), width=3)

        # moss, grass and blueberries in front
        for x, y, n in [(4, 266, 6), (92, 270, 4), (196, 270, 5), (330, 266, 6), (392, 270, 4)]:
            tuft(x, y, n)
        for x, y in [(40, 236), (56, 246), (30, 250), (386, 228), (402, 240)]:
            d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=INK)
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=mix(P['daugava'], P['tram'], 0.5))
            d.rectangle([x - 3, y - 3, x - 1, y - 2], fill=lite('tram', 0.6))
        for sx, sy, r in [(36, 60, 10), (252, 40, 8)]:
            sparkle(d, sx, sy, r, lite('plaster', 0.4))
    return finish(c, 'baravika', hd)


# ------------------------------------------------------------ 7. GODA SARDZE
def sardze():
    c = Cv('tram')
    c.s(0, 0, SW, SH, 'tram')
    for x in (4, 26, 84, 100):                                     # lindens
        c.s(x + 5, 30, 2, 26, 'balsam'); c.s(x, 18, 12, 14, 'verdigris'); c.s(x + 2, 14, 8, 5, 'verdigris')
    c.s(46, 0, 22, 12, 'concrete'); c.s(46, 0, 4, 12, 'plaster')   # the shaft, going up out of the picture
    c.s(30, 12, 54, 40, 'plaster'); c.s(78, 12, 6, 40, 'concrete'); c.s(30, 12, 54, 1, 'concrete')
    for x in range(36, 76, 5):                                     # the inscription, too far to read
        c.s(x, 18, 3, 2, 'concrete')
    c.s(22, 50, 70, 4, 'brick'); c.s(14, 54, 86, 4, 'carmine')
    c.s(0, 58, SW, 10, 'concrete')
    for x in range(0, SW, 6):
        c.s(x, 58, 1, 10, 'balsam')
    c.s(0, 63, SW, 1, 'balsam')
    frame(c, ["GODA", "SARDZE"], 'plaster', 'balsam', 'carmine', 'plaster', "STĀVI KĀ AKMENS", 'plaster',
          'balsam', 'carmine', 'plaster')

    def hd(L, d):
        d.ellipse([150, 244, 290, 262], fill=dark('balsam', 0.5))
        person(d, 'guard', 220, 196, 4.4, dark('verdigris', 0.5), 'balsam', shoes='balsam', cap=dark('verdigris', 0.5))
        d.rectangle([197, 189, 243, 196], fill=INK); d.rectangle([199, 190, 241, 194], fill=P['plaster'])   # belt
        hx, hy = 220, 196 - 17 * 4.4
        d.rectangle([hx - 24, hy - 12, hx + 24, hy - 5], fill=INK); d.rectangle([hx - 22, hy - 10, hx + 22, hy - 7], fill=P['carmine'])
        # a pigeon has chosen the cap
        bx, by = hx + 2, hy - 44
        d.ellipse([bx - 26, by - 4, bx + 20, by + 24], fill=INK)
        d.ellipse([bx - 22, by, bx + 16, by + 20], fill=P['concrete'])
        d.polygon([(bx - 22, by + 8), (bx - 44, by + 2), (bx - 24, by + 18)], fill=INK)
        d.ellipse([bx + 6, by - 20, bx + 30, by + 4], fill=INK)
        d.ellipse([bx + 10, by - 16, bx + 26, by], fill=dark('concrete', 0.2))
        d.polygon([(bx + 26, by - 10), (bx + 38, by - 6), (bx + 26, by - 3)], fill=P['amber'])
        d.rectangle([bx + 18, by - 12, bx + 21, by - 9], fill=P['amber'])
        d.arc([bx - 14, by + 2, bx + 8, by + 16], 200, 340, fill=P['verdigris'], width=3)
        d.line([(bx - 6, by + 22), (bx - 6, by + 30)], fill=P['carmine'], width=3)
        d.line([(bx + 4, by + 22), (bx + 4, by + 30)], fill=P['carmine'], width=3)
        # a tourist's camera flash, bottom left
        fx, fy = 70, 214
        d.rounded_rectangle([fx - 30, fy - 4, fx + 30, fy + 34], radius=6, fill=INK)
        d.rounded_rectangle([fx - 26, fy, fx + 26, fy + 30], radius=4, fill=dark('concrete', 0.4))
        d.ellipse([fx - 12, fy + 4, fx + 12, fy + 28], fill=INK); d.ellipse([fx - 8, fy + 8, fx + 8, fy + 24], fill=P['tram'])
        sparkle(d, fx + 22, fy - 8, 26, WHITE)
        for sx, sy, r in [(120, 60, 9), (330, 96, 8), (364, 190, 7)]:
            sparkle(d, sx, sy, r, P['amber'])
    return finish(c, 'goda-sardze', hd)


# ------------------------------------------------------------ 8. LĀSTEKAS
def lastekas():
    c = Cv('plaster')
    c.s(0, 0, SW, SH, 'plaster')
    for x in range(0, SW, 24):                                     # pilasters
        c.s(x, 12, 3, SH, 'concrete')
    for x in (8, 32, 56, 80):                                      # windows, one lit
        c.s(x, 22, 13, 17, 'balsam'); c.s(x + 1, 23, 11, 15, 'amber' if x == 56 else 'daugava')
        c.s(x + 6, 23, 1, 15, 'plaster'); c.s(x + 1, 29, 11, 1, 'plaster')
    c.s(0, 0, SW, 5, 'daugava')                                    # sky, roof, gutter
    c.s(0, 5, SW, 4, 'brick'); c.s(0, 9, SW, 3, 'concrete')
    for x in range(0, SW, 5):
        c.s(x, 3 + (x * 7) % 2, 4, 2, 'plaster')
    c.s(0, 58, SW, 10, 'concrete'); c.s(0, 57, SW, 2, 'plaster')
    for x in range(0, SW, 8):                                      # the tape
        c.s(x, 64, 8, 4, 'carmine' if (x // 8) % 2 == 0 else 'plaster')
    frame(c, ["LĀSTEKAS"], 'daugava', 'concrete', 'daugava', 'balsam', "SIT LĀSTEKAS NOST", 'amber',
          'balsam', 'carmine', 'plaster')

    def hd(L, d):
        ice, light, edge = (176, 214, 236), (232, 244, 250), (112, 160, 200)
        top = 48
        for x, n, w in [(40, 70, 11), (92, 110, 15), (150, 54, 9), (236, 126, 16), (300, 84, 12), (352, 60, 9),
                        (396, 100, 13)]:
            d.polygon([(x - w - 3, top), (x + w + 3, top), (x, top + n + 6)], fill=INK)
            d.polygon([(x - w, top), (x + w, top), (x, top + n)], fill=ice)
            d.polygon([(x - w * .6, top), (x - w * .1, top), (x - w * .2, top + n * .6)], fill=light)
            d.line([(x + w * .5, top), (x + w * .1, top + n * .5)], fill=edge, width=2)
        d.ellipse([150, 244, 290, 262], fill=dark('balsam', 0.5))
        person(d, 'guard', 220, 196, 4.4, 'amber', 'daugava', shoes='balsam', cap=dark('brick', 0.2))
        # the one coming down on the right gets a fist
        sparkle(d, 246, 118, 22, WHITE)
        for sx, sy, r in [(214, 96, 7), (270, 130, 6), (236, 150, 5)]:
            d.polygon([(sx, sy - r), (sx + r, sy + r), (sx - r, sy + r * .6)], fill=light)
        for sx, sy, r in [(60, 200, 8), (360, 210, 7), (120, 170, 6)]:
            sparkle(d, sx, sy, r, light)
    return finish(c, 'lastekas', hd)


def rita_rosme():
    c = Cv('concrete')
    c.s(0, 0, SW, 8, 'amber')                                      # a morning sky
    c.s(0, 8, SW, 50, 'concrete')                                  # the panel house
    for y in (8, 26, 44):
        c.s(0, y, SW, 1, 'balsam')
    for x in range(0, SW, 24):
        c.s(x, 8, 1, 50, 'balsam')
    for y in (12, 30):
        for x in (5, 29, 53, 77):                                  # windows, some awake
            lit = (x + y) % 3 == 0
            c.s(x, y, 14, 11, 'balsam'); c.s(x + 1, y + 1, 12, 9, 'amber' if lit else 'daugava')
            c.s(x + 7, y + 1, 1, 9, 'plaster')
    c.s(0, 58, SW, 10, 'verdigris'); c.s(0, 57, SW, 1, 'balsam')   # the yard
    c.s(6, 48, 16, 9, 'balsam'); c.s(7, 49, 14, 7, 'brick')        # the radio on a sill
    c.s(9, 51, 5, 3, 'plaster'); c.s(16, 51, 3, 3, 'amber')
    frame(c, ["RĪTA", "ROSME"], 'brick', 'balsam', 'brick', 'plaster', "VINGRO AR PAGALMU", 'amber',
          'balsam', 'carmine', 'plaster')

    def hd(L, d):
        d.ellipse([70, 246, 370, 264], fill=dark('verdigris', 0.5))
        person(d, 'guard', 130, 200, 3.6, 'carmine', 'balsam', shoes='balsam')
        person(d, 'guard', 318, 200, 3.6, 'daugava', 'balsam', shoes='balsam')
        person(d, 'guard', 224, 196, 4.4, 'amber', 'daugava', shoes='balsam', cap=dark('brick', 0.2))
        for sx, sy in [(52, 190), (60, 168), (76, 180)]:           # notes out of the radio
            d.ellipse([sx - 5, sy, sx + 3, sy + 7], fill=INK)
            d.line([(sx + 2, sy + 3), (sx + 2, sy - 12)], fill=INK, width=3)
        for sx, sy, r in [(250, 112, 20), (150, 130, 9), (346, 134, 9)]:
            sparkle(d, sx, sy, r, WHITE)
    return finish(c, 'rita-rosme', hd)


def divans():
    c = Cv('plaster')
    c.s(0, 0, SW, 7, 'concrete')                                   # the stairwell
    c.s(0, 36, SW, 22, 'verdigris'); c.s(0, 35, SW, 1, 'balsam')
    c.s(0, 58, SW, 10, 'concrete'); c.s(0, 57, SW, 1, 'balsam')
    for x in (6, 74):                                              # doors
        c.s(x, 28, 16, 29, 'balsam'); c.s(x + 1, 29, 14, 28, 'brick'); c.s(x + 11, 44, 2, 2, 'amber')
    c.s(47, 7, 1, 12, 'balsam'); c.s(43, 19, 9, 4, 'balsam'); c.s(44, 20, 7, 2, 'amber')    # a lamp
    frame(c, ["DĪVĀNS"], 'brick', 'balsam', 'brick', 'plaster', "NES KOPĀ AUGŠĀ", 'amber',
          'balsam', 'carmine', 'plaster')

    def hd(L, d):
        d.ellipse([60, 246, 380, 264], fill=dark('balsam', 0.5))
        person(d, 'guard', 120, 200, 4.0, 'amber', 'daugava', shoes='balsam')
        person(d, 'guard', 330, 200, 4.0, 'tram', 'balsam', shoes='balsam')
        a, b = (92, 212), (368, 180)                               # the sofa, right end up
        def q(u0, u1, up, dn, colr):
            def at(u, off):
                return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u + off)
            d.polygon([at(u0, up), at(u1, up), at(u1, dn), at(u0, dn)], fill=colr)
        q(-0.01, 1.01, -34, 30, INK)
        q(0, 1, -30, -4, col(dark('carmine', 0.25)))
        q(0, 1, -4, 26, col('brick'))
        q(0, 0.07, -16, 26, col(dark('carmine', 0.25))); q(0.93, 1, -16, 26, col(dark('carmine', 0.25)))
        for i in range(3):
            q(0.10 + i * 0.27, 0.34 + i * 0.27, -12, 6, col('amber'))
        cx, cy = 190, 140                                         # the cat
        d.rectangle([cx - 20, cy - 4, cx + 20, cy + 22], fill=INK)
        d.rectangle([cx - 12, cy - 26, cx + 12, cy - 2], fill=INK)
        d.polygon([(cx - 12, cy - 26), (cx - 12, cy - 38), (cx - 2, cy - 26)], fill=INK)
        d.polygon([(cx + 12, cy - 26), (cx + 12, cy - 38), (cx + 2, cy - 26)], fill=INK)
        d.rectangle([cx - 8, cy - 18, cx - 4, cy - 14], fill=col('amber'))
        d.rectangle([cx + 4, cy - 18, cx + 8, cy - 14], fill=col('amber'))
        d.rectangle([cx + 20, cy + 10, cx + 36, cy + 16], fill=INK)
        sparkle(d, 384, 150, 12, WHITE)
    return finish(c, 'divans', hd)


def mikrins():
    c = Cv('concrete')
    c.s(0, 0, SW, 22, 'tram'); c.s(0, 16, SW, 6, 'amber')          # sky, low sun
    for x, w, h in ((6, 12, 6), (26, 8, 9), (48, 14, 5), (70, 9, 8), (84, 10, 5)):
        c.s(x, 22 - h, w, h, 'daugava')                             # the old town far ahead
    c.s(0, 22, SW, 46, 'concrete')
    for x, colr in ((0, 'brick'), (78, 'verdigris')):               # houses on both sides
        c.s(x, 24, 18, 22, 'balsam'); c.s(x + 1, 25, 16, 21, colr)
        c.s(x + 4, 29, 4, 5, 'daugava'); c.s(x + 10, 29, 4, 5, 'amber')
    frame(c, ["MIKRIŅŠ"], 'amber', 'balsam', 'daugava', 'plaster', "GROZI STŪRI", 'amber',
          'balsam', 'carmine', 'plaster')

    def hd(L, d):
        road = col(dark('concrete', 0.35))
        d.polygon([(196, 92), (228, 92), (420, 272), (4, 272)], fill=road)
        d.line([(196, 92), (4, 272)], fill=WHITE, width=5); d.line([(228, 92), (420, 272)], fill=WHITE, width=5)
        for y0, y1 in ((104, 116), (134, 156), (184, 222)):
            d.line([(212, y0), (212, y1)], fill=WHITE, width=3 + (y0 - 100) // 30)
        x, y, w, h = 150, 132, 124, 124                             # the minibus, from behind
        d.ellipse([x - 8, y + h - 8, x + w + 8, y + h + 10], fill=col(dark('balsam', 0.2)))
        d.rectangle([x - 4, y - 4, x + w + 4, y + h + 2], fill=INK)
        d.rectangle([x, y, x + w, y + h - 6], fill=col('plaster'))
        d.rectangle([x, y + 66, x + w, y + 80], fill=col('amber'))
        d.rectangle([x + 12, y + 12, x + w - 12, y + 56], fill=INK)
        d.rectangle([x + 16, y + 16, x + w - 16, y + 52], fill=col('daugava'))
        for i, hx in enumerate((x + 26, x + 50, x + 78)):           # heads in the window
            d.rectangle([hx, y + 32 - (i % 2) * 4, hx + 14, y + 52], fill=col(lite('plaster', 0.1)))
            d.rectangle([hx, y + 28 - (i % 2) * 4, hx + 14, y + 34 - (i % 2) * 4], fill=INK)
        for lx in (x + 6, x + w - 20):
            d.rectangle([lx, y + 86, lx + 14, y + 100], fill=col('carmine'))
            d.rectangle([lx - 2, y + h - 8, lx + 18, y + h + 6], fill=INK)
        d.rectangle([x + 40, y + 88, x + w - 40, y + 104], fill=INK)
        person(d, 'guard', 366, 212, 2.6, 'carmine', 'balsam', shoes='balsam')    # somebody waving at the kerb
        sparkle(d, 392, 150, 10, WHITE)
    return finish(c, 'mikrins', hd)


if __name__ == "__main__":
    bigs = [f() for f in (tramvajs, balodis, tirgus, piles, kortockam, baravika)]
    sheet = Image.new('RGB', (3 * 480 + 4 * 24, 2 * 640 + 3 * 24), P['balsam'])
    for i, b in enumerate(bigs):
        sheet.paste(b.resize((480, 640), Image.NEAREST), (24 + (i % 3) * 504, 24 + (i // 3) * 664))
    sheet.save(os.path.join(OUT, 'sheet.png'))
    sardze()                               # the seventh poster; the sheet shows the first six
    lastekas()
    rita_rosme()
    divans()
    mikrins()
