#!/usr/bin/env python3
"""Digitized photo sprites and backdrops for the two games set at home (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_homes.py

Dīvāns (games/divans/assets):
  divans_1.png, divans_2.png   an old fringed sofa from the front, recoloured to the game's red, one per
                               carrying span (one player, two players); the game shears it to the tilt
  spilvens.png                 a mustard cushion
  kakis_sez.png, kakis_iet.png the cat sitting and walking
  kastes.png, rati.png,        boxes, a pram and a bicycle (stood up on its back wheel, as in any
  ritenis.png, lampa.png       stairwell) and a lamp shade, each drawn stretched to its box from the rules;
                               the pram carries a pile of the boxes, so it reaches as high as the rules say
  durvis.png, logs.png         a flat door and a landing window, 8-bit lo pieces of the stairwell

Rīta rosme (games/rita-rosme/assets):
  fasade.png                   a Lasnamäe panel block, rebuilt from one photo panel by panel so its windows sit
                               exactly where the game puts its neighbours (their glass is left open)
  pagalms.png                  the courtyard grass and the paved strip, from the same photo
  radio.png                    an old transistor radio

All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os

import numpy as np
from PIL import Image, ImageEnhance

import photosprite as ps
from digitize_games import crop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELL = 2

# palette (engine/rbg/palette.py)
BALSAM = (30, 26, 28)
DAUGAVA = (36, 54, 79)
TRAM = (63, 111, 168)
BRICK = (200, 85, 61)
VERDIGRIS = (95, 168, 143)
CONCRETE = (142, 140, 132)
PLASTER = (239, 230, 207)

SOFA_RAMP = [(46, 16, 22), (100, 32, 36), (150, 54, 50), (196, 98, 80), (234, 170, 140)]
CAT_RAMP = [(18, 15, 18), (44, 40, 44), (78, 72, 76), (124, 116, 118), (186, 176, 170)]

PANEL = "test/93fedc2a5e469045"      # a Lasnamäe (Tallinn) panel block, its courtyard grass and paving


def out(game, name):
    d = os.path.join(ROOT, "games", game, "assets")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name + ".png")


# ---------------------------------------------------------------- helpers
def cut(ref, box, pad=0.04):
    return tight(ps.largest_part(ps.cutout(crop(ps.photo(ref), box, pad))))


def tight(rgba):
    a = np.array(rgba.getchannel("A"))
    return rgba.crop(Image.fromarray(np.where(a > 40, 255, 0).astype(np.uint8)).getbbox())


def resize(rgba, size):
    """Premultiplied resize, so the cut-away background never bleeds into the edge."""
    arr = np.array(rgba.convert("RGBA")).astype(np.float32)
    arr[..., :3] *= arr[..., 3:4] / 255.0
    im = Image.fromarray(arr.clip(0, 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    arr = np.array(im).astype(np.float32)
    arr[..., :3] = arr[..., :3] * 255.0 / arr[..., 3:4].clip(1, 255)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def recolour(rgba, ramp, amount, lift=1.0):
    """Map brightness onto a palette ramp and blend it over the photo's own colour."""
    arr = np.array(rgba.convert("RGBA")).astype(np.float32)
    lum = np.clip(arr[..., :3].mean(-1) / 255.0 * lift, 0, 1)
    ramp = np.array(ramp, np.float32)
    t = lum * (len(ramp) - 1)
    i = np.clip(np.floor(t).astype(int), 0, len(ramp) - 2)
    f = (t - i)[..., None]
    col = ramp[i] * (1 - f) + ramp[i + 1] * f
    arr[..., :3] = arr[..., :3] * (1 - amount) + col * amount
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def bands(rgba, cuts, heights, width):
    """Stack horizontal bands of rgba (cut at fractions `cuts`) each resized to its own height."""
    w, h = rgba.size
    edges = [0.0] + list(cuts) + [1.0]
    parts = []
    for (a, b), hh in zip(zip(edges, edges[1:]), heights):
        parts.append(resize(rgba.crop((0, int(a * h), w, int(b * h))), (width, max(1, int(hh)))))
    outim = Image.new("RGBA", (width, sum(p.height for p in parts)), (0, 0, 0, 0))
    y = 0
    for p in parts:
        outim.alpha_composite(p, (0, y))
        y += p.height
    return outim


def fill(rgba, canvas, colours=20, **kw):
    """Digitize so the subject's outline lands exactly on the canvas edges (the rules' box)."""
    fit = (canvas[0] - 2 * CELL, canvas[1] - 2 * CELL)
    im = resize(rgba, (fit[0] * 2, fit[1] * 2))
    return ps.digitize(im, canvas, fit, colours=colours, cell=CELL, anchor="bottom", **kw)


def lo_piece(im, size, colours, tint=None, amount=0.0, contrast=1.1, colour=1.0):
    return ps.backdrop(im, size=size, colours=colours, tint=tint, tint_amount=amount, contrast=contrast,
                       colour=colour, dither=False)


# ---------------------------------------------------------------- Dīvāns
def sofa(sofa_cut, width_lo):
    """The fringed sofa as a long, low carrying shape: arms kept, the seat stretched,
    the high back pressed down. 22 lo units tall: back 9, seat and fringe 13."""
    w, h = sofa_cut.size
    k = 8                                                   # working pixels per lo unit
    back, front = 9 * k, 13 * k
    sv = front / (h * 0.48)                                 # the seat's own scale
    arm = int(w * 0.2 * sv * 1.2)
    full_w = width_lo * k

    def column(x0, x1, ww):
        return bands(sofa_cut.crop((int(x0 * w), 0, int(x1 * w), h)), [0.52], [back, front], ww)
    left = column(0.0, 0.2, arm)
    mid = column(0.2, 0.8, full_w - 2 * arm)
    right = column(0.8, 1.0, arm)
    im = Image.new("RGBA", (full_w, back + front), (0, 0, 0, 0))
    im.alpha_composite(mid, (arm, 0))
    im.alpha_composite(left, (0, 0))
    im.alpha_composite(right, (full_w - arm, 0))
    im = recolour(im, SOFA_RAMP, 0.82, lift=1.05)
    return fill(im, (width_lo * 4, 22 * 4), colours=18, contrast=1.25)


def divans():
    g = "divans"
    sc = cut("test/4d93eeb1403977d7", (0.07, 0.92, 0.03, 0.93))
    # the sofa spans from 8 lo units outside the left carrying point to 8 outside the right
    sofa(sc, int(205 - 115) + 18).save(out(g, "divans_1"))
    sofa(sc, int(220 - 100) + 18).save(out(g, "divans_2"))

    c = cut("test/0f6884fe4916c322", (0.08, 0.72, 0.33, 1.0))
    c = c.transpose(Image.FLIP_TOP_BOTTOM)                  # its floppy edge down, sitting on the seat
    ps.digitize(c, (60, 48), (56, 44), colours=12, cell=CELL, anchor="bottom", rotate=-5).save(out(g, "spilvens"))

    cat = recolour(cut("test/048c5a3cccc35143", (0.0, 1.0, 0.0, 1.0)), CAT_RAMP, 0.6, lift=1.6)
    ps.digitize(cat, (56, 64), (52, 60), colours=10, cell=CELL, anchor="bottom",
                contrast=1.3).save(out(g, "kakis_sez"))
    walk = recolour(cut("test/0bf0f85a86ad212f", (0.15, 0.9, 0.08, 0.92)), CAT_RAMP, 0.9, lift=0.6)
    ps.digitize(walk, (80, 52), (76, 48), colours=10, cell=CELL, anchor="bottom",
                contrast=1.3).save(out(g, "kakis_iet"))

    # boxes: the photographed stack twice, the top one turned round, 26 x 70 lo units
    b = cut("test/159b0499772cbabf", (0.48, 0.95, 0.15, 1.0))
    top = b.transpose(Image.FLIP_LEFT_RIGHT)
    stack = Image.new("RGBA", (b.width, b.height * 2), (0, 0, 0, 0))
    stack.alpha_composite(top, (0, 0))
    stack.alpha_composite(b, (0, b.height))
    fill(stack, (26 * 4, 70 * 4), colours=14).save(out(g, "kastes"))

    # the pram, piled with the moving day's boxes up to the rules' height (30 x 70 lo units)
    p = cut("test/c6c113bc99582bfe", (0.02, 0.99, 0.04, 0.88))
    W, H = 30 * 8, 70 * 8
    ph = round(p.height * W / p.width)
    pram = resize(p, (W, ph))
    tub = H - ph + round(ph * 0.42)                       # the boxes stand in the tub, down to here
    bw = round(tub * stack.width / stack.height)
    load = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    load.alpha_composite(resize(stack, (bw, tub)), (round(W * 0.62 - bw / 2), 0))
    load.alpha_composite(pram, (0, H - ph))
    fill(load, (30 * 4, 70 * 4), colours=18).save(out(g, "rati"))

    bike = cut("test/13f0417ed3a015a6", (0.0, 1.0, 0.06, 0.97)).rotate(90, expand=True, resample=Image.BICUBIC)
    fill(tight(bike), (40 * 4, 74 * 4), colours=14, contrast=1.3).save(out(g, "ritenis"))

    lamp = cut("test/52abd853c176b087", (0.0, 1.0, 0.0, 1.0))
    fill(lamp, (16 * 4, 9 * 4), colours=10).save(out(g, "lampa"))

    # a flat door, its number plate painted over with the oak below it
    d = crop(ps.photo("test/39053402594ca414"), (0.145, 0.78, 0.062, 0.94), 0.0)
    w, h = d.size
    patch = d.crop((int(0.36 * w), int(0.40 * h), int(0.64 * w), int(0.50 * h)))
    d.paste(patch, (int(0.36 * w), int(0.20 * h)))
    door = lo_piece(d, (30, 75), 16, tint=(96, 40, 34), amount=0.38, contrast=1.45)
    door.save(out(g, "durvis"))

    win = crop(ps.photo("test/1aa8469f9d910ff0"), (0.0, 0.475, 0.0, 0.99), 0.0)
    lo_piece(win, (34, 40), 14, tint=TRAM, amount=0.18, contrast=1.15).save(out(g, "logs"))


# ---------------------------------------------------------------- Rīta rosme
# windows of the photo's right-hand section, orig pixels (x0, y0, x1, y1), outer frame
WINDOWS = [(934, 125, 965, 157), (935, 183, 967, 215), (937, 243, 969, 275), (866, 136, 896, 168),
           (868, 194, 898, 226), (870, 252, 899, 284)]
OPEN_WINDOW = (871, 310, 901, 342)                     # dark, its sash open: the radio's window
TILE, WX, WY, WW, WH = 38, 14, 14, 22, 20              # a panel and the window in it, as game.py draws them
HEADS = [(x, y) for y in (40, 78) for x in range(14, 320 - 60, 38)]   # game.py self.heads
HOUSE_Y, HOUSE_H = 26, 112


def panel_tile(im, win):
    x0, y0, x1, y1 = win
    ww, wh = x1 - x0, y1 - y0
    box = (x0 - WX / WW * ww, y0 - WY / WH * wh, x1 + (TILE - WX - WW) / WW * ww, y1 + (TILE - WY - WH) / WH * wh)
    return im.crop(tuple(int(round(v)) for v in box)).resize((TILE, TILE), Image.LANCZOS)


def facade():
    im = ps.photo(PANEL)
    im = ImageEnhance.Contrast(im).enhance(1.15)
    tiles = [panel_tile(im, w) for w in WINDOWS]
    wall = tiles[0].crop((0, 0, TILE, WY - 1)).resize((TILE, TILE), Image.LANCZOS)   # a panel with no window
    house = Image.new("RGB", (320, HOUSE_H))
    for col in range(0, 320 // TILE + 1):
        for row in range(3):
            tile = wall if row == 2 and col < 2 else tiles[(col * 5 + row * 3) % len(tiles)]
            house.paste(tile, (col * TILE, row * TILE))
    # the radio's window, bottom left: the open one, made wide
    ox0, oy0, ox1, oy1 = OPEN_WINDOW
    radio_win = im.crop((ox0 - 1, oy0 - 1, ox1 + 1, oy1 + 1)).resize((44, 28), Image.LANCZOS)
    rw = np.array(radio_win).astype(np.float32)
    rw[2:-2, 2:-2] *= 0.42                                        # a dim room behind, so the radio stands out
    house.paste(Image.fromarray(rw.astype(np.uint8)), (17, 110 - HOUSE_Y))
    arr = np.array(house).astype(np.float32)
    arr = arr * 0.82 + np.array(CONCRETE, np.float32) * 0.18
    seam = np.array((96, 94, 90), np.float32)
    for x in range(0, 320, TILE):                                  # the panel joints
        arr[:, x] = arr[:, x] * 0.45 + seam * 0.55
    for y in (0, TILE, 2 * TILE):
        arr[y] = arr[y] * 0.45 + seam * 0.55
    arr[0:2] = arr[0:2] * 0.4 + np.array(BALSAM, np.float32) * 0.6  # the roof edge
    house = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    house.putalpha(255)
    house = ps.reduce_colours(house, 20, dither=False)
    # open glass where the neighbours appear: game.py draws the lit or dark pane behind the house
    a = np.array(house)
    for x, y in HEADS:
        y -= HOUSE_Y
        a[y + 1:y + WH - 1, x + 1:x + WW - 1, 3] = 0
        a[y + 1:y + WH - 1, x + 11:x + 13, 3] = 255                # the mullion
    Image.fromarray(a).save(out("rita-rosme", "fasade"))


def courtyard():
    im = ps.photo(PANEL)
    grass = im.crop((0, 640, 1024, 686)).resize((320, 22), Image.LANCZOS)
    paving = im.crop((260, 700, 1024, 768)).resize((320, 14), Image.LANCZOS)
    front = im.crop((0, 660, 1024, 690)).resize((320, 6), Image.LANCZOS)
    yard = Image.new("RGB", (320, 42))
    yard.paste(grass, (0, 0))
    yard.paste(paving, (0, 22))
    yard.paste(front, (0, 36))
    arr = np.array(yard).astype(np.float32)
    arr[:22] = arr[:22] * 0.75 + np.array(VERDIGRIS, np.float32) * 0.25 * 0.8
    arr[22:36] = arr[22:36] * 0.8 + np.array(CONCRETE, np.float32) * 0.2
    arr[36:] = arr[36:] * 0.75 + np.array(VERDIGRIS, np.float32) * 0.25 * 0.8
    yard = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    lo_piece(yard, (320, 42), 16, contrast=1.05).save(out("rita-rosme", "pagalms"))


def rita_rosme():
    facade()
    courtyard()
    r = cut("test/cb6e95de20400b16", (0.04, 0.93, 0.1, 0.83))
    ps.digitize(r, (112, 64), (108, 60), colours=14, cell=CELL, anchor="bottom", contrast=1.25).save(
        out("rita-rosme", "radio"))


def main():
    divans()
    rita_rosme()
    for g in ("divans", "rita-rosme"):
        d = os.path.join(ROOT, "games", g, "assets")
        for f in sorted(os.listdir(d)):
            im = Image.open(os.path.join(d, f))
            print(f"{g}/{f}: {im.size} {os.path.getsize(os.path.join(d, f))} bytes")


if __name__ == "__main__":
    main()
