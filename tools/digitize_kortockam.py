#!/usr/bin/env python3
"""Photographed scenery for Uz kortočkām (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_kortockam.py

Writes lo-resolution layers (one pixel = one lo pixel) into games/uz-kortockam/assets,
all graded to the game's dusk and reduced to a few colours:

  bloks.png        the panel block on the left (76 x 92), windows dark
  bloks_lit.png    the same block with every window lit; the game copies lit flats out of it
  paviljoni.png    the three arched market pavilions (320 x 100, transparent around them):
                   painted metal sheet for the body, a glazed iron fan for the windows
  tramvajs.png     a side-on tram, cut out, repainted in the game's tram blue (150 x 40)
  iela.png         cobbles with tram rails in them, the street and pavement (320 x 46)

All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

import photosprite as ps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "games", "uz-kortockam", "assets")

BALSAM = (30, 26, 28)
DAUGAVA = (36, 54, 79)
TRAM = (63, 111, 168)
AMBER = (226, 163, 58)
VERDIGRIS = (95, 168, 143)
CONCRETE = (142, 140, 132)
PLASTER = (239, 230, 207)
CARMINE = (158, 43, 53)

FACADE = "test/bd8d71023f70c98e"     # tiled panel block with loggias
TRAM_PHOTO = "test/a70fbefc3c442f3e"  # side-on tram
COBBLES = "validation/35ef0e05052d6c63"  # cobbled street with rails
METAL = "test/e3f53cfb932ebb82"      # weathered painted metal sheet
GLAZING = "test/dc34490c5dbef787"    # a glazed iron arch over a station


def arr(im):
    return np.asarray(im.convert("RGB")).astype(np.float32)


def img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def lum(a):
    return a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11


def ramp(t, stops):
    """Map 0..1 onto a list of colours (a gradient map)."""
    t = np.clip(t, 0, 1) * (len(stops) - 1)
    i = np.clip(np.floor(t).astype(int), 0, len(stops) - 2)
    f = (t - i)[..., None]
    s = np.array(stops, np.float32)
    return s[i] * (1 - f) + s[i + 1] * f


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def quant(im, colours, dither=False):
    rgba = im.convert("RGBA")
    return ps.reduce_colours(rgba, colours, dither)


# ------------------------------------------------------------------ block --
def block():
    im = ps.photo(FACADE)
    W, H = im.size
    im = im.crop((int(W * 0.17), int(H * 0.39), int(W * 0.86), H))        # two storeys of sections
    im = im.filter(ImageFilter.UnsharpMask(2, 80, 2))
    small = arr(im.resize((76, 92), Image.LANCZOS))
    L = lum(small) / 255.0
    sat = (small.max(-1) - small.min(-1)) / 255.0
    blue = (small[..., 2] - small[..., 0]) / 255.0
    # the white tiles go dusk concrete, the blue balcony fronts a cold slate, glass and shadow near black
    wall = ramp(L, [BALSAM, mix(DAUGAVA, BALSAM, 0.45), DAUGAVA, mix(DAUGAVA, CONCRETE, 0.5)])
    slate = ramp(L, [BALSAM, mix(DAUGAVA, BALSAM, 0.2), mix(DAUGAVA, TRAM, 0.45)])
    k = np.clip(blue * 4 - 0.2, 0, 1)[..., None]
    dark = wall * (1 - k) + slate * k
    # windows: whatever is darker than the tiles around it, in window-sized pieces
    # (the long shadows under the balconies are thin and wide, and are left alone)
    from scipy import ndimage
    local = np.asarray(img(L[..., None].repeat(3, -1) * 255).filter(ImageFilter.BoxBlur(3)))[..., 0] / 255.0
    win = np.clip((local - L) * 7, 0, 1) * (1 - k[..., 0])
    lab, n = ndimage.label(win > 0.3)
    panes = np.zeros(L.shape, bool)
    for i, sl in enumerate(ndimage.find_objects(lab)):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if 3 <= h <= 8 and 2 <= w <= 16 and w <= h * 4:
            panes[sl[0].start:sl[0].stop, sl[1].start:sl[1].stop] = True
    # the loggias: the warm yellow recesses behind the balcony fronts, glazed doors and all
    warm = np.clip((small[..., 0] - small[..., 2]) / 255.0 * 4 - 0.1, 0, 1) * (1 - k[..., 0])
    lab, n = ndimage.label(ndimage.binary_closing(warm > 0.3))
    for sl in ndimage.find_objects(lab):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if 3 <= h <= 10 and 5 <= w <= 18:
            panes[sl[0].start + 1:sl[0].stop, sl[1].start + 1:sl[1].stop - 1] = True
    panes[:4] = False                       # nothing in the roof edge
    winm = panes[..., None]
    dark = np.where(winm, ramp(L * 0.6, [BALSAM, mix(BALSAM, DAUGAVA, 0.6)]), dark)
    lit = np.where(winm, ramp(L, [mix(AMBER, CARMINE, 0.35), AMBER, mix(AMBER, PLASTER, 0.5)]), dark)
    a = quant(img(dark), 10)
    b = quant(img(lit), 12)
    a.convert("RGB").save(os.path.join(OUT, "bloks.png"))
    b.convert("RGB").save(os.path.join(OUT, "bloks_lit.png"))


# -------------------------------------------------------------- pavilions --
PAV_X = (84, 164, 244)      # lo x of each pavilion's left edge (as drawn before)
PAV_TOP = 51                # lo y the layer is blitted at


def pavilions():
    w, h = 320, 100
    metal = ps.photo(METAL)
    ma = arr(metal.resize((160, 100), Image.LANCZOS))
    ma = np.concatenate([ma, ma[:, ::-1]], 1)                              # 320 wide, seamless enough
    ml = lum(ma) / 255.0
    rust = np.clip((ma[..., 0] - ma[..., 2]) / 255.0 * 2.5, 0, 1)
    body = ramp(ml * 0.85 + 0.1, [mix(VERDIGRIS, BALSAM, 0.75), mix(VERDIGRIS, BALSAM, 0.5),
                                  mix(VERDIGRIS, DAUGAVA, 0.25), mix(VERDIGRIS, PLASTER, 0.1)])
    rusty = ramp(ml, [mix(CARMINE, BALSAM, 0.6), mix((150, 90, 50), VERDIGRIS, 0.3)])
    body = body * (1 - rust[..., None] * 0.55) + rusty * (rust[..., None] * 0.55)

    glass = ps.photo(GLAZING)
    G = glass.size
    glass = glass.crop((int(G[0] * 0.30), int(G[1] * 0.035), int(G[0] * 0.70), int(G[1] * 0.27)))
    ga = arr(glass.resize((28, 42), Image.LANCZOS))
    gl = lum(ga) / 255.0
    gl = np.clip((gl - np.percentile(gl, 5)) / (np.percentile(gl, 97) - np.percentile(gl, 5)), 0, 1)
    pane = {False: ramp(gl, [BALSAM, mix(DAUGAVA, BALSAM, 0.2), mix(DAUGAVA, CONCRETE, 0.45), mix(CONCRETE, PLASTER, 0.4)]),
            True: ramp(gl * 0.8, [mix(BALSAM, CARMINE, 0.3), mix(AMBER, CARMINE, 0.4), AMBER, mix(AMBER, PLASTER, 0.3)])}

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for i, x0 in enumerate(PAV_X):
        shade = 0.88 if i == 1 else 1.0
        y = 0
        rim = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(rim)
        d.ellipse((x0 - 1, y, x0 + 81, y + 98), fill=255)
        inner = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(inner)
        d.ellipse((x0, y + 1, x0 + 80, y + 97), fill=255)
        d.rectangle((x0, y + 49, x0 + 80, y + 83), fill=255)
        rim_im = Image.new("RGBA", (w, h), (*BALSAM, 255))
        out.paste(rim_im, (0, 0), rim)
        # body: the metal sheet, darker toward the ground, lit a little at the crown
        rows = np.linspace(0, 1, h)[:, None, None]
        b = body * shade * (1.08 - rows * 0.35)
        out.paste(quant(img(b), 14), (0, 0), inner)
        # the arched window: rim, then the glazed fan
        wx, wy = x0 + 24, y + 13
        win_rim = Image.new("L", (w, h), 0)
        ImageDraw.Draw(win_rim).ellipse((wx, wy, wx + 32, wy + 46), fill=255)
        out.paste(Image.new("RGBA", (w, h), (*BALSAM, 255)), (0, 0), win_rim)
        wm = Image.new("L", (28, 42), 0)
        ImageDraw.Draw(wm).ellipse((0, 0, 27, 41), fill=255)
        out.paste(quant(img(pane[i == 1]), 6), (wx + 2, wy + 2), wm)
    out.save(os.path.join(OUT, "paviljoni.png"))     # each part has its own few colours


# ------------------------------------------------------------------ tram --
def tram():
    im = ps.photo(TRAM_PHOTO)
    W, H = im.size
    body = im.crop((0, int(H * 0.43), int(W * 0.94), int(H * 0.79)))    # roof to wheels, poles left out
    cut = np.asarray(ps.cutout(body)).copy()
    from scipy import ndimage
    solid = cut[..., 3] > 100
    filled = ndimage.binary_fill_holes(solid)
    hh, bw = solid.shape
    rows = np.arange(hh)[:, None] / hh
    band = (rows > 0.2) & (rows < 0.48)
    holes = filled & ~solid
    # rembg sees through the windows: put the panes back
    cut[..., 3] = np.where(filled, 255, cut[..., 3])
    # the photo cuts the tram off on the left: give it a cab end, the right end mirrored
    end = int(bw * 0.085)
    cut[:, :end] = cut[:, bw - end:][:, ::-1]
    holes[:, :end] = holes[:, bw - end:][:, ::-1]
    cut = np.asarray(ps.largest_part(Image.fromarray(cut)))
    c = cut.astype(np.float32)
    rgb, al = c[..., :3], c[..., 3]
    L = lum(rgb) / 255.0
    green = np.clip((rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])) / 255.0 * 5, 0, 1)
    cream = np.clip((rgb[..., 0] - rgb[..., 2]) / 255.0 * 3, 0, 1) * np.clip(L * 2 - 0.6, 0, 1)
    paint = ramp(L * 1.6, [mix(TRAM, BALSAM, 0.65), TRAM, mix(TRAM, PLASTER, 0.35)])
    top = ramp(L, [mix(PLASTER, BALSAM, 0.7), mix(PLASTER, CONCRETE, 0.5), PLASTER])
    roof = ramp(L, [BALSAM, mix(CONCRETE, BALSAM, 0.4), CONCRETE])
    dusk = ramp(L, [BALSAM, mix(DAUGAVA, BALSAM, 0.2), mix(DAUGAVA, CONCRETE, 0.5), mix(CONCRETE, PLASTER, 0.6)])
    out = dusk
    out = out * (1 - cream[..., None]) + top * cream[..., None]
    out = out * (1 - green[..., None]) + paint * green[..., None]
    out = np.where((rows < 0.15)[..., None].repeat(bw, 1), roof, out)
    # the glass: the saloon lit up for the evening, people and seats dark against it
    glass = band & (holes | ((cream < 0.15) & (green < 0.3) & (L < 0.4)))
    out[glass] = ramp(1 - L[glass] * 0.8, [mix(BALSAM, DAUGAVA, 0.4), mix(AMBER, BALSAM, 0.35),
                                           mix(AMBER, PLASTER, 0.25)])
    out[holes] = mix(AMBER, BALSAM, 0.15)
    rgba = np.dstack([out, al])
    t = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8))
    t = t.crop(t.getchannel("A").point(lambda v: 255 if v > 100 else 0).getbbox())
    t = t.resize((150, 38), Image.LANCZOS)
    t = ps.reduce_colours(t, 16, dither=False)
    t = ps.outline(Image.fromarray(np.pad(np.asarray(t), ((1, 1), (0, 0), (0, 0)))), BALSAM)
    t.save(os.path.join(OUT, "tramvajs.png"))


# ---------------------------------------------------------------- street --
def street():
    im = ps.photo(COBBLES)
    W, H = im.size
    im = im.crop((0, int(H * 0.84), W, H))
    im = im.resize((320, 46), Image.LANCZOS)
    a = arr(im)
    L = lum(a) / 255.0
    L = (L - np.percentile(L, 3)) / max(1e-3, np.percentile(L, 99) - np.percentile(L, 3))
    rows = np.linspace(0, 1, 46)[:, None]
    # far rails band a touch lighter (wet stone catching the last light), the near pavement darker
    L = L * (0.75 - rows * 0.3) + 0.03
    s = ramp(L, [BALSAM, mix(BALSAM, DAUGAVA, 0.55), mix(DAUGAVA, CONCRETE, 0.3), mix(DAUGAVA, CONCRETE, 0.65)])
    quant(img(s), 8, dither=True).convert("RGB").save(os.path.join(OUT, "iela.png"))


def main():
    block()
    pavilions()
    tram()
    street()
    for n in ("bloks", "bloks_lit", "paviljoni", "tramvajs", "iela"):
        p = os.path.join(OUT, n + ".png")
        print(n, Image.open(p).size, os.path.getsize(p), "bytes")


if __name__ == "__main__":
    main()
