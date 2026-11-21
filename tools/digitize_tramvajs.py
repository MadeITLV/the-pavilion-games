#!/usr/bin/env python3
"""Digitized photo scenery for Pēdējais tramvajs (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_tramvajs.py

Run after the game's make_assets.py and tools/digitize_games.py: it overwrites
the night street's backdrops and a few of its props with digitized photographs.
Every file keeps its name and size, so game.py and rules.py read them as before.

  fons_tali.png   the far skyline: a real roofline with a church spire, factory
                  chimney and tower, cut out against the sky and sunk into the night
  fons_majas.png  the apartment blocks: photographed façades turned to night, their
                  glass lit amber here and there (ambient.py switches these windows
                  on and off), a real green wooden kiosk; lamp posts and the tram
                  wire stay drawn
  iela.png        the street: wet cobbles from a photo, the rails drawn over them
  kaste.png       a wooden crate          apmale.png  a heap of granite setts
  alnis.png       the moose, from a photo

All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

import photosprite as ps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "games", "pedejais-tramvajs", "assets")
W, H = 320, 180
P = dict(balsam=(30, 26, 28), daugava=(36, 54, 79), tram=(63, 111, 168), carmine=(158, 43, 53),
         amber=(226, 163, 58), verdigris=(95, 168, 143), concrete=(142, 140, 132), plaster=(239, 230, 207))
BAYER = ps.BAYER4


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def lite(c, f=0.35):
    return mix(P[c] if isinstance(c, str) else c, (255, 250, 235), f)


def dark(c, f=0.35):
    return mix(P[c] if isinstance(c, str) else c, (20, 14, 22), f)


LIT = P["amber"]                        # window colours ambient.py looks for
UNLIT = dark("daugava", 0.3)


def crop(im, box):
    w, h = im.size
    x0, x1, y0, y1 = box
    return im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))


def shrink(im, size):
    """Photo -> lo pixels: a soft shrink to twice the size, then a box shrink."""
    im = im.resize((size[0] * 2, size[1] * 2), Image.LANCZOS)
    return im.resize(size, Image.BOX)


def ramp(t, tones, dither=1.0):
    """Lightness 0..1 -> one of a few tones, ordered dither between them (grainy 8-bit look)."""
    h, w = t.shape
    th = 0.5 + (np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w] - 0.5) * dither
    idx = np.clip(np.floor(t * (len(tones) - 1) + th), 0, len(tones) - 1).astype(int)
    return np.array(tones, np.uint8)[idx]


def norm(a, lo=2, hi=98):
    a0, a1 = np.percentile(a, lo), np.percentile(a, hi)
    return np.clip((a - a0) / max(1e-6, a1 - a0), 0, 1)


# ---------------------------------------------------------------- far skyline
SKYLINE = "validation/150d97334649f96f"      # Tampere roofline: spire, chimney, tower


def sky():
    """The drawn night sky (stars and moon stay where ambient.py twinkles them)."""
    far = Image.new("RGBA", (W, H), (*P["balsam"], 255))
    d = ImageDraw.Draw(far)
    for i in range(46):
        x, y = (i * 97 + 13) % W, (i * 53 + 7) % 78
        d.point((x, y), fill=P["plaster"] if i % 3 else P["concrete"])
    d.ellipse([250, 12, 266, 28], fill=P["plaster"])
    d.ellipse([255, 10, 269, 24], fill=P["balsam"])
    return far


def far_skyline():
    """A real roofline cut out of its sky by brightness, its top edge kept as the
    silhouette, the roofs inside it a few night tones by the photo's own shading."""
    im = crop(ps.photo(SKYLINE), (0.0, 0.56, 0.36, 0.50))
    ov = 40
    band_h = 64
    small = np.array(im.resize((W + ov, band_h), Image.LANCZOS)).astype(np.float32) / 255
    lum = small.mean(-1)
    blue = small[..., 2] - small[..., 0]
    sky_ = (lum > 0.62) | ((blue > 0.06) & (lum > 0.5))
    # the silhouette: from the first non-sky pixel of each column down
    solid = np.zeros_like(sky_)
    for x in range(W + ov):
        col = ~sky_[:, x]
        # ignore specks: need two solid pixels in a row
        run = col[:-1] & col[1:]
        y = int(np.argmax(run)) if run.any() else band_h - 1
        solid[y:, x] = True
    # cross-fade the right edge into the left so it tiles
    tops = solid.argmax(0).astype(np.float32)
    f = np.linspace(0, 1, ov)
    tops[:ov] = tops[W:W + ov] * (1 - f) + tops[:ov] * f
    tops = tops[:W]
    lum = lum.copy()
    lum[:, :ov] = lum[:, W:W + ov] * (1 - f) + lum[:, :ov] * f
    lum = lum[:, :W]
    tones = [dark("daugava", 0.5), dark("daugava", 0.36), dark("daugava", 0.24)]
    tex = ramp(norm(lum) * 0.999, tones)
    far = sky()
    arr = np.array(far)
    top = 100 - band_h                         # the roofs come down behind the blocks
    for x in range(W):
        y0 = int(round(tops[x]))
        arr[top + y0:top + band_h, x, :3] = tex[y0:, x]
        arr[top + band_h:, x, :3] = tones[1]
    # a few lit windows far off
    rng = random.Random(7)
    for _ in range(26):
        x = rng.randrange(W)
        y = rng.randrange(top + int(tops[x]) + 4, top + band_h + 30)
        arr[y, x, :3] = dark("amber", 0.35)
    Image.fromarray(arr).save(os.path.join(OUT, "fons_tali.png"), optimize=True)
    print("fons_tali: photo skyline")


# ---------------------------------------------------------------- apartment blocks
# (photo, crop box, kind): 'day' façades get their glass found and lit at random,
# 'night' ones already glow and only have their lit windows snapped to amber.
NIGHT_YARD = "test/d437e9434d4ff032"         # a block's yard at night
BLOCKS = [
    # x, top, width   photo                          crop (x0, x1, y0, y1)        kind
    (4, 70, 58, NIGHT_YARD, (0.03, 0.40, 0.12, 0.56), "night"),
    (66, 52, 44, "test/3c9a8acb5a091cc1", (0.48, 0.92, 0.05, 0.90), "day"),
    (114, 78, 70, "test/30272be4b215c07d", (0.0, 1.0, 0.26, 0.86), "day"),
    (190, 60, 50, "test/4d05c5eff296f5da", (0.0, 0.53, 0.0, 0.66), "day"),
    (246, 84, 70, "test/312953fd455deea8", (0.10, 0.58, 0.29, 0.79), "day"),
]
BASE = 146
KIOSK = "validation/87fc9b26afb5b4f2"        # green wooden booth


def facade(ref, box, size, kind, seed):
    """A photographed façade as a night block of lo pixels. The glass is found at
    four times the size (darker than the wall around it in a day photo, warm and
    bright in a night one), each pane is lit or dark at random, and shrunk with it."""
    from scipy import ndimage
    im = crop(ps.photo(ref), box)
    rng = random.Random(seed)
    if kind == "day":
        # windows sit on a grid: rows and columns where the façade is darker than
        # the wall around it; a pane is where a window row crosses a window column
        big = np.array(im.resize((size[0] * 2, size[1] * 2), Image.LANCZOS)).astype(np.float32) / 255
        blum = big.mean(-1)
        dark_ = np.clip(ndimage.uniform_filter(blum, 7) - blum, 0, 1)
        rows, cols = dark_.mean(1), dark_.mean(0)
        wr = rows > rows.mean() + 0.25 * rows.std()
        wc = cols > cols.mean() + 0.25 * cols.std()
        glass = wr[:, None] & wc[None, :] & (dark_ > 0.01)
    else:
        big = np.array(im.resize((size[0] * 4, size[1] * 4), Image.LANCZOS)).astype(np.float32) / 255
        blum = big.mean(-1)
        r, b = big[..., 0], big[..., 2]
        glass = (blum > ndimage.uniform_filter(blum, 15) + 0.1) & (blum > 0.45) & (r > b)
    lab, n = ndimage.label(glass)
    sizes = ndimage.sum(np.ones_like(blum), lab, range(1, n + 1))
    lit = np.zeros(n + 1, np.float32)
    keep = np.zeros(n + 1, bool)
    for i, a in enumerate(sizes, 1):
        if 3 <= a <= 120:                   # pane-sized; long dark bands are shadow
            keep[i] = True
            lit[i] = 1.0 if (kind == "night" or rng.random() < 0.32) else 0.0
    pane = keep[lab]
    lit_m = (lit[lab] > 0) & pane

    def down(m):
        return np.array(Image.fromarray((m * 255).astype(np.uint8)).resize(size, Image.BOX)) / 255

    pane_s, lit_s = down(pane), down(lit_m)
    small = np.array(shrink(im, size)).astype(np.float32) / 255
    lum = small.mean(-1)
    t = norm(lum)
    if kind == "night":
        t = np.clip(t * 1.3, 0, 1)
    tones = [dark("daugava", 0.6), dark("daugava", 0.42), dark("daugava", 0.2), mix(P["daugava"], P["concrete"], 0.25),
             mix(P["daugava"], P["concrete"], 0.45)]
    rgb = ramp(t * 0.999, tones, 0.5).astype(np.float32)
    rgb = rgb * 0.88 + small * 255 * 0.3 * 0.12          # a breath of the photo's own colour
    out = np.dstack([rgb.clip(0, 255).astype(np.uint8), np.full(lum.shape, 255, np.uint8)])
    out = np.array(ps.reduce_colours(Image.fromarray(out), 10, dither=False))
    for c in (LIT, UNLIT):                  # no wall pixel may take a window colour
        same = (out[..., :3] == c).all(-1)
        out[same, :3] = mix(c, (0, 0, 0), 0.08)
    out[(pane_s > 0.4) & (lit_s < 0.3), :3] = UNLIT
    out[lit_s >= 0.3, :3] = LIT
    out[0, :, :3] = lite("daugava", 0.12)          # roof edge
    out[:, 0, :3] = dark("daugava", 0.6)           # a dark rim between blocks
    out[:, -1, :3] = dark("daugava", 0.6)
    return Image.fromarray(out)


def kiosk():
    """The booth's glazing is lit from inside at night."""
    im = crop(ps.photo(KIOSK), (0.195, 0.855, 0.055, 0.96))
    small = np.array(shrink(im, (36, 27))).astype(np.float32) / 255
    lum = small.mean(-1)
    green = small[..., 1] - small[..., 0]
    glass = (lum > 0.55) & (green < 0.08)
    t = norm(lum)
    tones = [dark("verdigris", 0.75), dark("verdigris", 0.6), dark("verdigris", 0.45), dark("verdigris", 0.3)]
    rgb = ramp(t * 0.999, tones)
    warm = ramp(t * 0.999, [dark("amber", 0.3), P["amber"], lite("amber", 0.25)])
    rgb[glass] = warm[glass]
    rgb[0, :] = dark("concrete", 0.3)               # roof board
    out = np.dstack([rgb, np.full(lum.shape, 255, np.uint8)])
    return Image.fromarray(out)


def blocks():
    near = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for n, (bx, by, bw, ref, box, kind) in enumerate(BLOCKS):
        near.paste(facade(ref, box, (bw, BASE - by + 1), kind, n), (bx, by))
    near.paste(kiosk(), (148, 120))
    d = ImageDraw.Draw(near)
    for lx in (98, 238):                                       # street lamps (drawn)
        d.rectangle([lx, 96, lx + 1, 146], fill=P["concrete"])
        d.rectangle([lx - 5, 95, lx + 1, 96], fill=P["concrete"])
        d.rectangle([lx - 6, 97, lx - 3, 98], fill=P["amber"])
    d.rectangle([0, 37, W, 37], fill=P["concrete"])          # tram wire
    near.save(os.path.join(OUT, "fons_majas.png"), optimize=True)
    print("fons_majas: photo blocks and kiosk")


# ---------------------------------------------------------------- the street
COBBLES = "test/671b6dff28ea8e65"            # wet granite setts


def street():
    """Wet cobbles in two bands (the track bed darker), tiling every 160 px;
    the rails and the curb edge stay drawn lines."""
    im = ps.photo(COBBLES)
    tile_w, ov = 160, 24

    def band(box, h, tones, gain=1.0):
        a = np.array(crop(im, box).resize((tile_w + ov, h), Image.LANCZOS)).astype(np.float32) / 255
        lum = a.mean(-1)
        lum = lum - np.array(Image.fromarray((lum * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(12))) / 255.0          # flatten the light, keep the stones
        f = np.linspace(0, 1, ov)
        lum[:, :ov] = lum[:, tile_w:tile_w + ov] * (1 - f) + lum[:, :ov] * f
        t = np.clip(norm(lum[:, :tile_w]) * gain, 0, 0.999)
        return ramp(t, tones, 0.0)

    pave = band((0.0, 1.0, 0.42, 0.78), 30, [dark("concrete", 0.62), dark("concrete", 0.45),
                                              mix(dark("concrete", 0.3), P["tram"], 0.12),
                                              mix(P["concrete"], P["plaster"], 0.15)])
    bed = band((0.0, 1.0, 0.30, 0.42), 10, [dark("concrete", 0.72), dark("concrete", 0.6), dark("concrete", 0.48)])
    arr = np.zeros((H, W, 4), np.uint8)
    for x0 in range(0, W, tile_w):
        arr[150:180, x0:x0 + tile_w, :3] = pave
        arr[140:150, x0:x0 + tile_w, :3] = bed
    arr[140:, :, 3] = 255
    st = Image.fromarray(arr)
    d = ImageDraw.Draw(st)
    d.rectangle([0, 143, W, 143], fill=lite("concrete", 0.3))     # rails
    d.rectangle([0, 147, W, 147], fill=lite("concrete", 0.3))
    d.rectangle([0, 150, W, 150], fill=P["plaster"])              # curb edge
    d.rectangle([0, 151, W, 151], fill=dark("concrete", 0.5))
    st.save(os.path.join(OUT, "iela.png"), optimize=True)
    print("iela: photo cobbles")


# ---------------------------------------------------------------- props
CRATES = "test/351effda5aef584c"             # stacked fruit crates
BRICKS = "validation/4d6d17f9ed60e02b"       # a pallet of old bricks
MOOSE = "test/40df031fa97a66f0"              # a moose crossing a road, legs and all


def night(im, k=0.8, blue=0.12, toward=None):
    """Dim a cut-out a little and cool it toward the street light (or tint it
    toward another colour, by its lightness), alpha kept."""
    a = im.getchannel("A")
    rgb = np.array(im.convert("RGB")).astype(np.float32)
    if toward is not None:
        lum = rgb.mean(-1, keepdims=True) / 255
        rgb = rgb * 0.55 + lum * np.array(toward, np.float32) * 1.25 * 0.45
    rgb = rgb * k * (1 - blue) + np.array(P["daugava"], np.float32) * blue
    out = Image.fromarray(rgb.clip(0, 255).astype(np.uint8))
    out.putalpha(a)
    return out


def props():
    # the crate: one crate's face out of the stack, square on, no cut-out needed
    face = crop(ps.photo(CRATES), (0.035, 0.34, 0.36, 0.73)).convert("RGBA")
    face = face.resize((face.height, face.height), Image.LANCZOS)      # square, like the drawn crate
    ps.digitize(night(face, 0.95, 0.04, toward=mix(P["amber"], P["carmine"], 0.3)), (81, 81), (80, 76), colours=10, anchor="bottom",
                contrast=1.5, colour=1.5, dither=False).resize((81, 81), Image.NEAREST).save(os.path.join(OUT, "kaste.png"))
    # the heap: bricks greyed toward granite setts
    cut = ps.largest_part(ps.cutout(crop(ps.photo(BRICKS), (0.15, 0.93, 0.28, 0.95))))
    ps.digitize(night(cut, 0.8, 0.1), (90, 64), (88, 60), colours=12, anchor="bottom",
                colour=0.6, contrast=1.5).crop((0, 1, 90, 64)).save(os.path.join(OUT, "apmale.png"))
    print("kaste, apmale: photo props")


def moose():
    """The moose hangs on its 624-high canvas like the drawn one: belly at the
    squat line (y 496), hooves on the pavement (about y 614), head toward the hare."""
    cut = ps.largest_part(ps.cutout(crop(ps.photo(MOOSE), (0.33, 0.775, 0.43, 0.92))))
    cut = cut.crop(cut.getbbox())
    w, h = cut.size
    belly = int(h * 0.5)                   # stretch the legs, not the body, so the hare fits under
    legs = cut.crop((0, belly, w, h)).resize((w, int((h - belly) * 1.75)), Image.LANCZOS)
    tall = Image.new("RGBA", (w, belly + legs.height), (0, 0, 0, 0))
    tall.paste(cut.crop((0, 0, w, belly)), (0, 0))
    tall.paste(legs, (0, belly))
    body = ps.digitize(night(tall, 0.95, 0.06), (232, 618), (228, 330), colours=16,
                       anchor="bottom", contrast=1.25)
    spr = Image.new("RGBA", (232, 624), (0, 0, 0, 0))
    spr.paste(body, (0, 0))
    spr.save(os.path.join(OUT, "alnis.png"))
    a = np.array(spr)[..., 3] > 0
    rows = a.sum(1)
    print("alnis: photo moose, rows", int(np.argmax(rows > 0)), "-", int(len(rows) - np.argmax(rows[::-1] > 0)))


if __name__ == "__main__":
    far_skyline()
    blocks()
    street()
    props()
    moose()
