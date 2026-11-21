#!/usr/bin/env python3
"""Digitized photo scenery for Jumta balodis (polish round 10): the roofs the
pigeon flies over, the chimneys, the far skyline, the grannies' walls, the
courtyards, the river under the bridge and the near clouds.

  uv run --with pillow --with numpy --with scipy python tools/digitize_rooftops.py

Everything here is a lo-resolution layer (1 pixel = 1 lo unit of the 320x180
canvas), cut from Open Images photos (CC BY 2.0, credited in CREDITS.md), shrunk,
nudged toward the engine palette and reduced to a few colours with a grainy
dither. Writes into games/jumta-balodis/assets/:

  jumts.png             tiled roof seen side-on, tiles to the left and right (148 x 30)
  skurstenis.png        brick chimney: cap on top, bricks repeating down (22 x 140,
                        the shaft is columns 2..19 = the chimney's 18 units, the cap overhangs 2)
  siena.png             plastered wall with windows for the carpet grannies (48 x 120,
                        wall is columns 2..45 = 44 units, the eave overhangs 2)
  pagalms.png           a courtyard's shadowed back wall (96 x 30)
  upe.png               the Daugava under the bridge, tiles sideways (128 x 22)
  tals_agenskalns.png   far skyline silhouettes, wooden houses and chimneys (tiles sideways)
  tals_vecriga.png      far skyline with half-timbered roofs, spires and a green tower
  makonis0..2.png       near cumulus puffs
"""
import os

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

import photosprite as ps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "games", "jumta-balodis", "assets")

BALSAM = (30, 26, 28)
DAUGAVA = (36, 54, 79)
TRAM = (63, 111, 168)
BRICK = (200, 85, 61)
CARMINE = (158, 43, 53)
CONCRETE = (142, 140, 132)
PLASTER = (239, 230, 207)

FACADE = "test/2e764b2b2a052ab6"          # Portugal 2013: yellow facade with windows under a tile roof
ROOF_TILES = "test/2b3146e7217400ab"      # old pantile roof
STACK = "test/a73e6849ec90582a"           # School chimney pots: a stack with a stone slab
BRICKS = "test/20ad238f3bf6a187"                 # red brick wall (behind post boxes)
ZAANSE = "validation/11d4d1f7f9d362d8"    # Zaanse Schans wooden houses
MOLTON = "test/aac82b823eb7d098"          # South Molton: slate roofs and a brick chimney
RIVERSIDE = "validation/1417ea01d9e44bc2" # half-timbered houses, a tower and a river
HRADCANY = "test/4728d08f71017579"        # Hradcany Square: two spires and a green tower
PUFFS = "validation/0858c2306f62cf06"     # small cumulus on a blue sky


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def crop(im, box):
    W, H = im.size
    x0, x1, y0, y1 = box
    return im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))


def shrink(im, size):
    return im.convert("RGB").resize(size, Image.LANCZOS)


def seam(arr, overlap, axis=1):
    """Cross-fade the far end into the start so the strip tiles along axis; the
    result is `overlap` shorter than the input."""
    arr = arr.astype(np.float32)
    n = arr.shape[axis] - overlap
    f = np.linspace(0, 1, overlap, dtype=np.float32)
    shape = [1] * arr.ndim
    shape[axis] = overlap
    f = f.reshape(shape)
    head = np.take(arr, range(overlap), axis=axis)
    tail = np.take(arr, range(n, n + overlap), axis=axis)
    body = np.take(arr, range(n), axis=axis)
    idx = [slice(None)] * arr.ndim
    idx[axis] = slice(0, overlap)
    body[tuple(idx)] = tail * (1 - f) + head * f
    return body


def finish(arr, colours, tint=None, amount=0.0, contrast=1.15, colour=1.0, dither=True):
    """float RGB array -> palette-reduced 8-bit looking RGB image."""
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    im = ImageEnhance.Color(ImageEnhance.Contrast(im).enhance(contrast)).enhance(colour)
    if tint and amount:
        im = Image.blend(im, Image.new("RGB", im.size, tint), amount)
    im.putalpha(255)
    return ps.reduce_colours(im, colours, dither).convert("RGB")


def roof():
    """Side-on tiled roof: the photo's ridge sits on the roof line, five courses
    of pantiles under it, repeated sideways with the joins cross-faded."""
    im = crop(ps.photo(ROOF_TILES), (0.10, 0.40, 0.226, 0.43))
    # the roof plane is seen at an angle: shear the tile columns upright, keep the left part
    k = -0.6
    im = im.transform(im.size, Image.AFFINE, (1, k, -k * im.height, 0, 1, 0), Image.BICUBIC)
    im = im.crop((0, 0, int(im.width + k * im.height) - 12, im.height))
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=90, threshold=2))
    w = round(im.width * 30 / im.height)
    piece = np.array(shrink(im, (w, 30))).astype(np.float32)
    piece = seam(piece, 8)
    arr = np.hstack([piece] * (128 // piece.shape[1] + 1))
    arr = arr[:, :piece.shape[1] * (arr.shape[1] // piece.shape[1])]
    arr *= np.linspace(1.08, 0.8, 30, dtype=np.float32)[:, None, None]     # the eave falls into shade
    out = finish(arr * 0.78, 12, tint=BRICK, amount=0.34, contrast=1.2, colour=1.7)
    out.save(os.path.join(OUT, "jumts.png"))


def chimney():
    """A chimney stack's stone slab and corbels as the cap, then a flat brick wall
    repeating down; brick courses stay about two lo pixels high."""
    top = crop(ps.photo(STACK), (0.29, 0.86, 0.245, 0.33))    # stone slab on brick corbels
    body = crop(ps.photo(BRICKS), (0.30, 0.53, 0.0, 0.27))   # a flat brick wall, seven courses
    cap_w, w = 22, 18
    top_h = 6                                            # stretched a little, so the ledge reads
    top = np.array(shrink(top, (cap_w, top_h))).astype(np.float32)
    bh = round(body.height * w / body.width)
    body = np.array(shrink(body, (w, bh + 4))).astype(np.float32)
    body = seam(body, 4, axis=0)                         # bh rows that repeat
    canvas = np.zeros((140, cap_w, 3), np.float32)
    rows = np.vstack([body] * (140 // bh + 2))
    canvas[:, 2:2 + w] = rows[:140]
    top[:2] = top[:2] * 0.5 + np.array(CONCRETE, np.float32) * 0.6     # the slab, lit from above
    canvas[:top_h] = top
    alpha = np.zeros((140, cap_w), np.uint8)
    alpha[:, 2:2 + w] = 255
    alpha[:top_h] = 255
    # the ledge is wider than the shaft: under it, at the sides, the sky shows
    shaft_from = max(4, round(top_h * 0.55))
    alpha[shaft_from:, :2] = 0
    alpha[shaft_from:, 2 + w:] = 0
    # the shaded right side, so it reads as a box like the drawn one did
    canvas[shaft_from:, 2 + w - 5:2 + w] *= 0.62
    rgb = finish(canvas * 0.85, 12, tint=BRICK, amount=0.3, contrast=1.15, colour=1.5)
    out = np.dstack([np.array(rgb), alpha])
    Image.fromarray(out).save(os.path.join(OUT, "skurstenis.png"))


def wall():
    """Plastered house wall with two windows a storey, an eave of tiles on top."""
    storey = crop(ps.photo(FACADE), (0.0, 0.465, 0.715, 0.99))
    w = 44
    sh = round(storey.height * w / storey.width)
    storey = np.array(shrink(storey, (w, sh))).astype(np.float32)
    # the eave: the top courses of the finished roof strip, so the tiles match
    eave = np.array(Image.open(os.path.join(OUT, "jumts.png")).convert("RGB"))[:7, :48].astype(np.float32)
    canvas = np.zeros((120, 48, 3), np.float32)
    canvas[:, 2:2 + w] = np.vstack([storey] * (120 // sh + 2))[:120]
    canvas[:7] = eave
    canvas[7:, 2:6] *= 0.8                              # the shaded left edge
    alpha = np.zeros((120, 48), np.uint8)
    alpha[:, 2:2 + w] = 255
    alpha[:7] = 255
    rgb = finish(canvas, 14, tint=PLASTER, amount=0.1, contrast=1.1)
    Image.fromarray(np.dstack([np.array(rgb), alpha])).save(os.path.join(OUT, "siena.png"))
    # the same storeys, deep in shadow, are a courtyard's back wall
    back = np.vstack([storey] * 3)[:30]
    back = np.hstack([back, back[:, ::-1]]) if back.shape[1] < 96 else back
    back = np.hstack([back, back])[:, :96]
    back = back * 0.3 + np.array(DAUGAVA, np.float32) * 0.45
    finish(back, 8, contrast=1.0).save(os.path.join(OUT, "pagalms.png"))


def river():
    im = crop(ps.photo(RIVERSIDE), (0.55, 1.0, 0.84, 1.0))
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=1))
    arr = np.array(shrink(im, (128 + 24, 22))).astype(np.float32)
    arr = seam(arr, 24)
    lum = arr.mean(-1, keepdims=True)
    from scipy.ndimage import uniform_filter
    ripple = lum - uniform_filter(lum, size=(7, 25, 1), mode="wrap")
    ripple = uniform_filter(ripple, size=(1, 7, 1), mode="wrap")         # long flat glints, not static
    depth = np.linspace(0.85, 1.1, arr.shape[0], dtype=np.float32)[:, None, None]
    arr = np.array(DAUGAVA, np.float32) * depth + np.array(TRAM, np.float32) * 0.18 + ripple * 2.6 + np.array(TRAM, np.float32) * 0.25
    finish(arr, 6, contrast=1.2, colour=1.1, dither=False).save(os.path.join(OUT, "upe.png"))


def skyline(parts, h, name, tones, sky_tol=0.16):
    """Far roofs cut out of photographed skylines, side by side, as hazy silhouettes.

    parts  (photo, box, width) each scaled to h rows high and squeezed to width
    Sky is found column by column from the top: a pixel is sky while it stays
    close to that photo's sky colour or is a pale cloud; the first solid run ends it.
    """
    cols, alphas = [], []
    for ref, box, width in parts:
        im = crop(ps.photo(ref), box)
        big = np.array(shrink(im, (width * 3, h * 3))).astype(np.float32) / 255.0
        sky = np.median(big[: max(2, h // 10)].reshape(-1, 3), axis=0)
        dist = np.abs(big - sky).sum(-1)
        sat = big.max(-1) - big.min(-1)
        pale = (big.mean(-1) > 0.62) & (sat < 0.14)
        is_sky = (dist < sky_tol * 3) | pale
        solid = ~is_sky
        run = solid[:-2] & solid[1:-1] & solid[2:]
        first = np.where(run.any(0), run.argmax(0), big.shape[0])
        from scipy.ndimage import median_filter
        first = median_filter(first, size=5, mode="nearest")
        mask = np.arange(big.shape[0])[:, None] >= first[None, :]
        a = Image.fromarray((mask * 255).astype(np.uint8)).resize((width, h), Image.BOX)
        alphas.append(np.array(a) >= 128)
        cols.append(np.array(Image.fromarray((big * 255).astype(np.uint8)).resize((width, h), Image.LANCZOS)))
    rgb = np.hstack(cols).astype(np.float32)
    alpha = np.hstack(alphas)
    lum = rgb.mean(-1)
    lo_, hi_ = np.percentile(lum[alpha], 3), np.percentile(lum[alpha], 97)
    t = np.clip((lum - lo_) / max(1.0, hi_ - lo_), 0, 1) * (len(tones) - 1)
    W = rgb.shape[1]
    th = np.tile(ps.BAYER4, (h // 4 + 1, W // 4 + 1))[:h, :W]
    idx = np.clip(np.floor(t + th - 0.5), 0, len(tones) - 1).astype(np.int32)
    out = np.zeros((h, W, 4), np.uint8)
    out[..., :3] = np.array(tones, np.uint8)[idx]
    out[..., 3] = np.where(alpha, 255, 0)
    out[-1, :, 3] = 255                     # never a gap at the foot
    Image.fromarray(out).save(os.path.join(OUT, name))
    return W


def puffs():
    """The biggest few separate clouds in a blue sky, each its own sprite."""
    from scipy import ndimage
    im = crop(ps.photo(PUFFS), (0.0, 1.0, 0.0, 0.58))
    arr = np.array(im).astype(np.float32) / 255.0
    r, b = arr[..., 0], arr[..., 2]
    cloud = arr.min(-1) - (b - r) * 0.5
    mask = ndimage.binary_opening(cloud > 0.35, iterations=2)
    lab, n = ndimage.label(ndimage.binary_dilation(mask, iterations=6))
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    keep = [1 + int(i) for i in np.argsort(sizes)[::-1][:3]]
    tones = [mix(TRAM, PLASTER, 0.5), mix(TRAM, PLASTER, 0.75), PLASTER, mix(PLASTER, (255, 255, 255), 0.6)]
    for k, lb in enumerate(keep):
        ys, xs = np.where(lab == lb)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        piece = cloud[y0:y1, x0:x1]
        lum = arr[y0:y1, x0:x1].mean(-1)
        wl = 40 if k == 0 else 30
        hl = max(6, round(wl * (y1 - y0) / (x1 - x0)))
        pc = np.array(Image.fromarray((np.clip(piece, 0, 1) * 255).astype(np.uint8)).resize((wl, hl), Image.LANCZOS)) / 255.0
        pl = np.array(Image.fromarray((np.clip(lum, 0, 1) * 255).astype(np.uint8)).resize((wl, hl), Image.LANCZOS)) / 255.0
        th = np.tile(ps.BAYER4, (hl // 4 + 1, wl // 4 + 1))[:hl, :wl]
        solid = np.clip((pc - 0.25) / 0.35, 0, 1) > th
        lo_, hi_ = np.percentile(pl[solid], 5) if solid.any() else 0, pl.max()
        t = np.clip((pl - lo_) / max(1e-3, hi_ - lo_), 0, 1) * (len(tones) - 1)
        idx = np.clip(np.floor(t + th - 0.25), 0, len(tones) - 1).astype(np.int32)
        out = np.zeros((hl, wl, 4), np.uint8)
        out[..., :3] = np.array(tones, np.uint8)[idx]
        out[..., 3] = np.where(solid, 255, 0)
        Image.fromarray(out).save(os.path.join(OUT, f"makonis{k}.png"))


def main():
    roof()
    chimney()
    wall()
    river()
    far = mix(TRAM, BALSAM, 0.42)
    tones = [mix(far, BALSAM, 0.25), far, mix(far, TRAM, 0.45), mix(far, PLASTER, 0.28)]
    skyline([(ZAANSE, (0.0, 0.47, 0.06, 0.53), 150),
             (MOLTON, (0.0, 0.88, 0.14, 0.68), 120),
             (ZAANSE, (0.47, 1.0, 0.06, 0.53), 150)], 56, "tals_agenskalns.png", tones)
    skyline([(RIVERSIDE, (0.0, 0.66, 0.04, 0.58), 190),
             (HRADCANY, (0.40, 0.89, 0.0, 0.47), 132)], 72, "tals_vecriga.png", tones, sky_tol=0.12)
    puffs()
    for f in sorted(os.listdir(OUT)):
        if f.startswith(("jumts", "skurstenis", "siena", "pagalms", "upe", "tals_", "makonis")):
            print(f, Image.open(os.path.join(OUT, f)).size)


if __name__ == "__main__":
    main()
