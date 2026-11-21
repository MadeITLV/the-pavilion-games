#!/usr/bin/env python3
"""Baravika's forest itself, from photographs: the near and far trunks, the
forest floor, a fern and a mossy stump by the path, and the cassette tape that
lies among the mushrooms.

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_forest.py

Writes into games/baravika/assets:

  stumbrs_priede1.png, stumbrs_priede2.png   pine bark, a lo-resolution strip 24 x 192
  stumbrs_berzs1.png, stumbrs_berzs2.png     birch bark, the same
      The strips tile top to bottom and carry the round shading of a trunk;
      game.py scales one to each trunk's width and stacks it up the screen.
  meza_zeme.png      forest floor: moss with drifts of pine needles, 320 x 128,
                     tiling both ways; game.py lays it into the ground in
                     perspective, row by row, so it moves with the walk
  paparde.png        a fern clump, an hd sprite (4 px per lo unit)
  celms.png          a mossy stump, an hd sprite
  kasete.png         the cassette tape (same canvas as the drawn one it replaces)

Run it after tools/digitize_games.py, which still pixelates the old drawn
cassette into kasete.png. All photos are Open Images, CC BY 2.0, credited in
CREDITS.md.
"""
import os

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

import photosprite as ps
from digitize_games import crop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(ROOT, "games", "baravika", "assets")

# the game's palette (core.P)
BALSAM, NIGHT = (30, 26, 28), (24, 38, 60)
BRICK, AMBER, CARMINE = (200, 85, 61), (226, 163, 58), (158, 43, 53)
MOSS, MOSSDARK, PLASTER = (70, 132, 112), (46, 96, 86), (239, 230, 207)

BARK_W, BARK_H = 24, 192

# name: photo, crop box (x0, x1, y0, y1 fractions), tint, tint amount, brightness
BARKS = {
    "priede1": ("test/183bbe471e68c820", (0.08, 0.74, 0.0, 1.0), (150, 84, 52), 0.18, 1.0),
    "priede2": ("test/2263d178d6c14c60", (0.57, 0.82, 0.0, 0.42), BRICK, 0.16, 1.2),
    "berzs1": ("test/22cead7fcfc8b3f9", (0.36, 0.47, 0.55, 1.0), (205, 205, 196), 0.25, 0.95),
    "berzs2": ("test/aef1a42597adc655", (0.44, 0.59, 0.40, 1.0), PLASTER, 0.08, 0.92),
}


def out(name):
    return os.path.join(DST, name + ".png")


def rgb(arr):
    return Image.fromarray(np.asarray(arr).clip(0, 255).astype(np.uint8))


def seam_rows(arr, overlap):
    """Cross-fade the last `overlap` rows into the first, so the picture tiles top to bottom."""
    h = arr.shape[0] - overlap
    f = np.linspace(0, 1, overlap, dtype=np.float32)[:, None, None]
    arr = arr.copy()
    arr[:overlap] = arr[h:h + overlap] * (1 - f) + arr[:overlap] * f
    return arr[:h]


def seam_cols(arr, overlap):
    w = arr.shape[1] - overlap
    f = np.linspace(0, 1, overlap, dtype=np.float32)[None, :, None]
    arr = arr.copy()
    arr[:, :overlap] = arr[:, w:w + overlap] * (1 - f) + arr[:, :overlap] * f
    return arr[:, :w]


def palette(im, colours, dither=True):
    im = im.convert("RGBA")
    return ps.reduce_colours(im, colours, dither).convert("RGB")


def bark(name):
    ref, box, tint, amount, light = BARKS[name]
    im = ps.photo(ref)
    W, H = im.size
    im = im.crop((int(box[0] * W), int(box[2] * H), int(box[1] * W), int(box[3] * H)))
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))
    # shrink to the strip width; the grain keeps its proportions
    over = 16
    h = round(BARK_W * im.height / im.width)
    im = im.resize((BARK_W, h), Image.LANCZOS)
    arr = np.array(im).astype(np.float32)
    # repeat (mirrored) until it is tall enough, then make the ends meet
    while arr.shape[0] < BARK_H + over:
        arr = np.concatenate([arr, arr[::-1]], 0)
    arr = seam_rows(arr[:BARK_H + over], over)
    arr = arr * light
    if name.startswith("priede"):            # pine bark: graded onto a brown ramp, warmer in the light
        lum = arr.mean(-1, keepdims=True) / 255.0
        ramp = np.concatenate([lum * 210 + 25, lum * 130 + 14, lum * 80 + 12], -1)
        arr = arr * 0.4 + ramp * 0.6
    arr = arr * (1 - amount) + np.array(tint, np.float32) * amount
    # a trunk is round: light from the upper left, dark at both rims
    x = np.linspace(-1, 1, BARK_W, dtype=np.float32)
    shade = 0.55 + 0.6 * np.sqrt(np.clip(1 - x ** 2, 0, 1)) - 0.12 * x
    arr = arr * np.clip(shade, 0.35, 1.15)[None, :, None]
    im = ImageEnhance.Contrast(rgb(arr)).enhance(1.15)
    im = palette(im, 10)
    a = np.array(im)
    a[:, 0] = BALSAM
    a[:, -1] = BALSAM
    rgb(a).save(out("stumbrs_" + name), optimize=True)


def floor():
    """Moss carpet with drifts of fallen pine needles, graded to the game's moss green."""
    size = (320, 128)
    over = 24
    moss = ps.photo("test/9679db4e52bc6bd2")
    W, H = moss.size
    moss = moss.crop((0, int(H * 0.08), W, H))
    k = max((size[0] + over) / moss.width, (size[1] + over) / moss.height)
    moss = moss.resize((round(moss.width * k) + 1, round(moss.height * k) + 1), Image.LANCZOS)
    moss = np.array(moss.crop((0, 0, size[0] + over, size[1] + over))).astype(np.float32)
    ndl = ps.photo("test/04644a8486f5fa0c")              # needle litter round a stump
    W, H = ndl.size
    ndl = ndl.crop((0, int(H * 0.80), int(W * 0.5), H))
    tile = ndl.resize((160, round(160 * ndl.height / ndl.width)), Image.LANCZOS)
    ndl_big = Image.new("RGB", (size[0] + over, size[1] + over))
    for y in range(0, ndl_big.height, tile.height):
        for x in range(0, ndl_big.width, tile.width):
            t = tile if (x // tile.width + y // tile.height) % 2 == 0 else tile.transpose(Image.FLIP_LEFT_RIGHT)
            ndl_big.paste(t, (x, y))
    ndl = np.array(ndl_big).astype(np.float32)
    # where the needles lie: soft blobs from a fixed-seed noise field
    rng = np.random.default_rng(7)
    field = rgb(rng.uniform(0, 255, (22, 48, 3))).resize((size[0] + over, size[1] + over), Image.BICUBIC)
    field = np.array(field.filter(ImageFilter.GaussianBlur(3))).astype(np.float32)[..., :1] / 255.0
    mask = np.clip((field - 0.6) * 4, 0, 0.6)
    # moss toward the game's teal moss, a little darker so the mushrooms stand out
    lum = moss.mean(-1, keepdims=True) / 255.0
    teal = np.array(MOSSDARK, np.float32) * (1 - lum) * 0.9 + np.array(MOSS, np.float32) * lum * 1.25
    moss = moss * 0.35 + teal * 0.65
    nlum = ndl.mean(-1, keepdims=True) / 255.0
    rust = (np.array(BRICK, np.float32) * 0.7 + np.array(AMBER, np.float32) * 0.3) * (0.35 + nlum * 0.9)
    ndl = ndl * 0.4 + rust * 0.6 * 0.8
    arr = moss * (1 - mask) + ndl * mask
    arr = seam_cols(seam_rows(arr, over), over)
    im = ImageEnhance.Contrast(rgb(arr * 0.82)).enhance(1.1)
    palette(im, 14).save(out("meza_zeme"), optimize=True)


def keyed_fern(ref, box):
    """The fern's bright fronds against dark rock: keyed on colour (rembg loses them)."""
    from scipy import ndimage
    im = crop(ps.photo(ref), box)
    a = np.array(im).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = (g > 110) & (g > b * 1.5) & (r > g * 0.55)
    m = ndimage.binary_closing(ndimage.binary_opening(m, iterations=1), iterations=2)
    lab, n = ndimage.label(m)
    m = lab == 1 + int(np.argmax(ndimage.sum(m, lab, range(1, n + 1))))
    return Image.fromarray(np.dstack([a.astype(np.uint8), (m * 255).astype(np.uint8)]))


def cut_sprite(ref, box, canvas, fit, **kw):
    model = kw.pop("model", "isnet-general-use")
    if kw.pop("keyed", False):
        cut = keyed_fern(ref, box)
    else:
        cut = ps.largest_part(ps.cutout(crop(ps.photo(ref), box), model))
    tint, amount = kw.pop("tint", None), kw.pop("amount", 0.0)
    if tint:
        a = cut.getchannel("A")
        im = Image.blend(cut.convert("RGB"), Image.new("RGB", cut.size, tint), amount)
        im.putalpha(a)
        cut = im
    return ps.digitize(cut, canvas, fit, **kw)


def main():
    for name in BARKS:
        bark(name)
    floor()
    # fern: drawn about 40 lo units high beside the path -> 160 sprite px, 2 per digitized pixel
    cut_sprite("test/7961ba41eee9eedd", (0.25, 0.85, 0.02, 1.0), (200, 160), (196, 156),
               anchor="bottom", colours=14, keyed=True, tint=MOSSDARK, amount=0.45, contrast=1.2, colour=0.9).save(out("paparde"))
    cut_sprite("test/8ab1fd8fa38b5ade", (0.0, 1.0, 0.18, 1.0), (140, 160), (136, 156),
               anchor="bottom", colours=14, model="u2net", tint=MOSSDARK, amount=0.2, contrast=1.15).save(out("celms"))
    # cassette: 30 lo high on a 320 x 220 canvas -> digitized pixel of 4
    cut_sprite("test/2764aa3121d1ede9", (0.0, 1.0, 0.05, 0.9), (320, 220), (304, 209),
               cell=4, colours=16, contrast=1.25).save(out("kasete"))
    for f in sorted(os.listdir(DST)):
        if f.startswith(("stumbrs_", "meza_zeme", "paparde", "celms", "kasete")):
            print(f, os.path.getsize(os.path.join(DST, f)), "bytes")


if __name__ == "__main__":
    main()
