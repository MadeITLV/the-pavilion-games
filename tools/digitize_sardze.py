#!/usr/bin/env python3
"""Digitized photo scenery and props for Goda sardze (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_sardze.py

The square in front of the monument, made from real photographs shrunk to lo
pixels (one pixel per lo unit) and reduced to a few colours:

  liepa_0..2.png    boulevard trees keyed out of photos of lone trees against the sky
  piemineklis.png   the monument: shaft and plinth faced with a photo of ashlar stone
  pakapieni.png     the two red granite steps, from a photo of pink granite
  brugis.png        the cobbled square, from a photo of a cobbled street
  ziedi_0..1.png    carnations laid at the foot, from photos of carnation bouquets

and two hd props (2 sprite pixels per digitized pixel, as the pigeon):

  balons.png        the child's balloon
  fotoaparats.png   the tourist's camera

The inscription is not in any picture: the game writes it over the plinth.
All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

import photosprite as ps
from digitize_games import crop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BALSAM = (30, 26, 28)
VERDIGRIS = (95, 168, 143)
CONCRETE = (142, 140, 132)
PLASTER = (239, 230, 207)
CARMINE = (158, 43, 53)
BRICK = (200, 85, 61)
AMBER = (226, 163, 58)

TREES = (   # photo, crop box, lo size, how bright the sky must be to drop, (below y keep only x0..x1: the trunk)
    ("test/34f2b37f1d5618e1", (0.0, 0.88, 0.06, 0.93), (58, 72), 185, (0.88, 0.45, 0.6)),
    ("test/ddf9a97f035f3de3", (0.0, 1.0, 0.04, 0.82), (62, 74), 175, (0.78, 0.52, 0.66)),
    ("test/08d83762a3d0a5c2", (0.0, 0.78, 0.02, 1.0), (54, 76), 165, None),
)
STONE = "test/4a7ce6fc500d9432"         # ashlar courses of a stone obelisk; only a flat patch of wall is used
GRANITE = "test/ccc24c5734983c88"       # pink granite, close up
COBBLES = "test/1a2a2ac059b13bf9"       # a cobbled street
FLOWERS = (("test/73a1ffb704222608", (0.05, 0.95, 0.04, 0.42)),    # the blooms of a carnation bouquet
           ("test/3cb2aced760142e7", (0.0, 1.0, 0.0, 0.85)))     # red carnations
BALLOON = ("test/652ae6572f100bea", (0.09, 0.42, 0.0, 0.50))
CAMERA = ("test/20d50fc921fe8829", (0.03, 0.97, 0.12, 0.88))


def out(name):
    return os.path.join(ROOT, "games", "goda-sardze", "assets", name + ".png")


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def lo_rgba(im, size, alpha=None):
    """Shrink a photo (and an optional 0..1 mask) to lo pixels with a premultiplied box filter."""
    arr = np.array(im.convert("RGB").resize(size, Image.BOX)).astype(np.float32)
    if alpha is None:
        a = np.ones(arr.shape[:2], np.float32)
    else:
        m = Image.fromarray((alpha * 255).astype(np.uint8)).resize(size, Image.BOX)
        a = np.array(m).astype(np.float32) / 255
        rgb = np.array(im.convert("RGB")).astype(np.float32) * alpha[..., None]
        prem = np.array(Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).resize(size, Image.BOX)).astype(np.float32)
        arr = prem / np.maximum(a[..., None], 1 / 255)
    return arr, a


def tones(arr, ramp, lo=None, hi=None):
    """Each pixel becomes one of a few palette tones picked by brightness, Bayer-dithered."""
    lum = arr.mean(-1)
    lo = np.percentile(lum, 3) if lo is None else lo
    hi = np.percentile(lum, 98) if hi is None else hi
    t = np.clip((lum - lo) / max(1.0, hi - lo), 0, 1) * (len(ramp) - 1)
    h, w = lum.shape
    th = np.tile(ps.BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    idx = np.clip(np.floor(t + th), 0, len(ramp) - 1).astype(np.int32)
    return np.array(ramp, np.float32)[idx]


def save(rgb, a, name, cut=0.5):
    img = np.zeros(rgb.shape[:2] + (4,), np.uint8)
    img[..., :3] = rgb.clip(0, 255).astype(np.uint8)
    img[..., 3] = np.where(a >= cut, 255, 0)
    Image.fromarray(img).save(out(name))


def tree(ref, box, size, sky, trunk):
    """A lone tree keyed off its sky: whatever is bright, or bluer than it is red, goes."""
    from scipy import ndimage
    im = crop(ps.photo(ref), box, pad=0)
    im = im.resize((size[0] * 6, size[1] * 6), Image.LANCZOS)
    arr = np.array(im).astype(np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    lum = arr.mean(-1)
    keep = (lum < sky) & (b - r < 45)
    if trunk:                                                # hedges and grass at the foot go, the trunk stays
        y0 = int(trunk[0] * keep.shape[0])
        keep[y0:, :int(trunk[1] * keep.shape[1])] = False
        keep[y0:, int(trunk[2] * keep.shape[1]):] = False
    lab, n = ndimage.label(ndimage.binary_dilation(keep, iterations=3))   # twigs join their crown
    if n > 1:                                                # only the tree itself, no saplings or grass
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        keep &= lab == 1 + int(np.argmax(sizes))
    rgb, a = lo_rgba(im, size, keep.astype(np.float32))
    # crowns in four greens from the game's verdigris down to balsam, the wood darker and warmer
    green = [mix(VERDIGRIS, BALSAM, 0.78), mix(VERDIGRIS, BALSAM, 0.55), mix(VERDIGRIS, BALSAM, 0.3),
             VERDIGRIS, mix(VERDIGRIS, PLASTER, 0.3)]
    leaf = tones(rgb, green, *np.percentile(rgb.mean(-1)[a > 0.5], (3, 98)))
    wood = (rgb[..., 0] > rgb[..., 1] + 10) & (rgb.mean(-1) < 120)     # browns: trunk and boughs
    leaf[wood] = np.array(mix(BRICK, BALSAM, 0.75), np.float32)
    return leaf, a


def stone():
    """The monument faced with a flat patch of real ashlar: the shaft (40 x 34) on the
    plinth (120 x 112), lit from the left, the right side and the shaft's edge in shade."""
    im = ps.photo(STONE)
    W, H = im.size
    patch = im.crop((int(0.36 * W), int(0.66 * H), int(0.64 * W), int(0.97 * H)))   # courses only, no sky
    patch = ImageEnhance.Contrast(patch).enhance(1.6).filter(ImageFilter.UnsharpMask(radius=2, percent=120))
    face = patch.resize((120, 112), Image.LANCZOS)
    shaft = patch.crop((0, 0, patch.width // 2, patch.height // 2)).resize((40, 34), Image.LANCZOS)
    canvas = Image.new("RGB", (120, 142), (0, 0, 0))
    canvas.paste(face, (0, 30))
    canvas.paste(shaft, (40, 0))
    arr = np.array(canvas).astype(np.float32)
    lum = np.array(face).astype(np.float32).mean(-1)
    ramp = [mix(PLASTER, BALSAM, 0.55), mix(PLASTER, CONCRETE, 0.75), mix(PLASTER, CONCRETE, 0.5),
            mix(PLASTER, CONCRETE, 0.25), PLASTER]
    rgb = tones(arr, ramp, *np.percentile(lum, (2, 99)))
    # inscription band: honed smooth, one even tone, so the lettering reads
    rgb[36:50, 2:118] = np.array(mix(PLASTER, CONCRETE, 0.22), np.float32)
    rgb[35, 2:118] = rgb[50, 2:118] = np.array(mix(PLASTER, CONCRETE, 0.6), np.float32)
    rgb[30:34, :] = rgb[30:34, :] * 0.4 + np.array(PLASTER, np.float32) * 0.6        # the cornice catches the light
    rgb[30:142, 112:] = rgb[30:142, 112:] * 0.72                                       # the plinth's shaded side
    rgb[0:30, 72:] = rgb[0:30, 72:] * 0.75                                             # and the shaft's
    rgb[0:30, 40:46] = rgb[0:30, 40:46] * 0.55 + np.array(PLASTER, np.float32) * 0.45
    a = np.zeros((142, 120), np.float32)
    a[0:30, 40:80] = 1
    a[30:, :] = 1
    save(rgb, a, "piemineklis")


def steps():
    """Two steps of red granite: 144 wide on 168, 6 high each, the tread lit."""
    im = ps.photo(GRANITE)
    im = ImageEnhance.Color(im).enhance(1.3)
    arr, _ = lo_rgba(im.crop((0, 0, im.width, im.height // 2)), (168, 12))
    ramp = [mix(CARMINE, BALSAM, 0.6), mix(CARMINE, BALSAM, 0.3), CARMINE, mix(CARMINE, BRICK, 0.55),
            mix(BRICK, PLASTER, 0.35)]
    rgb = tones(arr, ramp)
    rgb[6:] *= 0.8                                             # the lower step sits in front, a little darker
    rgb[0, :] = rgb[0, :] * 0.5 + np.array(mix(BRICK, PLASTER, 0.3), np.float32) * 0.5
    rgb[6, :] = rgb[6, :] * 0.5 + np.array(mix(BRICK, PLASTER, 0.2), np.float32) * 0.5
    rgb[5, :] *= 0.6
    rgb[11, :] *= 0.6
    a = np.zeros((12, 168), np.float32)
    a[0:6, 12:156] = 1
    a[6:12, :] = 1
    save(rgb, a, "pakapieni")


def cobbles():
    """The square's setts, from a cobbled street seen low, squeezed to a 28-row band."""
    im = ps.photo(COBBLES)
    W, H = im.size
    im = im.crop((0, int(0.72 * H), W // 2, H))              # the near setts, left of the walkers
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))
    half, _ = lo_rgba(im, (160, 28))
    arr = np.concatenate([half, half[:, ::-1]], 1)            # mirrored, so the band runs on without a seam
    ramp = [mix(CONCRETE, BALSAM, 0.6), mix(CONCRETE, BALSAM, 0.35), mix(CONCRETE, BALSAM, 0.12), CONCRETE,
            mix(CONCRETE, PLASTER, 0.35)]
    rgb = tones(arr, ramp)
    rgb[0] = rgb[0] * 0.6                                      # a kerb line where the square meets the steps
    save(rgb, np.ones((28, 320), np.float32), "brugis")


def flowers(i, ref, box):
    """A heap of carnations laid at the foot: the blooms cut out, 26 x 12 lo with an ink rim,
    pushed toward the game's carmine."""
    cut = ps.largest_part(ps.cutout(crop(ps.photo(ref), box, pad=0)))
    arr = np.array(cut).astype(np.float32)
    rgb = arr[..., :3]
    lum = rgb.mean(-1, keepdims=True) / 255
    red = np.array(CARMINE, np.float32) * (0.5 + 0.8 * lum) + np.array(PLASTER, np.float32) * np.clip(lum - 0.7, 0, 1) * 1.5
    leafy = (rgb[..., 1] > rgb[..., 0])[..., None]
    rgb[:] = np.where(leafy, rgb * 0.5 + np.array(mix(VERDIGRIS, BALSAM, 0.4), np.float32) * 0.5, rgb * 0.4 + red * 0.6)
    cut = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    ps.digitize(cut, (26, 12), (25, 11), colours=8, cell=1, dither=False, anchor="bottom",
                contrast=1.2, colour=1.1).save(out(f"ziedi_{i}"))


def balloon():
    """A red balloon photographed in a bunch: its skin and shine, inside a balloon-shaped outline
    (its neighbours overlap it in the photo, so the edge is not keyed but drawn), graded to amber."""
    im = crop(ps.photo(BALLOON[0]), BALLOON[1], pad=0)
    w, h = im.size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = (x - w * 0.5) / (w * 0.48), (y - h * 0.46) / (h * 0.45)
    ny = np.where(ny > 0, ny * (1 + 0.25 * ny), ny)               # narrower toward the knot
    a = ((nx * nx + ny * ny) <= 1).astype(np.uint8) * 255
    knot = (np.abs(x - w * 0.5) < w * 0.05) & (y > h * 0.9) & (y < h * 0.97)
    a[knot] = 255
    arr = np.array(im).astype(np.float32)
    lum = arr.max(-1, keepdims=True) / 255.0
    arr = np.concatenate([lum * 250, lum * 165 + 8, lum * 40 + 10], -1)
    shine = np.array(im).astype(np.float32).min(-1) > 120
    arr[shine] = 252
    out = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    out.putalpha(Image.fromarray(a))
    return out


def main():
    for i, (ref, box, size, sky, trunk) in enumerate(TREES):
        rgb, a = tree(ref, box, size, sky, trunk)
        save(rgb, a, f"liepa_{i}")
    stone()
    steps()
    cobbles()
    for i, (ref, box) in enumerate(FLOWERS):
        flowers(i, ref, box)
    # hd props: balloon drawn about 11 lo high, camera about 5
    ps.digitize(balloon(), (40, 48), (36, 44), colours=10, contrast=1.15).save(out("balons"))
    cut = ps.largest_part(ps.cutout(crop(ps.photo(CAMERA[0]), CAMERA[1])))
    ps.digitize(cut, (36, 24), (34, 22), colours=10, contrast=1.3).save(out("fotoaparats"))
    print("photos:", ", ".join(sorted(ps.used)))


if __name__ == "__main__":
    main()
