#!/usr/bin/env python3
"""Digitized photo scenery for Tirgus cirtiens (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_market.py

Writes new files next to the ones games/tirgus-cirtiens/make_assets.py draws
(nothing it writes is touched):

  lo/haless.png    the market pavilions behind the stall, an 8-bit lo layer (320 x 120,
                   the sky left transparent so the drifting clouds show through)
  lo/lete_foto.png the counter front, awning valance and market floor (320 x 180 lo layer)
  hd/lete_foto_hd.png  the same, scaled up four times for the sprite layer
  hd/svari_foto.png    the market scale, a digitized cut-out (needle drawn by the game)

The pavilions are a generic arched-gable hall of our own shape, faced with real
photographed materials: a block wall, its glass-block window band and a corrugated
roof (one sports-hall photo). The awning valance takes its folds and scalloped hem
from a garden awning photo, the counter its boards from a weathered plank wall, the
floor the same hall's concrete. The floor carries no painted marks.
All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import math
import os

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

import photosprite as ps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "games", "tirgus-cirtiens", "assets")

HALL = "test/cd8b201d73fe64dd"        # empty sports hall: block walls, glass-block windows, corrugated roof
AWNING = "test/66971d46b0209da9"      # striped garden awning with a scalloped valance over a plank fence
SCALE = "test/4ebfa52f6d06a18c"
WOOD = "test/02e4ed82c924eb5f"        # weathered horizontal planks       # a dial kitchen scale with a steel bowl

P = dict(
    balsam=(30, 26, 28), daugava=(36, 54, 79), tram=(63, 111, 168),
    carmine=(158, 43, 53), brick=(200, 85, 61), amber=(226, 163, 58),
    verdigris=(95, 168, 143), concrete=(142, 140, 132), plaster=(239, 230, 207),
)


def crop(im, box):
    W, H = im.size
    x0, x1, y0, y1 = box
    return im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))


def arr(im):
    return np.array(im.convert("RGB")).astype(np.float32)


def tone(a, dark, light, amount=1.0, gamma=1.0):
    """Recolour by brightness onto a two-colour ramp from the game's palette, keeping a little photo colour."""
    lum = a.mean(-1, keepdims=True) / 255.0
    lum = (lum - lum.min()) / max(1e-3, lum.max() - lum.min())
    lum = lum ** gamma
    ramp = np.array(dark, np.float32) * (1 - lum) + np.array(light, np.float32) * lum
    return a * (1 - amount) + ramp * amount


def norm_contrast(a, lo=2, hi=98):
    """Stretch a texture to the full range (robust percentiles), per image."""
    l, h = np.percentile(a, lo), np.percentile(a, hi)
    return ((a - l) / max(1.0, h - l) * 255).clip(0, 255)


def tex(ref, box, size):
    return arr(crop(ps.photo(ref), box).resize(size, Image.LANCZOS))


def mix(c, t, f):
    return tuple(round(a + (b - a) * f) for a, b in zip(c, t))


# ------------------------------------------------------------------ pavilions
def halls():
    W, H = 320, 120
    PW, TOP, EAVE = 62, 30, 58                         # pavilion width, arch crown, where the arch meets the wall
    wall = norm_contrast(tex(HALL, (0.235, 0.575, 0.27, 0.53), (PW, 62 - 8)))      # block wall + window band
    block = norm_contrast(tex(HALL, (0.085, 0.205, 0.21, 0.36), (PW, EAVE - TOP)))  # plain block wall
    glass = norm_contrast(tex(HALL, (0.245, 0.405, 0.43, 0.505), (PW, EAVE - TOP)))  # glass blocks
    roof = norm_contrast(tex(HALL, (0.10, 0.62, 0.0, 0.10), (PW + 4, 6)))           # corrugated sheet
    plinth = norm_contrast(tex(HALL, (0.15, 0.62, 0.505, 0.58), (PW, 8)))           # concrete at the foot
    link = norm_contrast(tex(HALL, (0.40, 0.44, 0.22, 0.48), (6, H - EAVE - 4)))     # a pillar, as the link wall

    face_d, face_l = mix(P["concrete"], P["balsam"], 0.45), mix(P["concrete"], P["plaster"], 0.55)
    win_d, win_l = mix(P["daugava"], P["balsam"], 0.35), mix(P["tram"], P["plaster"], 0.55)
    wall_t = tone(wall, face_d, face_l, 0.88)
    # the window band is the bright part of the wall photo: turn it into glass that reflects the sky
    bright = (wall.mean(-1) > 200)[..., None]
    wall_t = np.where(bright, tone(wall, win_d, win_l, 0.9, 1.6), wall_t)
    block_t = tone(block, face_d, face_l, 0.88)
    glass_t = tone(glass, win_d, win_l, 0.9, 1.4)
    roof_t = tone(roof, mix(P["concrete"], P["balsam"], 0.7), mix(P["concrete"], P["balsam"], 0.15), 0.9)
    plinth_t = tone(plinth, mix(P["concrete"], P["balsam"], 0.55), P["concrete"], 0.9)
    link_t = tone(link, mix(P["concrete"], P["balsam"], 0.25), mix(P["concrete"], P["plaster"], 0.7), 0.9)

    out = np.zeros((H, W, 4), np.float32)
    R = PW / 2
    for i in range(5):
        x0 = -14 + i * 68
        cx = x0 + R
        for y in range(TOP - 2, H):
            for x in range(x0 - 2, x0 + PW + 2):
                if not 0 <= x < W:
                    continue
                lx, ly = x - x0, y - TOP
                dx = (x + 0.5 - cx) / R
                if y < EAVE:                                   # the arched gable
                    k = (EAVE - y - 0.5) / (EAVE - TOP)        # 0 at the eave, 1 at the crown
                    edge = math.sqrt(max(0.0, 1 - k * k))      # half-width of the arch at this height
                    if abs(dx) > edge + 2.6 / R:
                        continue
                    if abs(dx) > edge:                         # the roof sheet seen edge on, over the gable
                        c = roof_t[min(5, int((abs(dx) - edge) * R * 2)), (x - x0 + 2) % (PW + 4)]
                        out[y, x] = (*c, 255)
                        continue
                    if not 0 <= lx < PW:
                        continue
                    # a half-moon lunette of glass blocks in the gable
                    rr = math.hypot(dx * R, (EAVE - y - 0.5) * R / (EAVE - TOP) * 0.95)
                    c = glass_t[ly, lx] if 8 < rr < R - 6 and y < EAVE - 2 else block_t[ly, lx]
                    if 7 < rr <= 8 or R - 6 <= rr < R - 5:
                        c = np.array(face_d)                   # frame of the lunette
                    out[y, x] = (*c, 255)
                else:
                    if not 0 <= lx < PW:
                        continue
                    wy = y - EAVE
                    if y == EAVE or y == EAVE + 1:             # cornice
                        c = np.array(mix(P["concrete"], P["balsam"], 0.3 if y == EAVE else 0.1))
                    elif wy < 62 - 8:
                        c = wall_t[wy, lx]
                    else:
                        c = plinth_t[wy - (62 - 8), lx]
                    if 24 <= lx < 38 and y >= 96:              # the doorway into the hall: deep shade
                        c = tone(c[None, None], P["balsam"], mix(P["balsam"], P["daugava"], 0.6), 0.85)[0, 0]
                        if lx in (24, 37) or y == 96:
                            c = np.array(mix(P["concrete"], P["balsam"], 0.55))
                    out[y, x] = (*c, 255)
        for y in range(EAVE + 4, H):                           # the low link wall to the next pavilion
            for x in range(x0 + PW, x0 + PW + 6):
                if 0 <= x < W:
                    out[y, x] = (*link_t[y - EAVE - 4, x - x0 - PW], 255)
    # a soft vertical light: brighter high up, a touch of haze so the halls sit back
    rows = np.linspace(0, 1, H)[:, None, None]
    haze = np.array(mix(P["plaster"], P["tram"], 0.3), np.float32)
    out[..., :3] = out[..., :3] * (0.82 + 0.18 * (1 - rows)) * 0.85 + haze * 0.15
    im = Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA")
    return ps.reduce_colours(im, 18, dither=True)


# ------------------------------------------------------------------ counter and floor
def lete():
    W = 320
    out = np.zeros((180, W, 4), np.float32)
    ink = np.array(P["balsam"], np.float32)

    # awning valance, 116..126: carmine and plaster stripes over the folds and scalloped hem of a real
    # awning valance (its own stripes are too fine for this grid; its light and shade are kept)
    val = crop(ps.photo(AWNING), (0.42, 0.98, 0.43, 0.515)).convert("L")
    val = val.resize((W // 10, 10), Image.BOX).resize((W, 10), Image.BILINEAR)   # only the broad folds
    shade = norm_contrast(np.array(val).astype(np.float32))[..., None] / 255.0
    stripe = (np.arange(W) // 16 % 2 == 0)[None, :, None]
    base = np.where(stripe, np.array(P["carmine"], np.float32), np.array(P["plaster"], np.float32))
    v = base * (0.62 + 0.5 * shade)
    alpha = np.ones((10, W), np.float32)
    for x in range(W):                                           # scallops along the hem
        drop = int(round(1.6 * math.sin((x % 16) / 16 * math.pi)))
        alpha[8 + drop:, x] = 0
        v[7 + drop, x] *= 0.7
    gap = np.array(mix(P["brick"], P["balsam"], 0.7), np.float32)  # the shade the hem casts on the counter
    out[116:126, :, :3] = np.where(alpha[..., None] > 0, v, gap)
    out[116:126, :, 3] = 255
    out[116, :, :3] = ink
    # counter front, 126..152: two courses of weathered boards cut from a photographed plank wall,
    # stained brick-red, laid in 80-wide lengths with their joints staggered
    wood = ps.photo(WOOD)
    boards = [crop(wood, (0.0, 1.0, y0, y0 + 0.30)) for y0 in (0.02, 0.35, 0.67)]
    front = np.zeros((26, W, 3), np.float32)
    n = 0
    for row, (y0, h) in enumerate(((0, 13), (13, 13))):
        x = -40 * row
        while x < W:
            b = boards[n % 3].resize((80, h), Image.LANCZOS)
            if n % 2:
                b = b.transpose(Image.FLIP_LEFT_RIGHT)
            b = b.filter(ImageFilter.UnsharpMask(radius=1, percent=120, threshold=0))
            seg = norm_contrast(arr(b), 2, 98)
            x0, x1 = max(0, x), min(W, x + 80)
            front[y0:y0 + h, x0:x1] = seg[:, x0 - x:x1 - x]
            front[y0:y0 + h, x0] *= 0.55                         # the joint
            front[y0 + h - 1, x0:x1] *= 0.6                      # shadow under the board
            x += 80
            n += 1
    front = tone(front, mix(P["brick"], P["balsam"], 0.72), mix(mix(P["brick"], P["amber"], 0.55), P["plaster"], 0.15),
                 0.75, 1.2)
    out[126:152, :, :3] = front
    out[126:152, :, 3] = 255
    out[126, :, :3] = mix(P["brick"], P["plaster"], 0.3)
    out[150:152, :, :3] = ink
    # market floor, 152..180: the hall's own concrete floor
    fl = norm_contrast(tex(HALL, (0.40, 0.98, 0.62, 0.80), (W, 28)), 2, 98)
    floor = tone(fl, mix(P["concrete"], P["balsam"], 0.55), mix(P["concrete"], P["plaster"], 0.1), 0.88)
    for y in range(28):                                          # darker under the counter's shadow
        floor[y] *= 0.72 + 0.28 * min(1.0, y / 8)
    out[152:180, :, :3] = floor
    out[152:180, :, 3] = 255
    # each band gets its own small palette, so the carmine of the awning never speckles the wood
    im = Image.new("RGBA", (W, 180), (0, 0, 0, 0))
    for y0, y1, n, dith in ((116, 126, 8, False), (126, 152, 12, True), (152, 180, 10, True)):
        band = Image.fromarray(out[y0:y1].clip(0, 255).astype(np.uint8), "RGBA")
        im.paste(ps.reduce_colours(band, n, dither=dith), (0, y0))
    # drawn on top, crisp: the bill board for the takings
    im = im.copy()
    px = im.load()

    def r(x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                px[xx, yy] = c + (255,)
    r(232, 129, 80, 20, P["balsam"])
    r(233, 130, 78, 18, P["plaster"])
    return im


# ------------------------------------------------------------------ the scale
SCALE_H = 34                 # lo units the scale is drawn at
SCALE_DIAL = (0.505, 0.62, 0.205)   # dial centre (x, y) and radius, as fractions of the cut-out's width/height/width


def svari():
    im = ps.photo(SCALE)
    cut = ps.largest_part(ps.cutout(im))
    # wipe the maker's print off the dial: a clean white face with ticks; the game draws its needle
    W, H = cut.size
    box = Image.fromarray(np.where(np.array(cut.getchannel("A")) > 40, 255, 0).astype(np.uint8)).getbbox()
    cut = cut.crop(box)
    W, H = cut.size
    a = np.array(cut).astype(np.float32)
    cx, cy, r = SCALE_DIAL[0] * W, SCALE_DIAL[1] * H, SCALE_DIAL[2] * W
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.hypot(xx - cx, yy - cy)
    face = d < r * 0.97
    a[face, :3] = P["plaster"]
    ang = np.arctan2(yy - cy, xx - cx)
    ticks = face & (d > r * 0.78) & (np.abs(((ang / (2 * np.pi) * 24) % 1) - 0.5) > 0.38)
    a[ticks, :3] = P["balsam"]
    a[face & (d > r * 0.95), :3] = mix(P["concrete"], P["balsam"], 0.4)
    cut = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
    k = 4
    hh = SCALE_H * k
    ww = round(W / H * hh)
    canvas = (ww + 8 + (ww % 2), hh + 4)
    return ps.digitize(cut, canvas, (ww, hh), colours=20, cell=2, anchor="bottom", contrast=1.1, colour=1.0)


def main():
    halls().save(os.path.join(ASSETS, "lo", "haless.png"))
    counter = lete()
    counter.save(os.path.join(ASSETS, "lo", "lete_foto.png"))
    counter.resize((1280, 720), Image.NEAREST).save(os.path.join(ASSETS, "hd", "lete_foto_hd.png"))
    s = svari()
    s.save(os.path.join(ASSETS, "hd", "svari_foto.png"))
    print("scale sprite", s.size)
    print("photos:", ", ".join(f"{v}/{k}" for k, v in ps.used.items()))


if __name__ == "__main__":
    main()
