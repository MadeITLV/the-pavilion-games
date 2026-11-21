"""Draws every picture Kanāla pīles needs. Usage: python3 make_assets.py OUTDIR

Two kinds of picture, matching the covers:
  * backdrop.png is chunky 8-bit, 320x180, scaled up by the engine in whole steps.
  * everything the player must recognise is a high-definition sprite, drawn for
    a 1280x720 screen (four fine pixels per chunky pixel).
Palette: 90s Riga, the same nine colours the covers use.
"""
import sys, os, math
from PIL import Image, ImageDraw

OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'assets'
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
RIPPLE = lite('tram', 0.6)


def tile(w, h):
    t = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    return t, ImageDraw.Draw(t)


def save(t, name):
    t.save(os.path.join(OUT, name + '.png'))


def capsule(d, a, b, w, c, hi=True):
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


# ------------------------------------------------------------------ ducks
def duck(body='concrete', chest=None, head=None, wing=None, ring=True, beak='amber',
         speculum='tram', tail=INK):
    """A duck facing right, 170x110, sitting in its ripple."""
    chest = dark('brick', 0.35) if chest is None else chest
    head = dark('verdigris', 0.45) if head is None else head
    wing = dark(body, 0.3) if wing is None else wing
    t, e = tile(170, 110)
    e.arc([6, 70, 164, 108], 10, 170, fill=RIPPLE, width=3)
    e.polygon([(24, 62), (2, 46), (10, 66), (4, 76), (30, 78)], fill=tail)
    e.ellipse([18, 44, 136, 98], fill=col(body), outline=INK, width=3)
    e.chord([21, 47, 133, 95], 300, 80, fill=chest)
    e.ellipse([36, 50, 108, 84], fill=wing, outline=INK, width=2)
    if speculum:
        e.polygon([(52, 74), (92, 74), (88, 82), (56, 82)], fill=col(speculum))
        e.line([(52, 73), (92, 73)], fill=WHITE, width=2)
    e.arc([40, 52, 100, 80], 190, 280, fill=lite(body, 0.4), width=3)
    e.polygon([(104, 48), (112, 30), (140, 34), (136, 66)], fill=head, outline=INK, width=3)
    if ring:
        e.line([(108, 56), (136, 60)], fill=WHITE, width=4)
    e.ellipse([104, 6, 146, 46], fill=head, outline=INK, width=3)
    e.arc([110, 10, 136, 36], 190, 280, fill=lite(head, 0.3), width=4)
    e.rounded_rectangle([140, 22, 168, 36], radius=5, fill=col(beak), outline=INK, width=2)
    e.line([(144, 26), (160, 26)], fill=lite(beak, 0.6), width=2)
    e.ellipse([124, 16, 134, 26], fill=INK)
    e.rectangle([126, 18, 128, 20], fill=WHITE)
    return t, e


def make_ducks():
    t, e = duck()
    save(t, 'pile')

    # the fast one: a sweatband and three go-faster stripes
    t, e = duck()
    e.polygon([(107, 12), (143, 8), (145, 16), (106, 20)], fill=P['carmine'], outline=INK, width=2)
    e.polygon([(107, 14), (98, 6), (96, 14), (102, 20)], fill=P['carmine'], outline=INK, width=2)
    for y in (58, 66, 74):
        e.line([(46, y), (96, y)], fill=WHITE, width=3)
    save(t, 'pile_atra')

    # the golden one, in sunglasses
    gold = P['amber']
    t, e = duck(body=gold, chest=dark(gold, 0.15), head=lite(gold, 0.15), wing=dark(gold, 0.22),
                ring=False, beak='brick', speculum=None, tail=dark(gold, 0.4))
    e.rounded_rectangle([112, 13, 144, 27], radius=4, fill=INK)
    e.line([(104, 18), (114, 17)], fill=INK, width=3)
    e.line([(118, 17), (128, 17)], fill=lite('tram', 0.5), width=2)
    for (x, y, r) in ((30, 30, 9), (86, 22, 7), (154, 60, 6)):
        e.polygon([(x, y - r), (x + r * .25, y - r * .25), (x + r, y), (x + r * .25, y + r * .25),
                   (x, y + r), (x - r * .25, y + r * .25), (x - r, y), (x - r * .25, y - r * .25)],
                  fill=lite(gold, 0.7))
    save(t, 'pile_zelta')

    # the rubber one: no detail, a seam, a hopeless stare
    t, e = tile(170, 110)
    y = lite('amber', 0.25)
    e.arc([6, 70, 164, 108], 10, 170, fill=RIPPLE, width=3)
    e.polygon([(30, 58), (12, 40), (40, 50)], fill=y, outline=INK, width=3)
    e.ellipse([20, 44, 134, 100], fill=y, outline=INK, width=3)
    e.ellipse([92, 4, 148, 58], fill=y, outline=INK, width=3)
    e.line([(24, 76), (130, 76)], fill=dark(y, 0.2), width=2)
    e.arc([44, 56, 96, 92], 200, 340, fill=dark(y, 0.25), width=3)
    e.ellipse([100, 10, 122, 26], fill=lite(y, 0.6))
    e.polygon([(142, 26), (168, 32), (142, 42)], fill=P['carmine'], outline=INK, width=3)
    e.ellipse([120, 18, 136, 34], fill=WHITE, outline=INK, width=2)
    e.ellipse([127, 23, 133, 29], fill=INK)
    save(t, 'gumijas_pile')

    # the loaf: a batons with a paper beak and total confidence
    t, e = tile(170, 110)
    crust, crumb = mix(P['amber'], P['brick'], 0.35), lite('amber', 0.55)
    e.arc([6, 70, 164, 108], 10, 170, fill=RIPPLE, width=3)
    e.rounded_rectangle([14, 40, 146, 96], radius=28, fill=crust, outline=INK, width=3)
    e.arc([20, 44, 140, 80], 185, 300, fill=lite(crust, 0.4), width=4)
    for x in (42, 66, 90, 114):
        e.line([(x, 48), (x - 12, 72)], fill=crumb, width=6)
        e.line([(x + 3, 48), (x - 9, 72)], fill=dark(crust, 0.25), width=2)
    e.polygon([(142, 56), (168, 62), (142, 72)], fill=P['amber'], outline=INK, width=3)   # paper beak
    e.line([(132, 50), (146, 60)], fill=lite('plaster', 0.5), width=4)                      # sticky tape
    e.ellipse([116, 46, 136, 66], fill=WHITE, outline=INK, width=2)
    e.ellipse([125, 53, 133, 61], fill=INK)
    save(t, 'batons')


# ------------------------------------------------------------------ swan
def make_swan():
    """The swan is an official: cap, badge and briefcase. 200x200, facing right."""
    t, e = tile(200, 200)
    oy = 10
    w, sh = lite('plaster', 0.6), dark('plaster', 0.18)
    e.arc([4, 144 + oy, 176, 188 + oy], 10, 170, fill=RIPPLE, width=3)
    e.ellipse([8, 96 + oy, 150, 172 + oy], fill=w, outline=INK, width=3)
    e.chord([11, 99 + oy, 147, 169 + oy], 20, 160, fill=sh)
    e.polygon([(20, 124 + oy), (10, 78 + oy), (40, 96 + oy), (50, 70 + oy), (74, 96 + oy),
               (92, 78 + oy), (112, 128 + oy)], fill=w, outline=INK, width=3)
    for a, b in [((36, 104), (46, 128)), ((60, 100), (68, 128)), ((86, 100), (90, 126))]:
        e.line([(a[0], a[1] + oy), (b[0], b[1] + oy)], fill=sh, width=3)
    # briefcase strapped across the back
    case = dark('brick', 0.3)
    e.rounded_rectangle([34, 112 + oy, 96, 152 + oy], radius=5, fill=case, outline=INK, width=3)
    e.arc([52, 100 + oy, 78, 122 + oy], 180, 360, fill=INK, width=4)
    e.rectangle([60, 126 + oy, 70, 134 + oy], fill=P['amber'], outline=INK)
    e.line([(36, 124 + oy), (94, 124 + oy)], fill=dark(case, 0.3), width=2)
    pts = [(128, 124 + oy), (148, 96 + oy), (140, 66 + oy), (128, 44 + oy), (140, 22 + oy)]
    for ww, cc in ((24, INK), (18, w)):
        e.line(pts, fill=cc, width=ww, joint='curve')
        for (x, y) in pts:
            e.ellipse([x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2], fill=cc)
    e.line([(134, 110 + oy), (144, 94 + oy), (136, 68 + oy)], fill=sh, width=4)
    e.ellipse([128, 6 + oy, 160, 36 + oy], fill=w, outline=INK, width=3)
    e.polygon([(156, 16 + oy), (186, 28 + oy), (158, 32 + oy)], fill=P['brick'], outline=INK, width=3)
    e.ellipse([150, 10 + oy, 162, 22 + oy], fill=INK)
    e.ellipse([142, 16 + oy, 150, 24 + oy], fill=INK)
    e.point((144, 18 + oy), fill=WHITE)
    e.line([(138, 12 + oy), (152, 15 + oy)], fill=INK, width=3)                              # stern brow
    # the cap
    cap = P['daugava']
    e.polygon([(124, 14), (128, 0), (160, 0), (164, 14)], fill=cap, outline=INK, width=3)
    e.rectangle([124, 12, 164, 18], fill=P['carmine'], outline=INK, width=2)
    e.polygon([(158, 16), (182, 20), (160, 23)], fill=INK)
    e.ellipse([139, 2, 149, 12], fill=P['amber'], outline=INK)
    save(t, 'gulbis')

    # the fine it writes
    t, e = tile(120, 150)
    e.polygon([(6, 6), (114, 6), (114, 132), (96, 144), (78, 132), (60, 144), (42, 132), (24, 144), (6, 132)],
              fill=lite('plaster', 0.5), outline=INK, width=3)
    for y in (64, 78, 92, 106):
        e.line([(20, y), (100, y)], fill=P['concrete'], width=3)
    e.ellipse([70, 96, 106, 128], outline=P['carmine'], width=4)
    e.line([(78, 112), (98, 112)], fill=P['carmine'], width=4)
    save(t, 'sods')


# ------------------------------------------------------------------ hands
def make_hands():
    """A right hand seen from the player's side, sleeve at the bottom. 220x300."""
    skin = lite('plaster', 0.1)

    def sleeve(d):
        capsule(d, (108, 330), (110, 262), 62, 'carmine')
        d.rectangle([74, 246, 146, 258], fill=INK)
        d.rectangle([77, 248, 143, 256], fill=lite('plaster', 0.4))

    t, d = tile(220, 300)
    sleeve(d)
    capsule(d, (110, 228), (110, 200), 68, skin)
    for (bx, by), (tx, ty) in [((80, 190), (58, 128)), ((100, 182), (92, 104)),
                               ((122, 182), (130, 104)), ((142, 190), (164, 130))]:
        capsule(d, (bx, by), (tx, ty), 19, skin)
    capsule(d, (146, 224), (188, 190), 20, skin)
    d.arc([86, 204, 136, 240], 20, 160, fill=dark(skin, 0.3), width=3)
    save(t, 'roka')

    t, d = tile(220, 300)
    sleeve(d)
    capsule(d, (110, 222), (110, 176), 76, skin)
    for x in (80, 100, 121, 142):
        capsule(d, (x, 150), (x, 168), 20, skin)
        d.line([(x - 7, 176), (x + 7, 176)], fill=dark(skin, 0.3), width=3)
    capsule(d, (146, 214), (116, 196), 22, skin)
    save(t, 'roka_tver')


# ------------------------------------------------------------------ props
def make_props():
    # wicker basket, open at the top
    t, d = tile(260, 200)
    wick, wd = mix(P['amber'], P['brick'], 0.25), dark(mix(P['amber'], P['brick'], 0.25), 0.3)
    d.arc([40, 4, 220, 150], 180, 360, fill=INK, width=18)
    d.arc([40, 4, 220, 150], 180, 360, fill=wd, width=12)
    d.polygon([(14, 82), (246, 82), (222, 192), (38, 192)], fill=wick, outline=INK, width=3)
    for i, y in enumerate(range(96, 190, 16)):
        d.line([(20 + i * 3, y), (240 - i * 3, y)], fill=wd, width=3)
        for x in range(34 + (i % 2) * 14, 232, 28):
            d.line([(x, y - 14), (x, y)], fill=wd, width=3)
    d.rounded_rectangle([6, 70, 254, 92], radius=10, fill=lite(wick, 0.25), outline=INK, width=3)
    save(t, 'grozs')

    # splash
    t, d = tile(200, 160)
    c1, c2 = lite('tram', 0.75), lite('tram', 0.45)
    d.ellipse([20, 104, 180, 150], outline=c2, width=4)
    d.ellipse([50, 116, 150, 142], outline=c1, width=4)
    for ang, ln in ((-90, 80), (-125, 62), (-55, 62), (-155, 40), (-25, 40)):
        a = math.radians(ang)
        x0, y0 = 100 + math.cos(a) * 22, 116 + math.sin(a) * 14
        x1, y1 = 100 + math.cos(a) * ln, 116 + math.sin(a) * ln
        d.line([(x0, y0), (x1, y1)], fill=INK, width=14)
        d.line([(x0, y0), (x1, y1)], fill=c1, width=8)
        d.ellipse([x1 - 9, y1 - 9, x1 + 9, y1 + 9], fill=c1, outline=INK, width=3)
    save(t, 'plunks')

    # a chunk of bread
    t, d = tile(40, 34)
    d.polygon([(4, 12), (18, 2), (36, 10), (34, 28), (12, 32)], fill=lite('amber', 0.55), outline=INK, width=3)
    d.line([(8, 14), (18, 6), (33, 12)], fill=mix(P['amber'], P['brick'], 0.35), width=4)
    save(t, 'maize')

    # the granny who throws it, waist up behind the railing. 150x190
    t, d = tile(150, 190)
    coat = dark('carmine', 0.25)
    capsule(d, (60, 190), (60, 120), 78, coat)                       # body
    capsule(d, (98, 120), (128, 78), 22, coat)                       # throwing arm
    d.ellipse([118, 58, 142, 82], fill=lite('plaster', 0.1), outline=INK, width=3)
    d.ellipse([32, 30, 94, 96], fill=lite('plaster', 0.1), outline=INK, width=3)   # face
    d.chord([26, 22, 100, 92], 170, 370, fill=P['verdigris'], outline=INK, width=3)  # headscarf
    d.polygon([(34, 84), (22, 112), (44, 100)], fill=P['verdigris'], outline=INK, width=3)
    for (x, y) in ((40, 36), (62, 30), (84, 38), (52, 46), (76, 48)):
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=P['plaster'])
    d.ellipse([52, 60, 70, 76], outline=INK, width=3)
    d.ellipse([74, 60, 92, 76], outline=INK, width=3)
    d.line([(70, 67), (74, 67)], fill=INK, width=3)
    d.arc([58, 74, 86, 90], 20, 160, fill=INK, width=3)
    d.rectangle([16, 140, 58, 190], fill=P['amber'], outline=INK, width=3)          # shopping bag
    d.arc([24, 124, 50, 152], 180, 360, fill=INK, width=4)
    save(t, 'vecmamina')

    save(judge(), 'tiesnesis')
    save(judge(blink=True), 'tiesnesis_mirkst')     # animation frame: the judge blinks


def judge(blink=False):
    # the duck that reads the verdict: front view, glasses, paper. 220x240
    t, d = tile(220, 240)
    head, body = dark('verdigris', 0.45), P['concrete']
    d.ellipse([30, 110, 190, 236], fill=body, outline=INK, width=4)
    d.chord([34, 114, 186, 232], 20, 160, fill=dark('brick', 0.35))
    d.rectangle([84, 96, 136, 130], fill=head, outline=INK, width=4)
    d.line([(84, 122), (136, 122)], fill=WHITE, width=6)
    d.ellipse([56, 14, 164, 112], fill=head, outline=INK, width=4)
    d.arc([66, 22, 130, 80], 190, 280, fill=P['verdigris'], width=6)
    d.rounded_rectangle([82, 70, 138, 94], radius=10, fill=P['amber'], outline=INK, width=3)
    d.line([(90, 78), (130, 78)], fill=lite('amber', 0.6), width=3)
    for x in (88, 132):
        d.ellipse([x - 16, 40, x + 16, 70], fill=WHITE, outline=INK, width=4)
        if blink:
            d.ellipse([x - 13, 43, x + 13, 67], fill=head)
            d.line([(x - 11, 57), (x + 11, 57)], fill=INK, width=4)
        else:
            d.ellipse([x - 5, 52, x + 5, 62], fill=INK)
    d.line([(104, 54), (116, 54)], fill=INK, width=4)
    d.polygon([(120, 150), (206, 138), (214, 224), (128, 236)], fill=lite('plaster', 0.5), outline=INK, width=3)
    for i in range(4):
        d.line([(136, 168 + i * 15), (198, 160 + i * 15)], fill=P['concrete'], width=3)
    capsule(d, (60, 170), (124, 190), 22, dark(body, 0.3))
    return t


# ------------------------------------------------------------------ backdrop
def make_backdrop():
    """320x180, chunky. Far bank and railing on top, canal in the middle, our bank below."""
    W, H = 320, 180
    im = Image.new('RGB', (W, H), P['tram'])
    d = ImageDraw.Draw(im)
    # far bank: evening houses, grass, stone wall
    d.rectangle([0, 0, W, 13], fill=P['daugava'])
    x = 0
    heights = [9, 12, 7, 11, 8, 13, 10, 7, 12, 9, 11, 8, 12, 10]
    for i, hgt in enumerate(heights):
        wdt = 18 + (i * 7) % 12
        c = (P['brick'], P['plaster'], P['concrete'], P['amber'])[i % 4]
        d.rectangle([x, 14 - hgt, x + wdt - 2, 14], fill=dark(c, 0.25))
        for wx in range(x + 3, x + wdt - 4, 5):
            for wy in range(16 - hgt, 12, 4):
                d.point((wx, wy), fill=P['amber'] if (wx + wy + i) % 3 else P['balsam'])
        x += wdt
    d.rectangle([0, 14, W, 25], fill=P['verdigris'])
    for bx in (22, 70, 131, 188, 262, 300):
        for ox, r in ((0, 5), (6, 4), (-5, 3)):
            d.ellipse([bx + ox - r, 18 - r, bx + ox + r, 18 + r], fill=dark('verdigris', 0.4))
        d.point((bx - 1, 15), fill=lite('verdigris', 0.3))
    for xx in range(0, W, 12):                                     # railing
        d.rectangle([xx, 20, xx, 26], fill=P['balsam'])
    d.rectangle([0, 20, W, 20], fill=P['balsam'])
    d.rectangle([0, 26, W, 33], fill=P['concrete'])
    d.rectangle([0, 34, W, 34], fill=P['balsam'])
    for xx in range(6, W, 18):
        d.rectangle([xx, 26, xx, 33], fill=dark('concrete', 0.35))
    d.rectangle([0, 35, W, 37], fill=P['daugava'])                 # wall shadow on the water
    # water
    for y in range(42, 150, 6):
        for xx in range((y * 5) % 14, W, 14):
            d.rectangle([xx, y, xx + 4, y], fill=P['daugava'])
    for y in range(45, 150, 12):
        for xx in range((y * 3) % 40, W, 40):
            d.rectangle([xx, y, xx + 2, y], fill=lite('tram', 0.35))
    # our bank: paving and a strip of grass
    d.rectangle([0, 150, W, 151], fill=P['balsam'])
    d.rectangle([0, 152, W, 158], fill=P['concrete'])
    for xx in range(10, W, 22):
        d.rectangle([xx, 152, xx, 158], fill=dark('concrete', 0.35))
    d.rectangle([0, 159, W, H], fill=dark('verdigris', 0.3))
    for xx in range(0, W, 5):
        d.point((xx + (xx // 5) % 3, 161 + (xx * 7) % 15), fill=P['verdigris'])
    im.save(os.path.join(OUT, 'backdrop.png'))


def frames():
    """Only the extra animation frames, already digitized onto the grid that
    tools/digitize_games.py gives the drawn sprites (so no photos are needed).
    Usage: python3 tools/make_assets.py --frames   (needs pillow and numpy)"""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    sys.path.insert(0, os.path.join(root, 'tools'))
    import digitize_games as dg
    import photosprite as ps
    dst = os.path.join(os.path.dirname(here), 'assets')
    for name, im, like in (('tiesnesis_mirkst', judge(blink=True), 'tiesnesis'),):
        cell = dg.cell_for(im.height, dg.HEIGHT['kanala-piles'][like])
        out = dg.fitted(ps.pixelate(dg.fitted(im, dg.canvas_for(im.size, cell)), cell), im.size)
        out.save(os.path.join(dst, name + '.png'), optimize=True)
        print(f'kanala-piles/{name}: drawn, pixel {cell}')


if '--frames' in sys.argv:
    frames()
else:
    make_ducks()
    make_swan()
    make_hands()
    make_props()
    make_backdrop()
    print('ok', sorted(os.listdir(OUT)))
