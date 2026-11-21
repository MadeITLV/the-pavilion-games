#!/usr/bin/env python3
"""Kanāla pīles' canal scenery from photographs (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_canal.py [--preview OUT.png]

Writes two lo layers next to the game's own sprites (make_assets.py's drawn
backdrop.png is left alone and no longer drawn):

  kanala-piles/fons_foto.png  320 x 180: old town houses along the far bank (sky
                              cut away, so the clouds drift behind them), trees,
                              the far grass, railing, granite embankment wall, our
                              paving and grass bank. The canal rows are clear.
  kanala-piles/udens.png      320 x 112: canal water that tiles sideways, so the
                              game can let it drift slowly with the flow.

Houses: three old town photos (Grund in Luxembourg, Nyhavn, a Tallinn lane), sliced
into facades, shrunk to 15-18 lo rows and dimmed to the game's dusk. Trees: a willow
cut out of a park photo. Wall: rusticated granite blocks. Water: a river's ripples
mapped to the palette's blues. All Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

import photosprite as ps
from digitize_games import crop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "games", "kanala-piles", "assets")

BALSAM = (30, 26, 28)
DAUGAVA = (36, 54, 79)
TRAM = (63, 111, 168)
VERDIGRIS = (95, 168, 143)
CONCRETE = (142, 140, 132)
AMBER = (226, 163, 58)
PLASTER = (239, 230, 207)
W, H = 320, 180
WATER_TOP, WATER_H = 38, 112          # udens.png covers rows 38..149


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def arr(im):
    return np.array(im.convert("RGBA")).astype(np.float32)


def tinted(im, tint, amount, contrast=1.0, colour=1.0, bright=1.0):
    """Grade an RGBA image toward one palette colour, keeping its alpha."""
    a = im.getchannel("A") if im.mode == "RGBA" else None
    rgb = im.convert("RGB")
    rgb = ImageEnhance.Brightness(ImageEnhance.Color(ImageEnhance.Contrast(rgb).enhance(contrast))
                                  .enhance(colour)).enhance(bright)
    rgb = Image.blend(rgb, Image.new("RGB", rgb.size, tint), amount)
    if a is not None:
        rgb.putalpha(a)
    return rgb


def shrink(im, size):
    """Premultiplied box shrink, so a cut-out's background never bleeds in."""
    a = arr(im)
    a[..., :3] *= a[..., 3:4] / 255.0
    s = np.array(Image.fromarray(a.clip(0, 255).astype(np.uint8)).resize(size, Image.BOX)).astype(np.float32)
    al = s[..., 3:4].clip(1, 255)
    s[..., :3] = (s[..., :3] * 255.0 / al).clip(0, 255)
    return Image.fromarray(s.astype(np.uint8))


# ---------------------------------------------------------------- houses
def skyline(im):
    """Cut the sky off the top of a street photo: per column, everything above the
    first row that is not sky (blue, or bright and grey like cloud) goes transparent."""
    a = np.array(im.convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lum = a.mean(-1)
    sky = ((b > r + 18) & (b > 110)) | ((lum > 175) & (np.abs(r - b) < 30))
    sky = np.array(Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))) > 127
    h, w = sky.shape
    alpha = np.full((h, w), 255, np.uint8)
    for x in range(w):
        col = sky[:, x]
        y = 0
        while y < h and col[y]:
            y += 1
        alpha[:y, x] = 0
    out = im.convert("RGBA")
    out.putalpha(Image.fromarray(alpha))
    return out


# (photo, box (x0, x1, y0, y1), lo height, how much sky to cut away)
FACADES = [
    ("test/50cc2a357615670e", (0.50, 0.97, 0.04, 0.46), 17, True),    # Grund: yellow, white, grey, slate roofs
    ("test/473015509db3da2c", (0.06, 0.43, 0.00, 0.31), 12, False),   # Tallinn: white facade
    ("test/b95c3949ca123a55", (0.00, 0.33, 0.01, 0.58), 17, True),    # Nyhavn: yellow, red, orange gables
    ("test/473015509db3da2c", (0.44, 0.69, 0.00, 0.35), 13, False),   # Tallinn: yellow
    ("test/473015509db3da2c", (0.69, 0.99, 0.00, 0.34), 12, False),   # Tallinn: pink
]
ROOF = mix(BALSAM, (90, 60, 60), 0.4)


def facade(ref, box, hgt, cut_sky):
    im = ps.photo(ref)
    W_, H_ = im.size
    x0, x1, y0, y1 = box
    im = im.crop((int(x0 * W_), int(y0 * H_), int(x1 * W_), int(y1 * H_)))
    im = skyline(im) if cut_sky else im.convert("RGBA")
    wid = max(4, round(im.width * hgt / im.height * 0.9))     # a touch narrower: denser old town
    small = shrink(im, (wid, hgt))
    a = np.array(small)
    a[..., 3] = np.where(a[..., 3] > 110, 255, 0)
    if not cut_sky:                                            # flat-topped crop: give it a roof
        a = np.concatenate([np.zeros((2, wid, 4), np.uint8), a], 0)
        a[0, 1:-1] = (*mix(ROOF, BALSAM, 0.3), 255)
        a[1, :] = (*ROOF, 255)
    return Image.fromarray(a)


def house_row(width=W, base=17):
    """Facades side by side along the far bank, bottoms on row `base`."""
    pieces = [facade(*f) for f in FACADES]
    row = Image.new("RGBA", (width, base), (0, 0, 0, 0))
    x, k = 0, 0
    order = [0, 1, 2, 3, 4, 2, 0, 4, 1, 3]
    while x < width:
        p = pieces[order[k % len(order)]]
        if k % 3 == 2:
            p = p.transpose(Image.FLIP_LEFT_RIGHT)             # mirrored now and then, so repeats read less
        row.alpha_composite(p, (x, base - p.height))
        x += p.width - 1
        k += 1
    # evening: dimmed and pulled toward the dusk sky, a warm cast from the low sun
    row = tinted(row, DAUGAVA, 0.22, contrast=1.2, colour=1.6, bright=0.85)
    return ps.reduce_colours(row, 20, dither=False)


# ---------------------------------------------------------------- trees
def tree(hgt, flip=False):
    cut = ps.largest_part(ps.cutout(crop(ps.photo("test/06b255fa64d55ab5"), (0.38, 1.0, 0.03, 0.93), pad=0)))
    box = cut.getchannel("A").point(lambda v: 255 if v > 60 else 0).getbbox()
    cut = cut.crop(box)
    cut = tinted(cut, DAUGAVA, 0.4, contrast=1.3, colour=1.0, bright=0.7)
    wid = round(cut.width * hgt / cut.height)
    small = ps.reduce_colours(shrink(cut, (wid, hgt)), 7, dither=False)
    return small.transpose(Image.FLIP_LEFT_RIGHT) if flip else small


# ---------------------------------------------------------------- strips
def texture(ref, box, size, tint, amount, colours=8, contrast=1.0, bright=1.0, rotate=0):
    im = ps.photo(ref)
    if rotate:
        im = im.rotate(rotate, expand=True)
    W_, H_ = im.size
    x0, x1, y0, y1 = box
    im = im.crop((int(x0 * W_), int(y0 * H_), int(x1 * W_), int(y1 * H_)))
    im = im.resize(size, Image.LANCZOS)
    im = tinted(im, tint, amount, contrast=contrast, bright=bright)
    im.putalpha(255)
    return ps.reduce_colours(im, colours, dither=False)


def tiled(make, size, src_w):
    """A strip `size` wide built from a narrower photo strip repeated, every other copy mirrored."""
    piece = make(src_w)
    out = Image.new("RGBA", size)
    x, k = 0, 0
    while x < size[0]:
        out.paste(piece if k % 2 == 0 else piece.transpose(Image.FLIP_LEFT_RIGHT), (x, 0))
        x += piece.width
        k += 1
    return out


def water():
    """Ripples from a river photo, each lo pixel one of five blues by brightness,
    dithered, cross-faded at the ends so the strip runs on into itself."""
    tones = [mix(DAUGAVA, BALSAM, 0.25), DAUGAVA, mix(DAUGAVA, TRAM, 0.5), TRAM, mix(TRAM, PLASTER, 0.18)]
    im = ps.photo("test/10640e5a9704050e")
    Wp, Hp = im.size
    im = im.crop((int(0.71 * Wp), int(0.42 * Hp), int(1.0 * Wp), int(0.98 * Hp)))
    ov = 40
    im = im.resize((W + ov, WATER_H), Image.LANCZOS)
    lum = np.array(im.convert("L")).astype(np.float32)
    lo_, hi_ = np.percentile(lum, 3), np.percentile(lum, 99)
    t = np.clip((lum - lo_) / (hi_ - lo_), 0, 1)
    f = np.linspace(0, 1, ov, dtype=np.float32)[None, :]
    t[:, :ov] = t[:, W:W + ov] * (1 - f) + t[:, :ov] * f
    t = t[:, :W]
    t = 0.28 + t * 0.64                                        # keep it calm: the ducks must stand out
    rows = np.linspace(0, 1, WATER_H, dtype=np.float32)[:, None]
    t = t - 0.12 * (1 - rows) ** 2                             # darker under the far wall
    th = np.tile(ps.BAYER4, (WATER_H // 4 + 1, W // 4 + 1))[:WATER_H, :W]
    idx = np.clip(np.floor(t * (len(tones) - 1) + (th - 0.5) * 0.7 + 0.5), 0, len(tones) - 1).astype(np.int32)
    out = np.array(tones, np.uint8)[idx]
    return Image.fromarray(out).convert("RGB")


# ---------------------------------------------------------------- the whole bank
def scenery():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # far bank grass under the houses and trees
    grass_far = tiled(lambda w: texture("test/08b3c320192522bd", (0.0, 1.0, 0.0, 0.25), (w, 10),
                                        mix(VERDIGRIS, DAUGAVA, 0.5), 0.5, 6, bright=0.85), (W, 10), 160)
    img.paste(grass_far, (0, 15))
    img.alpha_composite(house_row(), (0, 0))
    for x, hgt, fl in ((22, 20, False), (70, 16, True), (131, 21, False), (188, 17, True), (262, 20, False), (304, 15, True)):
        t = tree(hgt, fl)
        img.alpha_composite(t, (x - t.width // 2, 22 - t.height))
    # railing: thin iron, drawn (ambient.py redraws it over a passing cyclist)
    a = np.array(img)
    a[20, :] = (*BALSAM, 255)
    for xx in range(0, W, 12):
        a[20:26, xx] = (*BALSAM, 255)
    img = Image.fromarray(a)
    # the far embankment wall: granite blocks, the photo turned so the courses run sideways
    wall = tiled(lambda w: texture("test/cccb74cb779e583d", (0.0, 1.0, 0.0, 0.34), (w, 8), CONCRETE, 0.3, 6,
                                   contrast=1.5, bright=0.85, rotate=90), (W, 8), 160)
    img.paste(wall, (0, 26))
    a = np.array(img)
    a[34, :] = (*BALSAM, 255)
    for i, y in enumerate(range(35, 41)):                      # its shadow falling on the water
        a[y, :] = (*mix(DAUGAVA, BALSAM, 0.5), [190, 150, 110, 70, 40, 20][i])
    # our bank: a dark kerb, granite setts, grass
    a[150:152, :] = (*BALSAM, 255)
    img = Image.fromarray(a)
    setts = tiled(lambda w: texture("test/fab7dcd2511a93d0", (0.05, 0.75, 0.45, 0.85), (w, 7), CONCRETE, 0.2, 6,
                                    contrast=1.7, bright=0.95), (W, 7), 160)
    img.paste(setts, (0, 152))
    grass = tiled(lambda w: texture("test/08b3c320192522bd", (0.0, 1.0, 0.0, 1.0), (w, 21),
                                    mix(VERDIGRIS, BALSAM, 0.35), 0.4, 7, contrast=1.6, bright=0.8), (W, 21), 160)
    img.paste(grass, (0, 159))
    a = np.array(img)
    a[159, :, :3] = (a[159, :, :3] * 0.55).astype(np.uint8)    # shade where the grass meets the kerb
    return Image.fromarray(a)


def main():
    fons, udens = scenery(), water()
    fons.save(os.path.join(OUT, "fons_foto.png"))
    udens.save(os.path.join(OUT, "udens.png"))
    for n in ("fons_foto", "udens"):
        print(f"kanala-piles/{n}.png: {os.path.getsize(os.path.join(OUT, n + '.png'))} bytes")
    if "--preview" in sys.argv:
        pv = Image.new("RGBA", (W, H), DAUGAVA + (255,))
        pv.paste(udens, (0, WATER_TOP))
        pv.alpha_composite(fons)
        pv.resize((W * 4, H * 4), Image.NEAREST).save(sys.argv[sys.argv.index("--preview") + 1])


if __name__ == "__main__":
    main()
