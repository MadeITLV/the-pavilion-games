#!/usr/bin/env python3
"""Digitized photo sprites and scenery for Mikriņš (polish round 10).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_mikrins.py

Writes into games/mikrins/assets (makoni.png, the clouds, is made by
tools/digitize_games.py --scenery and left alone):

  hd sprites, 4 pixels per lo unit, drawn with g.sprite:
    mikrins.png        a RAF-2203 minibus from behind, built from photo parts (45 x 44 lo units, as rules.BUS_HALF)
    zigulis_0..3.png   a GAZ-21 Volga from behind in four paints (cropped to the car: its width is th.half * 2)
    tramvajs.png       a red and cream tram head-on (cropped to the tram)
    bedre.png          a water-filled pothole (cropped to the hole)
  lo layers, scaled by the game once per size and cached:
    fasade_0..4.png    house fronts along the street, at 2 pixels per lo unit
    pietura.png        the round "H" bus stop plate, at 2 pixels per lo unit
    silueta.png        the old town's towers on the horizon, 360 x 46 lo pixels

All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

import photosprite as ps
from digitize_games import crop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "games", "mikrins", "assets")

# engine/rbg/palette.py
BALSAM = (24, 18, 24)
DAUGAVA = (36, 54, 79)
TRAM = (63, 111, 168)
VERDIGRIS = (88, 160, 140)
AMBER = (232, 170, 60)
CARMINE = (190, 50, 60)
BRICK = (150, 72, 52)
CONCRETE = (142, 140, 132)
PLASTER = (239, 230, 207)

VAN = "test/80a565efffd3c695"         # a white Mercedes Vito from behind
SEDAN = "test/aca0707ff28643ea"       # a GAZ-21 Volga from the rear three-quarter
OLDS = "test/5dd6d76d3a402eef"        # a 1957 Oldsmobile from behind: the minibus's window, lamps, bumper, tyres
TRAMCAR = "test/989532067e3483bb"     # a Toronto streetcar head-on, red and cream like a Riga Tatra
POTHOLE = "test/035c2cfd1aaed54a"     # Toronto potholes
STOP = "test/03390446d74c6576"        # a Berlin "H" stop sign
TOWERS = [                            # spires for the skyline: (photo, crop, height in lo px, x of its middle)
    ("test/e66feeca30f56dfa", (0.22, 0.66, 0.0, 0.62), 30, 52),       # Prague old town hall tower
    ("test/4b2356a2d405e7d4", (0.46, 0.76, 0.08, 0.66), 45, 128),     # a tall white steeple
    ("test/58f451b8ee77b512", (0.30, 0.72, 0.0, 0.66), 38, 214),      # Kraków, St Mary's two towers
    ("test/e66feeca30f56dfa", (0.22, 0.66, 0.0, 0.62), 24, 300),
]
FACADES = [                           # house fronts: (photo, crop, tint, tint amount)
    ("test/c4e179c1a2aa1672", (0.05, 0.91, 0.02, 0.77), VERDIGRIS, 0.12),
    ("test/5807548c98054d4b", (0.24, 0.80, 0.30, 0.97), BRICK, 0.12),
    ("test/ee7153412fc73f18", (0.17, 0.88, 0.37, 0.71), PLASTER, 0.10),
    ("test/fed5e511958f0d8e", (0.0, 1.0, 0.08, 0.92), AMBER, 0.12),
    ("test/01f110a4290f3df0", (0.18, 0.82, 0.30, 0.88), CONCRETE, 0.12),
]
PAINTS = [CARMINE, (226, 190, 80), (96, 150, 120), (236, 226, 200)]     # the cars' colours, as game.CARS


def path(name):
    return os.path.join(OUT, name + ".png")


def tight(im):
    """Crop a sprite to its opaque pixels."""
    return im.crop(im.getchannel("A").getbbox())


def cut(ref, box, pad=0.03):
    return ps.largest_part(ps.cutout(crop(ps.photo(ref), box, pad)))


class Filled:
    """An ImageDraw whose shapes are filled white: for drawing masks."""

    def __init__(self, draw):
        self.draw = draw

    def __getattr__(self, name):
        fn = getattr(self.draw, name)
        return lambda *a, **k: fn(*a, fill=255, **k)


def minibus():
    """A RAF-2203 "Latvija", the Riga route taxi, from behind and a little from the
    left, rebuilt from photo parts (no CC BY photo of a RAF exists in Open Images):
    the paint is a real van panel's grain coloured cream, with a red band; the rear
    window, the round tail lamps, the chrome bumper and the tyres are cut from the
    1957 Oldsmobile's back. Drawn at 8 px per lo unit, then digitized like the rest.
    The window and lamps sit where game.py's BUS_WINDOW and BUS_LIGHTS expect them."""
    S = 8                                                                    # px per lo unit while building
    W, H = 45 * S, 44 * S
    van = white_balance(ps.photo(VAN), (0.58, 0.72, 0.50, 0.58), 0.9)
    olds = ps.photo(OLDS)

    def P(*xy):
        return [round(v * S) for v in xy]

    def grain(box, colour, size, contrast=0.6):
        """A photo patch's light and shade, coloured."""
        g = np.array(crop(van, box, 0.0).convert("L").resize(size, Image.LANCZOS)).astype(np.float32)
        g = 1 + (g / max(1.0, g.mean()) - 1) * contrast
        return Image.fromarray((np.array(colour, np.float32)[None, None, :] * g[..., None]).clip(0, 255).astype(np.uint8))

    def part(box, size):
        return crop(olds, box, 0.0).resize(size, Image.LANCZOS)

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    def put(src, mask_fn, xy=(0, 0)):
        m = Image.new("L", src.size, 0)
        mask_fn(Filled(ImageDraw.Draw(m)))
        img.paste(src.convert("RGBA"), xy, m)

    cream, ivory, red = (236, 222, 184), (214, 196, 152), (176, 44, 44)
    panel = (0.22, 0.32, 0.30, 0.44)                                         # the Vito's plain side panel
    # tyres first, the body hides their tops
    tyre = part((0.22, 0.32, 0.74, 0.88), P(8, 9))
    tyre = ImageEnhance.Brightness(tyre).enhance(0.55)
    for x in (12, 36.5):
        put(tyre, lambda d: d.rounded_rectangle((0, 0, *P(7.5, 8.5)), radius=S), tuple(P(x, 35.5)))
    side_wheel = part((0.22, 0.32, 0.72, 0.88), P(9, 11))
    put(ImageEnhance.Brightness(side_wheel).enhance(0.6), lambda d: d.ellipse((0, 0, *P(8.5, 10))), tuple(P(0.8, 33.8)))
    # the left side, in shade, receding
    side = grain(panel, tuple(round(c * 0.64) for c in cream), (W, H))
    put(side, lambda d: d.polygon([tuple(P(1, 7)), tuple(P(2, 4.2)), tuple(P(4, 2.4)), tuple(P(7, 1.2)),
                                   tuple(P(11, 0.6)), tuple(P(11, 37.5)), tuple(P(1, 36.5))]))
    lower_side = grain(panel, tuple(round(c * 0.64) for c in ivory), (W, H))
    put(lower_side, lambda d: d.polygon([tuple(P(1, 21.5)), tuple(P(11, 21.2)), tuple(P(11, 37.5)), tuple(P(1, 36.5))]))
    put(grain(panel, tuple(round(c * 0.7) for c in red), (W, H)),
        lambda d: d.polygon([tuple(P(1, 18.6)), tuple(P(11, 18.2)), tuple(P(11, 21.2)), tuple(P(1, 21.5))]))
    glass = part((0.33, 0.69, 0.305, 0.395), (W, H))
    put(ImageEnhance.Brightness(glass).enhance(0.75),
        lambda d: d.polygon([tuple(P(2, 7.5)), tuple(P(4.5, 4.6)), tuple(P(10.2, 3.4)), tuple(P(10.2, 15.0)),
                             tuple(P(2, 15.6))]))
    # the back: rounded roof corners, cream over ivory, a red band
    put(grain(panel, cream, (W, H)), lambda d: d.rounded_rectangle((*P(10.5, 0.6), *P(45, 37.8)), radius=6 * S))
    put(grain(panel, cream, (W, H)), lambda d: d.rectangle((*P(10.5, 0.6), *P(17, 7))))   # it turns into the side here
    put(grain(panel, ivory, (W, H)), lambda d: d.rectangle((*P(10.5, 21.2), *P(45, 37.8))))
    put(grain(panel, red, (W, H)), lambda d: d.rectangle((*P(10.5, 18.2), *P(45, 21.2))))
    put(Image.new("RGB", (W, H), (120, 108, 84)), lambda d: d.rectangle((*P(10.5, 6), *P(11.2, 37.8))))   # the corner seam
    # the big rear window, in its rubber
    wx, wy, ww, wh = 16.5, 3.6, 26.0, 12.5
    put(Image.new("RGB", (W, H), (40, 36, 34)),
        lambda d: d.rounded_rectangle((*P(wx - 0.6, wy - 0.6), *P(wx + ww + 0.6, wy + wh + 0.6)), radius=round(2.6 * S)))
    put(part((0.33, 0.69, 0.305, 0.395), P(ww, wh)), lambda d: d.rounded_rectangle((0, 0, *P(ww, wh)), radius=2 * S),
        tuple(P(wx, wy)))
    # small round tail lamps, an amber indicator under each
    lamp = part((0.28, 0.37, 0.425, 0.51), P(5, 5))
    amber = ImageEnhance.Color(part((0.28, 0.37, 0.425, 0.51), P(3, 3))).enhance(0.4)
    amber = Image.blend(amber, Image.new("RGB", amber.size, (240, 168, 40)), 0.85)
    for cx in (15.5, 41.5):
        put(lamp, lambda d: d.ellipse((0, 0, *P(5, 5))), tuple(P(cx - 2.5, 23.2)))
        put(amber, lambda d: d.ellipse((0, 0, *P(3, 3))), tuple(P(cx - 1.5, 28.6)))
    # the chrome bumper, round the corner too
    bumper = part((0.25, 0.95, 0.635, 0.70), P(35, 2.6))
    put(bumper, lambda d: d.rounded_rectangle((0, 0, *P(35, 2.6)), radius=S), tuple(P(10.2, 33.4)))
    put(ImageEnhance.Brightness(part((0.25, 0.4, 0.635, 0.70), P(10, 2.2))).enhance(0.7),
        lambda d: d.polygon([(0, 0), tuple(P(10, 0)), tuple(P(10, 2.2)), tuple(P(0, 1.8))]), tuple(P(1, 33.2)))
    # round the back off: darker toward its corners and roof, like a curved panel
    arr = np.array(img).astype(np.float32)
    xs = np.linspace(0, 45, W)[None, :]
    ys = np.linspace(0, 44, H)[:, None]
    back = (xs >= 10.5)
    curve = 1 - 0.22 * np.clip(np.abs(xs - 28.5) / 17.5, 0, 1) ** 3 - 0.12 * np.clip((5 - ys) / 5, 0, 1)
    k = np.where(back, curve, 1.0)
    arr[..., :3] *= k[..., None]
    img = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    out = ps.digitize(img, (184, 180), (180, 176), colours=22, cell=2, anchor="bottom", contrast=1.08, colour=1.05)
    out = tight(out).resize((180, 176), Image.NEAREST)                    # exactly 45 x 44 lo units
    out.save(path("mikrins"))
    return out


def white_balance(rgba, box, level=0.97):
    """The van stands in shade and comes out blue: scale the channels so the paint
    in box (fractions of the picture) is the warm white of the game's plaster."""
    arr = np.array(rgba).astype(np.float32)
    h, w = arr.shape[:2]
    x0, x1, y0, y1 = box
    patch = arr[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    patch = patch[patch[..., 3] > 128][:, :3] if arr.shape[2] == 4 else patch.reshape(-1, 3)
    ref = np.median(patch, 0)
    arr[..., :3] *= (np.array(PLASTER, np.float32) * level) / np.maximum(ref, 1)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def recolour(rgba, paint, keep=(), body_box=None):
    """Paint a black car another colour: the dark, colourless bodywork takes the paint;
    chrome, lamps and the boxes in keep (fractions of the cut-out: glass, tyres) keep theirs.
    Inside body_box (the bodywork, no bumper) the sky's reflections are painted too."""
    arr = np.array(rgba).astype(np.float32)
    h, w = arr.shape[:2]
    rgb = arr[..., :3] / 255.0
    lum = rgb.mean(-1)
    sat = rgb.max(-1) - rgb.min(-1)
    body = np.clip((0.42 - lum) * 6, 0, 1) * np.clip((0.25 - sat) * 6, 0, 1)
    ys, xs = np.mgrid[0:h, 0:w]
    if body_box:
        x0, x1, y0, y1 = body_box
        inside = (xs > x0 * w) & (xs < x1 * w) & (ys > y0 * h) & (ys < y1 * h)
        sheen = np.clip((0.85 - lum) * 6, 0, 1) * np.clip((0.38 - sat) * 6, 0, 1)
        body = np.where(inside, np.maximum(body, sheen), body)
    for x0, x1, y0, y1 in keep:
        body[(xs > x0 * w) & (xs < x1 * w) & (ys > y0 * h) & (ys < y1 * h)] = 0
    # a black car's paint is all reflections: shade the new paint mostly by the broad
    # light and shade, keeping a little of the detail
    broad = np.array(Image.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))) / 255.0
    shade = np.clip(0.55 + (broad * 0.7 + lum * 0.3) * 2.0, 0, 1.25)[..., None]
    col = np.array(paint, np.float32)[None, None, :] / 255.0 * shade
    arr[..., :3] = (rgb * (1 - body[..., None]) + col * body[..., None]) * 255
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def coeffs(dst, src):
    """PIL perspective coefficients taking output points dst to photo points src."""
    a, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return np.linalg.solve(np.array(a, float), np.array(b, float)).tolist()


def squared(im, quad, size):
    """The four-cornered patch quad (fractions, clockwise from top left) warped flat to size."""
    W, H = im.size
    w, h = size
    src = [(x * W, y * H) for x, y in quad]
    return im.transform(size, Image.PERSPECTIVE, coeffs([(0, 0), (w, 0), (w, h), (0, h)], src), Image.BICUBIC)


def volga_rear():
    """The Volga is photographed from its rear left corner. Its tail (fins, lamps,
    boot and bumper) is one plane and is warped square; the rear window is warped
    from its near half and mirrored. The number plate is painted out, the tyres
    under the bumper painted in, and the outline is cut by hand."""
    im = ps.photo(SEDAN)
    low = squared(im, [(0.055, 0.345), (0.35, 0.345), (0.37, 0.665), (0.02, 0.605)], (400, 170))
    half = squared(im, [(0.287, 0.165), (0.378, 0.165), (0.378, 0.318), (0.283, 0.318)], (140, 80))
    low = low.filter(ImageFilter.MedianFilter(5))                           # calm the reflections a little
    glass = Image.new("RGB", (280, 80))
    glass.paste(half, (0, 0))
    glass.paste(half.transpose(Image.FLIP_LEFT_RIGHT), (140, 0))
    cab = Image.new("RGB", (280, 80), (20, 20, 24))                         # the roof, painted like the body
    pane = Image.new("L", (280, 80), 0)
    ImageDraw.Draw(pane).polygon([(44, 80), (88, 36), (116, 27), (164, 27), (192, 36), (236, 80)], fill=255)
    cab.paste(glass, (0, 0), pane)
    canvas = Image.new("RGB", (420, 290), (205, 205, 205))
    alpha = Image.new("L", canvas.size, 0)
    d, da = ImageDraw.Draw(canvas), ImageDraw.Draw(alpha)
    for x in (45, 315):                                                     # tyres
        d.rounded_rectangle((x, 220, x + 60, 282), radius=10, fill=(22, 20, 22))
        da.rounded_rectangle((x, 220, x + 60, 282), radius=10, fill=255)
    canvas.paste(low, (10, 82))
    canvas.paste(cab, (70, 14))
    canvas.paste(canvas.crop((96, 144, 158, 190)), (160, 144))             # the number plate, painted over
    tail = [(25, 46), (30, 40), (88, 36), (130, 14), (200, 8), (300, 8), (370, 16), (398, 28), (400, 170),
            (0, 170), (0, 138), (25, 132)]
    roof = [(0, 80), (25, 60), (75, 24), (112, 13), (168, 13), (205, 24), (255, 60), (280, 80)]
    da.polygon([(10 + x, 82 + y) for x, y in tail], fill=255)
    da.polygon([(70 + x, 14 + y) for x, y in roof], fill=255)
    canvas.putalpha(alpha)
    return tight(canvas)


def cars():
    rgba = volga_rear()
    for i, paint in enumerate(PAINTS):
        im = recolour(rgba, paint, [(0.36, 0.64, 0.04, 0.24), (0.0, 1.0, 0.87, 1.0), (0.03, 0.19, 0.30, 0.62), (0.83, 0.99, 0.28, 0.60)],
                     body_box=(0.0, 1.0, 0.0, 0.72))
        out = ps.digitize(im, (220, 160), (216, 156), colours=16, cell=2, anchor="bottom", contrast=1.1)
        tight(out).save(path(f"zigulis_{i}"))


def tram():
    rgba = cut(TRAMCAR, (0.21, 0.56, 0.36, 0.89))
    out = ps.digitize(rgba, (212, 240), (208, 236), colours=20, cell=2, anchor="bottom")
    tight(out).save(path("tramvajs"))


def pothole():
    """An oval of a real pothole, edges broken up by an ordered dither, squashed flat
    the way the street lies on the screen."""
    im = crop(ps.photo(POTHOLE), (0.38, 0.80, 0.50, 0.80), 0.0)
    w, h = 80, 22                                                       # 2 sprite pixels per digitized one
    im = ImageEnhance.Contrast(im.resize((w, h), Image.LANCZOS)).enhance(1.25)
    im = ImageEnhance.Brightness(im).enhance(0.7)
    im = Image.blend(im, Image.new("RGB", (w, h), DAUGAVA), 0.35)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xs - w / 2 + 0.5) / (w / 2), (ys - h / 2 + 0.5) / (h / 2))
    th = np.tile(ps.BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    alpha = (np.clip((1.0 - r) / 0.18, 0, 1) > th) * 255
    rgba = np.dstack([np.array(im), alpha.astype(np.uint8)])
    out = ps.reduce_colours(Image.fromarray(rgba), 12, dither=True)
    out = ps.outline(Image.fromarray(np.pad(np.array(out), ((1, 1), (1, 1), (0, 0)))), BALSAM)
    tight(out).resize((tight(out).width * 2, tight(out).height * 2), Image.NEAREST).save(path("bedre"))


def stop_sign():
    """The round plate only (the post stays drawn), at 2 pixels per lo unit."""
    im = crop(ps.photo(STOP), (0.515, 0.705, 0.11, 0.40), 0.0)
    w, h = 24, 24
    im = ImageEnhance.Brightness(im.resize((w, h), Image.LANCZOS)).enhance(2.3)
    im = ImageEnhance.Color(ImageEnhance.Contrast(im).enhance(1.3)).enhance(1.5)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    plate = np.hypot(xs - w / 2 + 0.5, ys - h / 2 + 0.5) <= w / 2
    rgba = np.dstack([np.array(im), np.where(plate, 255, 0).astype(np.uint8)])
    out = ps.reduce_colours(Image.fromarray(rgba), 8, dither=False)
    out = ps.outline(Image.fromarray(np.pad(np.array(out), ((1, 1), (1, 1), (0, 0)))), BALSAM)
    out.save(path("pietura"))


def facades():
    """House fronts, flat-on, at 2 pixels per lo unit: 300 wide and as tall as
    the photo is (the game sets the house's height and keeps the aspect)."""
    for i, (ref, box, tint, k) in enumerate(FACADES):
        im = crop(ps.photo(ref), box, 0.0)
        w = 300
        h = round(im.height * w / im.width)
        im = im.resize((w, h), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=50, threshold=2))
        layer = ps.backdrop(im, size=(w, h), colours=20, tint=tint, tint_amount=k, contrast=1.12, colour=1.05)
        # one digitized pixel per lo pixel at full size, so far houses do not shimmer
        small = layer.resize((w // 2, h // 2), Image.BOX).resize((w, h), Image.NEAREST)
        small = ps.reduce_colours(small.convert("RGBA"), 20, dither=False).convert("RGB")
        small.save(path(f"fasade_{i}"))
        print(f"fasade_{i}: {w}x{h}")


def sky_mask(im):
    """True where the photo shows sky: like the colour at the top and joined to it."""
    from scipy import ndimage
    arr = np.array(im).astype(np.float32)
    top = np.median(arr[:max(2, arr.shape[0] // 30)].reshape(-1, 3), 0)
    dist = np.abs(arr - top).sum(-1)
    near = dist < 70
    lab, n = ndimage.label(near)
    keep = set(np.unique(lab[0])) - {0}
    sky = np.isin(lab, list(keep))
    return ndimage.binary_opening(sky, iterations=1)


def skyline():
    """Spires of real old towns lined up along the horizon, a row of low roofs
    between them, all in the dusk blue of the far city so the street stands out."""
    W, H = 360, 46
    tones = [ps_mix(DAUGAVA, TRAM, 0.25), ps_mix(DAUGAVA, TRAM, 0.55), ps_mix(TRAM, CONCRETE, 0.4),
             ps_mix(TRAM, PLASTER, 0.4)]
    lum = np.zeros((H, W), np.float32)
    solid = np.zeros((H, W), bool)
    for ref, box, height, mid in TOWERS:
        im = crop(ps.photo(ref), box, 0.0)
        k = height * 2 / im.height                                    # build at 2x, shrink after
        im = im.resize((max(1, round(im.width * k)), height * 2), Image.LANCZOS)
        sky = sky_mask(im)
        a = Image.fromarray(np.where(sky, 0, 255).astype(np.uint8)).resize((im.width // 2, height), Image.BOX)
        g = im.convert("L").resize((im.width // 2, height), Image.BOX)
        a, g = np.array(a) > 127, np.array(g).astype(np.float32)
        if a.any():                                                   # its own light and shade, spread out
            lo_, hi_ = np.percentile(g[a], 5), np.percentile(g[a], 95)
            g = np.clip((g - lo_) / max(1.0, hi_ - lo_), 0, 1) * 0.8 + 0.2
        x0 = mid - a.shape[1] // 2
        for y in range(height):
            for x in range(a.shape[1]):
                X, Y = x0 + x, H - height + y
                if 0 <= X < W and a[y, x]:
                    solid[Y, X] = True
                    lum[Y, X] = g[y, x]
    # roofs between the towers: a gentle zigzag of gables, 6..12 px high, filled with
    # the towers' own texture brightness so the band reads as more of the same city
    rng = np.random.default_rng(7)
    x = 0
    while x < W:
        gw, gh = int(rng.integers(10, 22)), int(rng.integers(4, 10))
        for dx in range(gw):
            top = gh - abs(dx - gw / 2) * (0.9 if rng.random() < 0.5 else 0.5) if gw < 14 else gh
            for y in range(max(0, int(H - top)), H):
                if x + dx < W and not solid[y, x + dx]:
                    solid[y, x + dx] = True
                    lum[y, x + dx] = 0.3 + 0.35 * ((x + dx) % 5 == 0) * (y % 3 == 1)   # windows
        x += gw
    th = np.tile(ps.BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W]
    t = np.clip(lum, 0, 1) * (len(tones) - 1)
    idx = np.clip(np.floor(t * 0.85 + th), 0, len(tones) - 1).astype(np.int32)
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = np.array(tones, np.uint8)[idx]
    out[..., 3] = np.where(solid, 255, 0)
    Image.fromarray(out).save(path("silueta"))


def ps_mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def main():
    minibus()
    cars()
    tram()
    pothole()
    stop_sign()
    facades()
    skyline()
    print("photos:", " ".join(sorted(ps.used)))


if __name__ == "__main__":
    main()
