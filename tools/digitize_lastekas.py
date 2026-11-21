#!/usr/bin/env python3
"""Digitized photo pieces for Lāstekas (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_lastekas.py

Writes games/lastekas/assets/:

  fasade.png         the old house's front, an 8-bit lo backdrop (320 x 148, drawn at y = EAVE - 20):
                     a photographed Jugendstil apartment house, squared up, its shadow lifted, rebuilt
                     bay by bay to the screen's width and tinted to plaster, a few windows lamplit
  fasade_saule.png   the same front in the sun (the crowd's spell of sunshine, a won round)
  lasteka0..2.png    three icicles cut from photos, each straightened into the cone the game
                     draws (tip at the bottom middle pixel); the game shows the bottom `len` rows
  lasteka0..2_zelts  the same icicles shining gold in the sun
  sniegs.png         a lump of photographed snow, the heap the caretaker shovels down
  cepure0..1.png     a knitted hat in two colours, stacked on the player's head as lives

All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os

import numpy as np
from PIL import Image, ImageEnhance
from scipy import ndimage

import photosprite as ps
from digitize_games import crop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "games", "lastekas", "assets")

PLASTER = (239, 230, 207)
CONCRETE = (142, 140, 132)
DAUGAVA = (36, 54, 79)
AMBER = (226, 163, 58)
BRICK = (200, 85, 61)
VERDIGRIS = (95, 168, 143)
BALSAM = (30, 26, 28)

# a Jugendstil apartment house in Trondheim, four storeys over shops, in winter
FACADE = "test/f8b4d5b258970b00"
# its front as photographed from the pavement (looking up, so it narrows): top left, top right,
# bottom right, bottom left, in photo pixels. The top edge runs above the cornice, into the roof the
# game draws over it; the bottom edge is the foot of the wall.
FACADE_QUAD = [(159, 30), (852, 30), (937, 590), (81, 590)]
FRONT = (856, 602)                           # the front squared up, in photo pixels
# the squared-up front in bays, (x0, x1): the left wing, the stair gable, the right wing, and one
# bay of the left wing (an arched shop window under two windows) to widen the house to the screen
# The right wing lies half in the sun and half under a tree's shadow; the left wing, wholly in shade,
# lifts evenly, so it stands mirrored for the right wing too ("_m": mirrored).
BAYS = {"wing_l": (12, 385), "gable": (385, 530), "bay": (180, 380)}
STREET = ["bay", "wing_l", "gable", "wing_l_m", "bay_m", "bay_m"]
# the stair gable's shadow, drawn by hand (x0, x1, y_from): its edge zigzags over plain plaster,
# where lifting sunlit plaster too does no harm
GABLE_SHADE = [(385, 415, 250), (415, 530, 354)]
STAIR_SRC, STAIR_DST = (415, 152, 530, 232), (415, 274)
SIZE = (320, 148)                            # EAVE - 20 .. FLOOR
# windows lit behind their lace curtains, (x0, y0, x1, y1) in lo pixels of the finished backdrop
LIT = [(64, 58, 82, 74), (122, 30, 134, 46), (207, 87, 219, 104), (274, 58, 288, 74), (32, 87, 43, 104),
       (297, 30, 309, 46)]

# icicles: (photo, crop box) of one icicle each; the crop runs from its root to its tip
ICICLES = [
    ("validation/a3623d61abcc8fb9", (0.60, 0.665, 0.0, 0.82)),
    ("validation/a3623d61abcc8fb9", (0.345, 0.41, 0.0, 0.75)),
    ("test/d8db7f5a7bbba0d8", (0.38, 0.68, 0.0, 0.79)),
]
ICE_LEN = 34                                 # lo units: longer than any icicle grows (rules.FULL is 20..32)
ICE_CELL = 2                                 # sprite pixels per digitized pixel (4 per lo unit)
SNOW = ("test/66f893feb1a13409", (0.16, 0.92, 0.30, 0.80))
HAT = ("test/991af141ad5e7af3", (0.25, 0.83, 0.08, 0.93))


def out(name):
    return os.path.join(OUT, name + ".png")


def _lum(arr):
    return arr[..., :3].astype(np.float32) @ np.array([0.3, 0.55, 0.15], np.float32)


def _ramp(lum, stops):
    """Map 0..1 brightness onto a list of palette colours."""
    stops = np.array(stops, np.float32)
    t = np.clip(lum, 0, 1) * (len(stops) - 1)
    i = np.clip(np.floor(t).astype(int), 0, len(stops) - 2)
    f = (t - i)[..., None]
    return stops[i] * (1 - f) + stops[i + 1] * f


def _perspective(src, dst):
    """Coefficients for PIL's PERSPECTIVE transform taking output corners dst to photo corners src."""
    a, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return tuple(np.linalg.solve(np.array(a, float), np.array(b, float)))


def _unshade(im):
    """The low sun throws the next house's shadow over half the front. Find the shaded plaster
    (bluish and dim against the sunlit white), refine its edge pixel by pixel and lift it to the
    sunlit tone, band by band (the shop floor is painted darker than the flats above)."""
    from PIL import ImageFilter
    arr = np.array(im).astype(np.float32)
    sm = np.array(im.filter(ImageFilter.MedianFilter(5))).astype(np.float32)
    lum = sm.mean(-1)
    plaster = (sm.max(-1) - sm.min(-1) < 40) & (lum > 45)
    shaded = plaster & (sm[..., 2] - sm[..., 0] > 6) & (lum < 200)
    sunlit = plaster & ~shaded
    frac = ndimage.uniform_filter(shaded.astype(np.float32), 41) / np.maximum(
        1e-3, ndimage.uniform_filter(plaster.astype(np.float32), 41))
    coarse = ndimage.binary_closing(ndimage.binary_opening(frac > 0.5, iterations=3), iterations=6)
    near = ndimage.binary_dilation(coarse, iterations=22)
    mask = ndimage.binary_erosion(coarse, iterations=18) | (near & (shaded | ~plaster))
    mask = ndimage.binary_fill_holes(ndimage.binary_closing(ndimage.binary_opening(mask, iterations=2), iterations=3))
    for x0, x1, y0 in GABLE_SHADE:
        mask[:, x0:x1] = False
        mask[y0:, x0:x1] = True
    shop = round(im.height * 0.70)
    for y0, y1 in ((0, shop), (shop, im.height)):
        band = np.zeros_like(mask)
        band[y0:y1] = True
        gain = np.median(arr[band & ~mask & sunlit], 0) / np.median(arr[band & mask & shaded], 0)
        arr[band & mask] *= gain
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def front():
    """The house front squared up, its shadow lifted, the tram wires taken out, rebuilt bay by bay
    to the screen's width and shrunk to lo pixels."""
    im = ps.photo(FACADE)
    w, h = FRONT
    im = im.transform(FRONT, Image.PERSPECTIVE, _perspective(FACADE_QUAD, [(0, 0), (w, 0), (w, h), (0, h)]),
                      Image.BICUBIC)
    # a junction box of the tram wires hangs over the lowest stair windows: the pair above stands in
    im.paste(im.crop(STAIR_SRC), STAIR_DST)
    im = _unshade(im)
    # the wires across the front: thin dark lines on light plaster, closed over upright
    arr = np.array(im)
    closed = ndimage.grey_closing(arr, size=(7, 1, 1))
    wire = (_lum(closed) - _lum(arr) > 30) & (_lum(closed) > 150)
    arr[wire] = closed[wire]
    im = Image.fromarray(arr)
    parts = []
    for b in STREET:
        x0, x1 = BAYS[b.removesuffix("_m")]
        part = im.crop((x0, 0, x1, h))
        parts.append(part.transpose(Image.FLIP_LEFT_RIGHT) if b.endswith("_m") else part)
    street = Image.new("RGB", (sum(p.width for p in parts), h))
    x = 0
    for p in parts:
        street.paste(p, (x, 0))
        x += p.width
    k = SIZE[1] / h
    need = round(SIZE[0] / k)
    gable = sum(p.width for p in parts[:STREET.index("gable")]) + (BAYS["gable"][1] - BAYS["gable"][0]) // 2
    x0 = max(0, min(street.width - need, gable - need // 2))      # the stair gable behind the player
    return street.crop((x0, 0, x0 + need, h)).resize(SIZE, Image.LANCZOS)


def facade(sunny=False):
    im = front()
    arr = np.array(ImageEnhance.Contrast(im).enhance(1.25)).astype(np.float32)
    lum = _lum(arr) / 255.0
    lum = (lum - np.percentile(lum, 3)) / (np.percentile(lum, 98) - np.percentile(lum, 3))
    # the windows stand out against the wall around them (local contrast), the wall's own light evened
    base = ndimage.gaussian_filter(lum, 4)
    lum = (0.36 + base * 0.5 + (lum - base) * 2.0).clip(0, 1)
    if sunny:
        stops = [(70, 40, 34), (150, 92, 52), (214, 150, 80), (240, 196, 124), (252, 232, 186)]
    else:
        # held back a little so the dressed player stands out in front: no pure white, no black
        stops = [(40, 44, 60), (86, 88, 98), (150, 144, 136), (196, 186, 166), (222, 212, 190)]
    graded = _ramp(lum, stops)
    keep = 0.22                                   # a little of the photo's own colour (the gold, the roof)
    arr = graded * (1 - keep) + arr * keep * (graded.mean() / max(1.0, arr.mean()))

    # a few windows lamplit: their pale curtains glow, the frames and bars stay dark
    lit = np.zeros(lum.shape, bool)
    shade = np.zeros(lum.shape)                   # 0..1 through each lit window, darkest to lightest
    for x0, y0, x1, y1 in LIT:
        win = lum[y0:y1, x0:x1]
        lit[y0:y1, x0:x1] = win > 0.45
        shade[y0:y1, x0:x1] = (win - 0.45) / max(1e-3, win.max() - 0.45)
    out_im = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    out_im = ps.backdrop(out_im, size=SIZE, colours=20, contrast=1.0, colour=1.0)
    # the lamplight goes in after the palette is cut, in three tones of its own (the glazing bars stay)
    tones = np.array([(150, 84, 34), AMBER, (250, 214, 128)], np.uint8)
    glow = tones[np.clip((shade * 3).astype(int), 0, 2)]
    px = np.array(out_im)
    px[lit] = glow[lit]
    out_im = Image.fromarray(px)
    out_im.save(out("fasade_saule" if sunny else "fasade"))


def cone_mask(w, h):
    """The cone the game draws: full width at the top, one pixel at the bottom middle."""
    m = np.zeros((h, w), bool)
    cx = (w - 1) / 2
    for y in range(h):
        half = (w / 2) * (1 - y / h) ** 0.9
        m[y, round(cx - half + 0.5):round(cx + half + 0.5)] = True
    m[h - 1, :] = False
    m[h - 1, int(cx)] = True
    return m


def straighten(cut):
    """Each row of the real icicle (its opaque span in the cut-out) stretched to the cone's width."""
    arr = np.array(cut)
    a = arr[..., 3] > 60
    rows = np.where(a.any(1))[0]
    top, bot = rows[0], rows[-1]
    spans = []
    for y in range(top, bot + 1):
        xs = np.where(a[y])[0]
        spans.append((xs[0], xs[-1] + 1) if len(xs) else None)
    # rows the cut-out lost borrow the nearest found span
    last = next(s for s in spans if s)
    for i, s in enumerate(spans):
        if s is None or s[1] - s[0] < 2:
            spans[i] = last
        last = spans[i]
    rgb = arr[top:bot + 1, :, :3]
    wide = 64
    flat = np.zeros((len(spans), wide, 3), np.uint8)
    for i, (l, r) in enumerate(spans):
        row = Image.fromarray(rgb[i:i + 1, l:r]).resize((wide, 1), Image.BILINEAR)
        flat[i] = np.array(row)[0]
    return Image.fromarray(flat)


def icicle(ref, box, gold=False):
    cut = ps.cutout(crop(ps.photo(ref), box, pad=0.02))
    flat = straighten(cut)
    h = ICE_LEN * 4 // ICE_CELL                  # digitized pixels tall
    w = round((4 + 0.22 * ICE_LEN) * 4 / ICE_CELL) | 1     # odd, so the tip sits on the middle column
    small = ImageEnhance.Contrast(flat.resize((w, h), Image.BOX)).enhance(1.5)
    arr = np.array(small).astype(np.float32)
    lum = _lum(arr) / 255.0
    lum = (lum - lum.min()) / max(1e-6, lum.max() - lum.min())
    if gold:
        stops = [(150, 96, 30), (222, 160, 56), (244, 208, 96), (252, 238, 180)]
    else:
        stops = [(96, 140, 186), (150, 196, 226), (200, 228, 242), (246, 252, 255)]
    col = _ramp(lum, stops)
    m = cone_mask(w, h)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = col.clip(0, 255)
    rgba[..., 3] = np.where(m, 255, 0)
    # darker rim down both edges, so it reads in front of the pale plaster
    edge = m & ~ndimage.binary_erosion(m, structure=np.array([[0, 0, 0], [1, 1, 1], [0, 0, 0]], bool))
    rim = (72, 112, 160) if not gold else (132, 80, 24)
    rgba[edge, :3] = rim
    rgba[h - 1, w // 2, :3] = rim
    im = ps.reduce_colours(Image.fromarray(rgba), 8, dither=False)
    return im.resize((w * ICE_CELL, h * ICE_CELL), Image.NEAREST)


def snow_lump():
    ref, box = SNOW
    cut = ps.largest_part(ps.cutout(crop(ps.photo(ref), box)))
    bb = cut.getbbox()
    cut = cut.crop(bb)
    cut = cut.resize((cut.width * 2, cut.height // 2), Image.LANCZOS)        # squat: a heap, not a figure
    arr = np.array(cut).astype(np.float32)
    h, w = arr.shape[:2]
    # a heap: the photo's ragged edge, inside a dome; lit from above, blue in its shadow
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dome = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h) / h) ** 2 <= 1.0
    alpha = np.where(dome & (arr[..., 3] > 100), 255, 0)
    lum = _lum(arr) / 255.0
    lum = (lum - np.percentile(lum, 2)) / max(1e-6, np.percentile(lum, 99) - np.percentile(lum, 2))
    lum = lum * 0.65 + (1 - yy / h) * 0.45 - 0.08
    col = _ramp(lum, [(88, 104, 140), (150, 170, 204), (206, 218, 236), (244, 248, 252)])
    arr[..., :3] = col
    arr[..., 3] = alpha
    rgb = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    # drawn 70 lo wide: 280 sprite pixels
    return ps.digitize(rgb, (288, 104), (280, 96), colours=10, cell=2, anchor="bottom", rim=False,
                       contrast=1.1, colour=1.0)


def hat(tone):
    ref, box = HAT
    cut = ps.largest_part(ps.cutout(crop(ps.photo(ref), box)))
    arr = np.array(cut).astype(np.float32)
    lum = _lum(arr) / 255.0
    lo, hi = np.percentile(lum[arr[..., 3] > 100], (2, 98))
    lum = (lum - lo) / max(1e-6, hi - lo)
    dark = tuple(int(c * 0.35) for c in tone)
    lite = tuple(min(255, int(c * 1.35 + 30)) for c in tone)
    arr[..., :3] = _ramp(lum, [dark, tone, lite])
    # drawn 16 lo wide
    return ps.digitize(Image.fromarray(arr.clip(0, 255).astype(np.uint8)), (72, 48), (68, 44), colours=8,
                       cell=2, anchor="bottom", contrast=1.3, colour=1.0)


def main():
    os.makedirs(OUT, exist_ok=True)
    facade()
    facade(sunny=True)
    for i, (ref, box) in enumerate(ICICLES):
        icicle(ref, box).save(out(f"lasteka{i}"))
        icicle(ref, box, gold=True).save(out(f"lasteka{i}_zelts"))
    snow_lump().save(out("sniegs"))
    hat((150, 52, 44)).save(out("cepure0"))
    hat((52, 112, 96)).save(out("cepure1"))
    for f in sorted(os.listdir(OUT)):
        print(f, Image.open(os.path.join(OUT, f)).size, os.path.getsize(os.path.join(OUT, f)), "bytes")


if __name__ == "__main__":
    main()
