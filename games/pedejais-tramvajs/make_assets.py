"""Draws every image and sound of Pēdējais tramvajs into assets/.
Run: python3 make_assets.py
High-definition sprites are authored at 4 px per backdrop unit. Backdrops are 320x180.
Palette and figure style follow covers/make_covers.py."""
import math, os, struct, wave
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
os.makedirs(OUT, exist_ok=True)

P = dict(
    balsam=(30, 26, 28), daugava=(36, 54, 79), tram=(63, 111, 168),
    carmine=(158, 43, 53), brick=(200, 85, 61), amber=(226, 163, 58),
    verdigris=(95, 168, 143), concrete=(142, 140, 132), plaster=(239, 230, 207),
)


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
FONT_PATH = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()


def tile(w, h):
    t = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    return t, ImageDraw.Draw(t)


def save(im, name, zoom=1.0):
    if zoom != 1.0:
        im = im.resize((round(im.width * zoom), round(im.height * zoom)), Image.LANCZOS)
    im.save(os.path.join(OUT, name + '.png'))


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


def box(d, xy, fill, r=0, ow=3):
    x0, y0, x1, y1 = xy
    d.rounded_rectangle([x0 - ow, y0 - ow, x1 + ow, y1 + ow], radius=r + ow if r else 0, fill=INK)
    d.rounded_rectangle(xy, radius=r, fill=col(fill))


def oval(d, xy, fill, ow=3):
    x0, y0, x1, y1 = xy
    d.ellipse([x0 - ow, y0 - ow, x1 + ow, y1 + ow], fill=INK)
    d.ellipse(xy, fill=col(fill))


POSES = {
    'run1': dict(el=(-7, -6), hl=(-4, -1), er=(7, -8), hr=(11, -12),
                 kl=(-5, 5), fl=(-10, 8), kr=(5, 5), fr=(7, 12)),
    'run2': dict(el=(-7, -8), hl=(-11, -12), er=(7, -6), hr=(4, -1),
                 kl=(-5, 5), fl=(-7, 12), kr=(5, 5), fr=(10, 8)),
    'jump': dict(el=(-9, -12), hl=(-11, -19), er=(9, -12), hr=(11, -19),
                 kl=(-7, 3), fl=(-5, 8), kr=(7, 3), fr=(5, 8)),
    'squat': dict(el=(-8, -5), hl=(-8, 1), er=(8, -5), hr=(8, 1),
                  kl=(-8, -2), fl=(-6.5, 5), kr=(8, -2), fr=(6.5, 5)),
    'trip': dict(el=(-9, -11), hl=(-13, -15), er=(9, -9), hr=(14, -6),
                 kl=(-6, 4), fl=(-12, 6), kr=(6, 3), fr=(12, 7)),
}


def person(d, pose, ox, oy, u, shirt, pants, shoes='plaster', stripe=None, lean=0.0,
           hare=False, ears='up', scarf=None, dizzy=False):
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
    d.line([(zx, zy), (tx, ty - u)], fill=dark(shirt, 0.4), width=2)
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
        tips = {'up': ((-5.5, -31), (1.5, -32)), 'back': ((-12, -27), (-9, -30)),
                'down': ((-10, -15), (10, -15))}[ears]
        for s_, tip in zip((-1, 1), tips):
            a, b = pt((s_ * 2.2, -20)), pt(tip)
            capsule(d, a, b, round(2.6 * u), skin, hi=False)
            d.line([((a[0] * 2 + b[0]) / 3, (a[1] * 2 + b[1]) / 3), b], fill=mix(skin, P['brick'], 0.5), width=max(2, round(u)))
    d.ellipse([hx - r - 3, hy - r - 3, hx + r + 3, hy + r + 3], fill=INK)
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=skin)
    d.chord([hx - r, hy - r, hx + r, hy + r], 20, 110, fill=dark(skin, 0.18))
    if hare:
        d.arc([hx - r * .7, hy - r * .85, hx + r * .3, hy - r * .1], 190, 280, fill=WHITE, width=3)
        d.polygon([(hx - u, hy + u * 1.6), (hx + u, hy + u * 1.6), (hx, hy + u * 2.6)], fill=P['carmine'])
        d.rectangle([hx - u * .9, hy + u * 3.2, hx + u * .9, hy + u * 4.6], fill=WHITE, outline=INK)
        d.line([(hx, hy + u * 3.2), (hx, hy + u * 4.6)], fill=INK, width=1)
    if scarf:
        d.chord([hx - r - 2, hy - r - 2, hx + r + 2, hy + r + 2], 170, 370, fill=INK)
        d.chord([hx - r, hy - r, hx + r, hy + r], 175, 365, fill=col(scarf))
        for i in range(-3, 4, 2):
            d.ellipse([hx + i * u - 2, hy - r * .6 - 2, hx + i * u + 2, hy - r * .6 + 2], fill=P['plaster'])
        d.polygon([(hx - u, hy + r - 2), (hx + u, hy + r - 2), (hx, hy + r + u * 2)], fill=col(scarf), outline=INK)
    for ex in (-1.7, 1.7):
        if dizzy:
            cx, cy = hx + ex * u, hy + u * 1.4
            d.line([(cx - u * .7, cy - u * .7), (cx + u * .7, cy + u * .7)], fill=INK, width=3)
            d.line([(cx - u * .7, cy + u * .7), (cx + u * .7, cy - u * .7)], fill=INK, width=3)
        else:
            d.rectangle([hx + ex * u - u * .55, hy + u * .7, hx + ex * u + u * .55, hy + u * 2.1], fill=INK)
            d.point((hx + ex * u - u * .3, hy + u * .9), fill=WHITE)
    for ex in (-3.0, 3.0):
        d.ellipse([hx + ex * u - u * .7, hy + u * 2.2, hx + ex * u + u * .7, hy + u * 3.1], fill=mix(skin, P['brick'], .45))
    if not hare:
        d.arc([hx - u * 1.2, hy + u * 1.8, hx + u * 1.2, hy + u * 3.5], 20, 160, fill=INK, width=2)


def star(d, x, y, r, c):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    d.polygon(pts, fill=c, outline=INK)


# ---------------------------------------------------------------- the hare
def hare():
    U = 3.5
    for name, pose, kw in [
        ('zakis_skrien1', 'run1', dict(lean=0.18, ears='back')),
        ('zakis_skrien2', 'run2', dict(lean=0.18, ears='back')),
        ('zakis_lec', 'jump', dict(ears='up')),
        ('zakis_tup', 'squat', dict(ears='down')),
        ('zakis_klup', 'trip', dict(lean=-0.25, ears='up', dizzy=True)),
    ]:
        t, d = tile(136, 170)
        feet = max(POSES[pose]['fl'][1], POSES[pose]['fr'][1]) + 2.2
        oy = 168 - feet * U if pose != 'jump' else 168 - 14.2 * U
        person(d, pose, 68, oy, U, 'carmine', 'carmine', hare=True, stripe='plaster', **kw)
        if pose == 'trip':
            for sx, sy in [(22, 40), (112, 30), (100, 70)]:
                star(d, sx, sy, 9, P['amber'])
        save(t, name)


# ---------------------------------------------------------------- the tram
def tram(passengers=False, face='stern'):
    """The last tram. The passengers in the windows are separate sprites
    (pasazieris1..3) that the game sways on the rails; passengers=True bakes
    them in as before. face: 'stern', 'blink' or 'grin' (the conductor)."""
    w, h = 640, 440
    t, d = tile(w, h)
    x0, y0, x1, y1 = 6, 150, w + 30, 392          # body runs off the right edge
    d.line([(190, y0), (230, 6), (270, y0)], fill=INK, width=6)                # pantograph
    d.line([(204, 6), (256, 6)], fill=INK, width=8)
    d.rounded_rectangle([x0 - 4, y0 - 4, x1, y1 + 4], radius=30, fill=INK)
    d.rounded_rectangle([x0, y0, x1, y1], radius=26, fill=lite('plaster', 0.1))
    d.rectangle([x0 + 14, y0, x1, y0 + 14], fill=P['concrete'])
    d.rectangle([x0, 286, x1, y1 - 16], fill=P['tram'])
    d.rounded_rectangle([x0, y1 - 44, x1, y1], radius=20, fill=P['tram'])
    d.rectangle([x0, 286, x1, 296], fill=P['carmine'])
    d.rectangle([x0, 296, x1, 306], fill=lite('tram', 0.3))
    d.rectangle([x0, y1 - 16, x1, y1], fill=dark('tram', 0.3))
    for i, wx in enumerate(range(x0 + 26, w, 110)):                             # windows
        d.rounded_rectangle([wx, 176, wx + 88, 268], radius=8, fill=INK)
        d.rounded_rectangle([wx + 5, 181, wx + 83, 263], radius=5, fill=P['amber'])
        d.polygon([(wx + 5, 263), (wx + 5, 232), (wx + 44, 181), (wx + 62, 181)], fill=lite('amber', 0.45))
        if i > 0 and passengers:                                                # passengers
            d.ellipse([wx + 30, 214, wx + 58, 242], fill=dark('amber', 0.55))
            d.rounded_rectangle([wx + 22, 238, wx + 66, 264], radius=8, fill=dark('amber', 0.55))
    # the conductor leans out of the back window
    cx, cy = x0 + 62, 226
    box(d, [cx - 30, cy + 22, cx + 30, 264], 'daugava', r=8)
    oval(d, [cx - 24, cy - 26, cx + 24, cy + 26], lite('plaster', 0.1))
    d.chord([cx - 27, cy - 30, cx + 27, cy + 20], 180, 360, fill=INK)
    d.chord([cx - 24, cy - 27, cx + 24, cy + 16], 180, 360, fill=P['daugava'])
    d.rectangle([cx - 30, cy - 8, cx + 14, cy - 2], fill=INK)                   # cap peak, facing back
    d.rectangle([cx - 8, cy - 24, cx + 8, cy - 14], fill=P['amber'], outline=INK)
    for ex in (-14, 2):
        if face == 'stern':
            d.rectangle([cx + ex, cy + 2, cx + ex + 5, cy + 10], fill=INK)
        elif face == 'blink':
            d.rectangle([cx + ex - 1, cy + 6, cx + ex + 6, cy + 8], fill=INK)
        else:                                                                   # squeezed with glee
            d.line([(cx + ex - 1, cy + 9), (cx + ex + 2, cy + 4), (cx + ex + 6, cy + 9)], fill=INK, width=2)
    if face == 'grin':
        d.chord([cx - 17, cy + 8, cx + 5, cy + 24], 0, 180, fill=dark('carmine', 0.3), outline=INK, width=2)
    else:
        d.arc([cx - 16, cy + 8, cx + 4, cy + 22], 200, 340, fill=INK, width=3)  # stern mouth
    oval(d, [cx - 44, cy + 16, cx - 26, cy + 34], lite('plaster', 0.1), ow=3)   # hand on the sill
    # destination board
    box(d, [330, 158, 520, 174], 'balsam', r=3, ow=2)
    d.text((425, 166), 'DEPO', font=font(15), fill=P['amber'], anchor='mm')
    oval(d, [x0 + 6, 316, x0 + 24, 342], 'carmine', ow=3)                       # tail light
    d.rectangle([x0 + 10, 320, x0 + 15, 326], fill=lite('carmine', 0.6))
    box(d, [x0 - 6, 350, x0 + 20, 366], 'concrete', r=4)                        # the handle to grab
    for wx in (x0 + 110, x0 + 400):                                             # wheels
        d.ellipse([wx - 32, y1 - 24, wx + 32, y1 + 40], fill=INK)
        d.ellipse([wx - 23, y1 - 15, wx + 23, y1 + 31], fill=P['concrete'])
        d.ellipse([wx - 8, y1, wx + 8, y1 + 16], fill=INK)
        d.arc([wx - 23, y1 - 15, wx + 23, y1 + 31], 180, 280, fill=lite('concrete', 0.5), width=4)
    return t


FACE_BOX = (40, 216, 96, 256)       # the conductor's face on tramvajs.png, on the 2 px grid


def passenger(kind):
    """A passenger's silhouette against a lit window, 48x60. kind 0 bare head,
    1 a hat, 2 a headscarf with a knot."""
    t, d = tile(48, 60)
    c = dark('amber', 0.55)
    d.ellipse([10, 4, 38, 32], fill=c)
    d.rounded_rectangle([2, 28, 46, 60], radius=8, fill=c)
    if kind == 1:
        d.rectangle([6, 6, 42, 10], fill=c)
        d.rounded_rectangle([12, -2, 36, 8], radius=4, fill=c)
    elif kind == 2:
        d.polygon([(10, 20), (4, 30), (16, 26)], fill=c)
        d.ellipse([6, 0, 42, 26], fill=c)
    return t


def people_frames(digitize=None):
    """The tram (without passengers), the three passengers and the conductor's
    blink and grin faces (crops of the tram at FACE_BOX). digitize, if given,
    turns a drawn sprite into the shipped pixel look."""
    dz = digitize or (lambda im: im)
    out = {'tramvajs': dz(tram())}
    for face in ('blink', 'grin'):
        out['konduktors_' + {'blink': 'mirkst', 'grin': 'smaids'}[face]] = dz(tram(face=face)).crop(FACE_BOX)
    for k in range(3):
        out['pasazieris%d' % (k + 1)] = dz(passenger(k))
    return out


# ---------------------------------------------------------------- things to jump
def puddle(d, x0, y0, x1, y1):
    oval(d, [x0, y0, x1, y1], 'tram')
    d.arc([x0 + 10, y0 + 3, x1 - 24, y1 - 2], 190, 330, fill=lite('tram', 0.6), width=2)
    d.ellipse([x1 - 34, y0 + 7, x1 - 12, y0 + 12], fill=lite('tram', 0.35))


def ground_things():
    t, d = tile(96, 22)
    puddle(d, 3, 3, 92, 18)
    save(t, 'pelke', 1.5)

    t, d = tile(60, 42)                                                         # heap of curb stones
    for (x, y, w) in [(3, 28, 30), (30, 28, 27), (12, 16, 34), (22, 4, 24)]:
        box(d, [x, y, x + w, y + 10], 'concrete', r=2)
        d.line([(x + 2, y + 2), (x + w - 3, y + 2)], fill=lite('concrete', 0.4), width=2)
        d.point((x + 6, y + 6), fill=dark('concrete', 0.4))
    save(t, 'apmale', 1.5)

    t, d = tile(54, 54)                                                         # crate
    d.rectangle([2, 2, 51, 51], fill=INK)
    d.rectangle([5, 5, 48, 48], fill=dark('amber', 0.25))
    for py in (5, 20, 35):
        d.rectangle([5, py, 48, py + 12], fill=dark('amber', 0.12))
        d.line([(5, py), (48, py)], fill=lite('amber', 0.4), width=2)
    d.line([(7, 7), (46, 46)], fill=INK, width=5)
    d.line([(7, 7), (46, 46)], fill=dark('amber', 0.4), width=2)
    for nx, ny in [(8, 8), (44, 8), (8, 44), (44, 44)]:
        d.rectangle([nx, ny, nx + 2, ny + 2], fill=lite('plaster', 0.2))
    save(t, 'kaste', 1.5)

    t, d = tile(104, 48)                                                        # pike in a puddle
    cx = 50
    d.polygon([(cx - 14, 40), (cx - 10, 8), (cx + 2, 2), (cx + 16, 10), (cx + 18, 40)], fill=INK)
    d.polygon([(cx - 10, 40), (cx - 7, 10), (cx + 2, 5), (cx + 13, 12), (cx + 14, 40)], fill=mix(P['verdigris'], P['balsam'], 0.25))
    for sy in (16, 24, 32):
        d.ellipse([cx - 4, sy, cx + 2, sy + 4], fill=lite('verdigris', 0.3))
        d.ellipse([cx + 5, sy + 3, cx + 10, sy + 7], fill=lite('verdigris', 0.3))
    d.polygon([(cx - 9, 10), (cx - 30, 14), (cx - 9, 20)], fill=INK)            # long jaw
    d.polygon([(cx - 9, 12), (cx - 26, 14), (cx - 9, 18)], fill=lite('verdigris', 0.2))
    for tx_ in (-22, -17, -12):
        d.polygon([(cx + tx_, 15), (cx + tx_ + 2, 19), (cx + tx_ + 4, 15)], fill=WHITE)
    d.ellipse([cx - 4, 8, cx + 5, 17], fill=P['amber'], outline=INK)
    d.ellipse([cx - 1, 11, cx + 2, 14], fill=INK)
    puddle(d, 3, 30, 100, 45)
    save(t, 'lidaka', 1.5)

    t, d = tile(60, 60)                                                         # walking chequered bag
    for lx, fx in ((20, 12), (38, 44)):
        capsule(d, (lx, 40), (fx, 52), 6, 'balsam', hi=False)
        box(d, [fx - 7, 50, fx + 7, 56], 'plaster', r=3, ow=2)
    box(d, [6, 10, 54, 42], 'plaster', r=4)
    for gy in range(10, 42, 8):
        for gx in range(6, 54, 8):
            c_ = 'carmine' if (gx + gy) // 8 % 2 else 'tram'
            d.rectangle([gx + 1, gy + 1, min(53, gx + 6), min(41, gy + 6)], fill=mix(P[c_], P['plaster'], 0.15))
    d.arc([16, 0, 44, 22], 180, 360, fill=INK, width=4)
    d.line([(6, 12), (54, 12)], fill=INK, width=2)
    save(t, 'soma', 1.5)


# ---------------------------------------------------------------- things to squat under
HANG_H = 496          # bottom edge: 124 units down, 26 above the ground
WIRE_Y = 148          # the tram wire, 37 units down


def hanging_things():
    t, d = tile(88, HANG_H)                                                     # low sign on chains
    for cx in (16, 72):
        for y in range(WIRE_Y, 404, 12):
            d.ellipse([cx - 4, y, cx + 4, y + 10], outline=INK, width=3)
    box(d, [4, 404, 84, HANG_H - 5], 'carmine', r=5)
    d.rectangle([8, 408, 80, 414], fill=lite('carmine', 0.3))
    d.text((44, 438), 'MAIZE', font=font(19), fill=P['plaster'], anchor='mm')
    d.text((44, 470), 'SLĒGTS', font=font(15), fill=P['amber'], anchor='mm')
    save(t, 'izkartne')

    w = 240                                                                     # washing line
    t, d = tile(w, 624)
    for px in (4, w - 12):
        box(d, [px, 370, px + 8, 620], 'concrete', r=2)
    pts = [(x, 380 + 14 * math.sin(math.pi * (x - 8) / (w - 16))) for x in range(8, w - 7, 4)]
    d.line(pts, fill=INK, width=4)

    def ly(x):
        return 380 + 14 * math.sin(math.pi * (x - 8) / (w - 16))
    # striped shirt
    x = 24
    box(d, [x, ly(x) + 2, x + 52, HANG_H - 30], 'plaster', r=3)
    for sy in range(int(ly(x)) + 10, HANG_H - 34, 12):
        d.rectangle([x + 1, sy, x + 51, sy + 5], fill=P['tram'])
    box(d, [x - 12, ly(x) + 4, x, ly(x) + 40], 'plaster', r=3)
    box(d, [x + 52, ly(x) + 4, x + 64, ly(x) + 40], 'plaster', r=3)
    # tracksuit trousers
    x = 104
    box(d, [x, ly(x) + 2, x + 44, ly(x) + 30], 'carmine', r=2)
    box(d, [x, ly(x) + 26, x + 19, HANG_H - 4], 'carmine', r=2)
    box(d, [x + 25, ly(x) + 26, x + 44, HANG_H - 4], 'carmine', r=2)
    d.line([(x + 3, ly(x) + 6), (x + 3, HANG_H - 8)], fill=P['plaster'], width=2)
    d.line([(x + 41, ly(x) + 6), (x + 41, HANG_H - 8)], fill=P['plaster'], width=2)
    # socks and a towel
    for x in (166, 182):
        box(d, [x, ly(x) + 2, x + 10, ly(x) + 44], 'plaster', r=3)
        box(d, [x, ly(x) + 34, x + 18, ly(x) + 46], 'plaster', r=4)
    x = 204
    box(d, [x, ly(x) + 2, x + 22, HANG_H - 14], 'verdigris', r=2)
    d.rectangle([x, HANG_H - 30, x + 22, HANG_H - 24], fill=P['plaster'])
    for cx in (30, 70, 110, 142, 170, 186, 210):                                # pegs
        d.rectangle([cx, ly(cx) - 5, cx + 4, ly(cx) + 7], fill=P['amber'], outline=INK)
    save(t, 'vela')

    t, d = tile(104, 80)                                                    # gull with a sprat sandwich
    cy = 50
    d.polygon([(40, cy), (4, cy - 46), (30, cy - 30), (58, cy - 4)], fill=INK)
    d.polygon([(42, cy - 2), (10, cy - 38), (32, cy - 24), (54, cy - 6)], fill=P['plaster'])
    d.polygon([(4, cy - 46), (10, cy - 38), (20, cy - 36)], fill=INK)
    d.polygon([(60, cy), (100, cy - 40), (86, cy - 14), (70, cy + 4)], fill=INK)
    d.polygon([(62, cy - 2), (95, cy - 33), (83, cy - 14), (70, cy)], fill=lite('concrete', 0.5))
    oval(d, [30, cy - 12, 84, cy + 16], WHITE)
    oval(d, [14, cy - 14, 42, cy + 10], WHITE)
    d.rectangle([22, cy - 6, 27, cy - 1], fill=INK)
    d.polygon([(16, cy), (0, cy + 4), (16, cy + 8)], fill=P['amber'], outline=INK)
    # the sandwich in its beak: rye bread, egg, a sprat
    box(d, [0, cy + 10, 34, cy + 22], dark('brick', 0.45), r=3, ow=2)
    d.ellipse([4, cy + 6, 16, cy + 14], fill=WHITE, outline=INK)
    d.ellipse([7, cy + 8, 13, cy + 12], fill=P['amber'])
    d.polygon([(14, cy + 8), (32, cy + 5), (38, cy + 2), (36, cy + 12), (32, cy + 10)], fill=dark('amber', 0.3), outline=INK)
    d.line([(64, cy + 16), (60, cy + 26)], fill=P['amber'], width=3)
    d.line([(72, cy + 16), (72, cy + 26)], fill=P['amber'], width=3)
    t = t.resize((156, 120), Image.LANCZOS)
    full, _ = tile(156, HANG_H)
    full.paste(t, (0, HANG_H - 120 + 6), t)
    save(full, 'kaija')

    w = 232                                                                     # moose: squat under the belly
    t, d = tile(w, 624)
    fur, fur2 = dark('brick', 0.55), dark('brick', 0.42)
    for lx in (58, 82, 176, 198):                                               # long legs
        capsule(d, (lx, 470), (lx, 596), 12, fur if lx in (82, 176) else dark(fur, 0.3), hi=False)
        box(d, [lx - 9, 600, lx + 9, 614], 'balsam', r=3, ow=2)
    d.rounded_rectangle([40, 380, 222, HANG_H], radius=44, fill=INK)            # body
    d.rounded_rectangle([44, 384, 218, HANG_H - 4], radius=40, fill=fur2)
    d.chord([44, 384, 218, HANG_H - 4], 20, 160, fill=fur)
    oval(d, [150, 366, 216, 420], fur2)                                         # shoulder hump
    capsule(d, (62, 410), (40, 380), 34, fur2, hi=False)                        # neck, head toward the player
    d.rounded_rectangle([0, 350, 62, 404], radius=20, fill=INK)
    d.rounded_rectangle([4, 354, 58, 400], radius=17, fill=fur2)
    d.rounded_rectangle([0, 376, 30, 408], radius=14, fill=INK)                 # big nose
    d.rounded_rectangle([3, 379, 27, 405], radius=11, fill=fur)
    d.ellipse([7, 392, 12, 398], fill=INK)
    d.rectangle([36, 366, 42, 374], fill=INK)
    d.point((37, 367), fill=WHITE)
    capsule(d, (46, 404), (44, 428), 8, fur, hi=False)                          # bell
    for ax, s_ in ((40, -1), (56, 1)):                                          # antlers
        d.line([(ax, 354), (ax + s_ * 10, 322)], fill=INK, width=9)
        d.line([(ax, 354), (ax + s_ * 10, 322)], fill=lite('concrete', 0.5), width=4)
        d.polygon([(ax + s_ * 4, 328), (ax + s_ * 34, 300), (ax + s_ * 30, 316), (ax + s_ * 40, 318),
                   (ax + s_ * 28, 328), (ax + s_ * 10, 334)], fill=lite('concrete', 0.5), outline=INK)
    save(t, 'alnis')


# ---------------------------------------------------------------- decor and icons
def decor():
    t, d = tile(220, 250)                                                       # tram stop
    box(d, [30, 60, 210, 76], 'tram', r=3)
    for px in (36, 200):
        box(d, [px, 76, px + 6, 246], 'concrete')
    d.rectangle([44, 80, 198, 170], fill=(*lite('tram', 0.5), 60))
    box(d, [50, 196, 190, 206], dark('amber', 0.3), r=2)                        # bench
    for px in (60, 176):
        box(d, [px, 206, px + 6, 246], 'balsam')
    box(d, [8, 30, 14, 246], 'concrete')                                        # sign pole
    oval(d, [-4 + 4, 4, 34, 36], 'amber')
    d.text((18, 20), 'T', font=font(24), fill=INK, anchor='mm')
    save(t, 'pietura')

    t, d = tile(150, 170)                                                       # granny overtaking
    capsule(d, (92, 96), (126, 120), 4, 'balsam', hi=False)                     # trolley handle
    box(d, [112, 96, 146, 150], 'plaster', r=4)
    for gy in range(96, 150, 9):
        for gx in range(112, 146, 9):
            if (gx + gy) // 9 % 2:
                d.rectangle([gx + 1, gy + 1, min(145, gx + 7), min(149, gy + 7)], fill=P['carmine'])
    oval(d, [120, 150, 138, 168], 'balsam')
    person(d, 'run1', 62, 168 - 14.2 * 3.3, 3.3, 'verdigris', 'daugava', shoes='concrete',
           lean=-0.2, scarf='carmine')
    save(t, 'vecmamina')

    t, d = tile(40, 40)                                                         # carrot: one chance left
    d.polygon([(8, 14), (30, 10), (22, 30), (6, 36)], fill=INK)
    d.polygon([(11, 16), (27, 13), (20, 28), (9, 33)], fill=P['brick'])
    d.line([(14, 20), (19, 19)], fill=dark('brick', 0.3), width=2)
    d.line([(13, 26), (17, 25)], fill=dark('brick', 0.3), width=2)
    for tip in ((24, 2), (34, 4), (36, 12)):
        d.line([(28, 12), tip], fill=INK, width=6)
        d.line([(28, 12), tip], fill=P['verdigris'], width=3)
    save(t, 'burkans')


# ---------------------------------------------------------------- 8-bit backdrops, 320 x 180
def token():
    """A talons: the paper tram coupon of the 1990s, punched once."""
    t, d = tile(44, 30)
    box(d, (2, 4, 41, 25), lite('amber', 0.55), r=2)
    d.rectangle((6, 8, 37, 11), fill=col('carmine'))
    d.rectangle((6, 14, 24, 16), fill=dark('amber', 0.2))
    d.rectangle((6, 19, 18, 21), fill=dark('amber', 0.2))
    d.ellipse((29, 15, 35, 21), fill=INK)
    save(t, 'talons')


def backdrops():
    W, H = 320, 180
    far = Image.new('RGBA', (W, H), (*P['balsam'], 255))
    d = ImageDraw.Draw(far)
    for i in range(46):                                                         # stars
        x, y = (i * 97 + 13) % W, (i * 53 + 7) % 78
        d.point((x, y), fill=P['plaster'] if i % 3 else P['concrete'])
    d.ellipse([250, 12, 266, 28], fill=P['plaster'])                            # moon
    d.ellipse([255, 10, 269, 24], fill=P['balsam'])
    sky = dark('daugava', 0.45)
    heights = [96, 92, 100, 88, 94, 84, 98, 90, 86, 96, 92, 100, 90, 94, 88, 98]
    for i, hgt in enumerate(heights):
        d.rectangle([i * 20, hgt, i * 20 + 19, H], fill=sky)
    for sx, top in ((48, 52), (150, 44), (232, 60)):                            # church spires
        d.rectangle([sx - 3, top + 22, sx + 3, 100], fill=sky)
        d.polygon([(sx - 4, top + 22), (sx, top), (sx + 4, top + 22)], fill=sky)
        d.point((sx, top - 1), fill=P['amber'])
    far.save(os.path.join(OUT, 'fons_tali.png'))

    near = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(near)
    blocks = [(4, 70, 58), (66, 52, 44), (114, 78, 70), (190, 60, 50), (246, 84, 70)]
    for bx, by, bw in blocks:
        d.rectangle([bx, by, bx + bw - 1, 146], fill=P['daugava'])
        d.rectangle([bx, by, bx + bw - 1, by + 1], fill=lite('daugava', 0.2))
        for wy in range(by + 6, 132, 9):
            for wx in range(bx + 4, bx + bw - 5, 8):
                lit = (wx * 5 + wy * 3) % 7 < 2
                d.rectangle([wx, wy, wx + 3, wy + 4], fill=P['amber'] if lit else dark('daugava', 0.3))
    d.rectangle([150, 122, 182, 146], fill=P['verdigris'])                      # kiosk
    d.rectangle([148, 119, 184, 122], fill=dark('verdigris', 0.4))
    d.rectangle([154, 127, 178, 137], fill=P['amber'])
    for lx in (98, 238):                                                        # street lamps
        d.rectangle([lx, 96, lx + 1, 146], fill=P['concrete'])
        d.rectangle([lx - 5, 95, lx + 1, 96], fill=P['concrete'])
        d.rectangle([lx - 6, 97, lx - 3, 98], fill=P['amber'])
    d.rectangle([0, 37, W, 37], fill=P['concrete'])                             # tram wire
    near.save(os.path.join(OUT, 'fons_majas.png'))

    st = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    d.rectangle([0, 140, W, 149], fill=dark('concrete', 0.45))                  # track bed
    d.rectangle([0, 143, W, 143], fill=lite('concrete', 0.3))                   # rails
    d.rectangle([0, 147, W, 147], fill=lite('concrete', 0.3))
    for x in range(0, W, 8):
        d.rectangle([x, 144, x + 2, 146], fill=dark('concrete', 0.6))           # sleepers
    d.rectangle([0, 150, W, H], fill=P['concrete'])
    d.rectangle([0, 150, W, 150], fill=P['plaster'])                            # curb edge
    for y in range(154, H, 6):
        for x in range((y % 12) // 2 * 4, W, 16):
            d.rectangle([x, y, x + 7, y], fill=dark('concrete', 0.3))           # paving joints
    st.save(os.path.join(OUT, 'iela.png'))


# ---------------------------------------------------------------- sounds
def tone(name, notes, rate=22050, vol=0.45):
    """notes: list of (frequency Hz, seconds, decay). Square-ish 8-bit bell."""
    frames = bytearray()
    for freq, secs, decay in notes:
        n = int(rate * secs)
        for i in range(n):
            t_ = i / rate
            env = math.exp(-decay * t_)
            v = math.sin(2 * math.pi * freq * t_) + 0.4 * math.sin(2 * math.pi * freq * 2.76 * t_)
            v = max(-1.0, min(1.0, v * 1.5))
            frames += struct.pack('<h', int(v * env * vol * 32767 * 0.6))
    with wave.open(os.path.join(OUT, name + '.wav'), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(bytes(frames))


def sounds():
    tone('zvans', [(1760, 0.22, 9), (1760, 0.45, 6)])                           # ding-ding
    tone('zvans2', [(1760, 0.3, 7), (0.001, 0.25, 1), (1760, 0.8, 4)])          # two polite rings, goodbye
    tone('durvis', [(180, 0.08, 10), (120, 0.25, 12)], vol=0.6)                 # doors thump shut


def frames():
    """Only the tram and its people, already digitized onto the grid that
    tools/digitize_games.py gives the drawn sprites (so no photos are needed).
    Usage: python3 make_assets.py --frames   (needs pillow and numpy)"""
    import sys
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, os.path.join(root, 'tools'))
    import digitize_games as dg
    import photosprite as ps

    def dz(im):
        cell = dg.cell_for(im.height, None)
        return dg.fitted(ps.pixelate(dg.fitted(im, dg.canvas_for(im.size, cell)), cell), im.size)
    for name, im in people_frames(dz).items():
        im.save(os.path.join(OUT, name + '.png'), optimize=True)
        print('pedejais-tramvajs/%s: drawn, digitized' % name)


if __name__ == '__main__':
    import sys
    if '--frames' in sys.argv:
        frames()
    else:
        for name, im in people_frames().items():
            save(im, name)
        hare(); ground_things(); hanging_things(); decor(); token(); backdrops(); sounds()
        print('assets written to', OUT)
