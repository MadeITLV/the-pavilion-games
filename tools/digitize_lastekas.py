#!/usr/bin/env python3
"""Digitized photo pieces for Lāstekas (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_lastekas.py

Writes games/lastekas/assets/:

  fasade.png         the old house's front, an 8-bit lo backdrop (320 x 148, drawn at y = EAVE - 20),
                     a real photographed palace front tinted to plaster, a few windows lit warm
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

FACADE = "test/de1eabb2a3305ef5"            # a palace front under a grey sky, square on
FACADE_BOX = (0.115, 0.885, 0.165, 0.735)
SIZE = (320, 148)                            # EAVE - 20 .. FLOOR
LIT = [(23, 45), (48, 263), (71, 192), (23, 288), (48, 20), (73, 65)]   # (top, left) of the lit panes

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


def facade(sunny=False):
    im = ps.photo(FACADE)
    W, H = im.size
    x0, x1, y0, y1 = FACADE_BOX
    im = im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H))).resize(SIZE, Image.LANCZOS)
    arr = np.array(ImageEnhance.Contrast(im).enhance(1.25)).astype(np.float32)
    lum = _lum(arr) / 255.0
    lum = (lum - np.percentile(lum, 3)) / (np.percentile(lum, 98) - np.percentile(lum, 3))
    if sunny:
        stops = [(70, 40, 34), (150, 92, 52), (214, 150, 80), (240, 196, 124), (252, 232, 186)]
    else:
        # held back a little so the dressed player stands out in front: no pure white, no black
        stops = [(40, 44, 60), (86, 88, 98), (150, 144, 136), (196, 186, 166), (222, 212, 190)]
    graded = _ramp(lum, stops)
    keep = 0.22                                   # a little of the photo's own colour (the gold, the roof)
    arr = graded * (1 - keep) + arr * keep * (graded.mean() / max(1.0, arr.mean()))

    # window panes: the dark blobs of glass. Some are lit, the way the drawn house had them.
    dark = lum < 0.30
    lab, _ = ndimage.label(dark)
    lit = np.zeros(dark.shape, bool)
    for i, sl in enumerate(ndimage.find_objects(lab)):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if 7 <= h <= 22 and 8 <= w <= 17 and any(abs(sl[0].start - r) <= 2 and abs(sl[1].start - c) <= 3 for r, c in LIT):
            lit |= lab == i + 1
    out_im = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    out_im = ps.backdrop(out_im, size=SIZE, colours=20, contrast=1.0, colour=1.0)
    # the lamplight goes in after the palette is cut, in three tones of its own (the glazing bars stay)
    tones = np.array([(176, 100, 36), AMBER, (250, 214, 128)], np.uint8)
    glow = tones[np.clip(((lum - lum[lit].min() if lit.any() else lum) * 9).astype(int), 0, 2)]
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
