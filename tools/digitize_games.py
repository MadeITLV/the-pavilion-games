#!/usr/bin/env python3
"""Second pass over the sprites of five games (Tirgus cirtiens does the same
inside its own make_assets.py).

  python3 tools/digitize_games.py [game ...] [--drawn ROOT]
  python3 tools/digitize_games.py --scenery [game ...]
  python3 tools/digitize_games.py game --only sprite,sprite

Each game's make_assets.py draws its sprites. This pass then
  * replaces the objects and animals listed in PHOTOS with digitized photographs,
  * brings every other sprite onto the same chunky pixel grid and colour depth,
  * writes the photographed scenery layers in SCENERY (drifting clouds; --scenery
    makes only these, for all three games that have one, Tirgus cirtiens included),
so drawn people and photographed things sit together. Run a game's
make_assets.py first, then this. --drawn names a checkout whose games/*/assets
hold the freshly drawn sprites, if they are not the ones being overwritten.

A sprite keeps its file name and canvas size, so game code is untouched.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageEnhance

import photosprite as ps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Height in lo units each sprite is usually drawn at (None = its own height / 4).
# It sets the size of one digitized pixel: two screen pixels on a 1280x720 window.
HEIGHT = {
    "baravika": dict(alnis=92, baravika=52, tarpaina=52, musmire=52, seja=52, gailenes=36, grozs=46,
                     omite=84, omite_mirkst=84, omite_prieks=84, santims=30, kasete=30, zabaks=30),
    "kanala-piles": dict(vecmamina=30, plunks=40, grozs=44, roka=60, roka_tver=60, sods=30, tiesnesis=64,
                         tiesnesis_mirkst=64),
    "jumta-balodis": dict(gailis=20, vela0=18, vela1=18, vela2=18, vela3=18, knagis=4, kakis=15, kakis_kepa=15,
                          kakis_mirkt=15, slaukis_mirkt=22, slaukis_sveic=22, vecmamina_dusmas=28,
                          slaukis=22, vecmamina1=28, vecmamina2=28, putekli=30, seklina=7, kaija1=13, kaija2=13,
                          davana=5, zvaigzne=5, spalva=4, maize=4, laime=9, balodis_apdullis=24, balodis_augsa=24,
                          balodis_leja=24, balodis_plane=24, cepure=24, zigulis=18, zigulis_netirs=18),
    "pedejais-tramvajs": dict(),
    "uz-kortockam": dict(seed=5, cat=12, skapis=74, skates=7, babushka=62, babushka_mirkt=62, babushka_prieks=62,
                         babushka_dusmas=62, tiklins=24, paklajs=12),
}
SKIP = {"backdrop", "fons_majas", "fons_tali", "iela", "makoni",     # full-screen lo backdrops stay as drawn
        "kasete",                                                       # made by tools/digitize_forest.py now
        ("pedejais-tramvajs", "kaste"), ("pedejais-tramvajs", "apmale"),  # these three are made by
        ("pedejais-tramvajs", "alnis"),                                 # tools/digitize_tramvajs.py now
        # Jumta balodis' photo scenery layers (tools/digitize_rooftops.py): lo pixels already, never re-gridded
        "jumts", "skurstenis", "siena", "pagalms", "upe", "tals_agenskalns", "tals_vecriga",
        "makonis0", "makonis1", "makonis2"}

# game -> sprite -> photo and how it sits on the sprite's canvas.
#   fit: part of the canvas (w, h fractions) the subject is scaled into; anchor center/bottom
#   like: take what differs between drawn sprite `like[0]` and this one (a worm, a headband) and lay it on top
#   place: (x0, y0, x1, y1) sprite pixels: digitize into that part of the canvas only (fit is then of the part)
#   pin: (fx, fy, x, y, scale): the photo point (fx, fy), as fractions of the whole photo, lands on canvas pixel
#        (x, y), the photo shrunk by `scale` (sprite pixels per photo pixel). Frames of one animal share a scale
#        and a pin on the head, so the head stays put while the wings move and the hat sits on it in every frame
#   grey: take that much colour out of the photo; lift: brighten it
#   paint: [(x0, x1, y0, y1), ...] photo fractions painted over with the colour around them (stickers)
#   tint: (colour, amount) pull the cut-out toward a palette colour
#   drop_dark: cut away what is darker than this (0..255), keep the biggest piece, close its holes in a fur shade
#   eyes: "open" or "shut": a black cat's yellow eyes made big enough to stay, or painted shut
#   paw: (photo, box, place, rotate): a second cut-out (a raised paw) laid over the first, into `place`
#   keep_below: keep the drawn sprite from this row down (the rooster's rod and ball)
#   pale_from: lay on the pale pixels this drawn sprite has and drawn sprite `pale_from` has not
#        (the wash sparkles on the clean car, the splat on the dirty one)
FLOCK = "test/b63a5763d1a2b6c3"      # pigeons in flight against a blue sky
CAT = "test/048c5a3cccc35143"        # a black cat sitting, yellow eyes
CAR = "test/1cdb03c91439e267"        # a Polski Fiat 125p, the Zhiguli's cousin, side on
CAR_STICKERS = [(0.443, 0.531, 0.476, 0.622),   # its rally number plate on the door, painted off
                (0.530, 0.565, 0.510, 0.569), (0.571, 0.609, 0.519, 0.564)]
SEED = (0.165, 0.27, 0.285, 0.62)    # one striped sunflower seed out of a heap

PHOTOS = {
    "baravika": {
        "baravika": dict(photo="test/910757a9e87e9bc9", box=(0.253, 0.853, 0.129, 0.817), fit=(0.9, 0.95), anchor="bottom"),
        "tarpaina": dict(photo="test/910757a9e87e9bc9", box=(0.253, 0.853, 0.129, 0.817), fit=(0.9, 0.95), anchor="bottom",
                         like=("baravika",), colour=0.7),
        "musmire": dict(photo="test/acbef071c62c9698", box=(0.098, 0.852, 0.05, 0.84), fit=(0.9, 0.95), anchor="bottom",
                        cap_red=True),
        "gailenes": dict(photo="test/68e5366037a672d9", box=(0.183, 0.802, 0.117, 0.825), fit=(0.9, 0.95), anchor="bottom"),
        "grozs": dict(photo="test/cf7514ac8da0b6fd", box=(0.095, 0.972, 0.171, 0.872), fit=(0.98, 0.98), anchor="bottom"),
        "santims": dict(photo="test/a79445d4edb4125d", box=(0.059, 0.919, 0.055, 0.948), fit=(0.95, 0.95)),
        "zabaks": dict(photo="test/251f404fa9b400f7", box=(0.05, 0.969, 0.111, 0.941), fit=(0.95, 0.95), anchor="bottom", flip=True),
        "alnis": dict(photo="test/f2fb8071451b6e2d", box=(0.095, 0.866, 0.171, 0.94), fit=(0.98, 0.98), anchor="bottom", flip=True),
    },
    "kanala-piles": {
        "pile": dict(photo="validation/dc70d4ba179015ea", box=(0.097, 0.95, 0.206, 0.719), fit=(0.92, 0.8), anchor="bottom", flip=True),
        "pile_atra": dict(photo="test/d5e88c84f58b9a82", box=(0.203, 0.892, 0.081, 0.787), fit=(0.92, 0.9), anchor="bottom", flip=True),
        "pile_zelta": dict(photo="validation/dc70d4ba179015ea", box=(0.097, 0.95, 0.206, 0.719), fit=(0.92, 0.8), anchor="bottom",
                           flip=True, gold=True),
        "grozs": dict(photo="test/cf7514ac8da0b6fd", box=(0.095, 0.972, 0.171, 0.872), fit=(0.98, 0.98), anchor="bottom"),
    },
    "pedejais-tramvajs": {
        "burkans": dict(photo="validation/e0c0a275bf9cdbff", box=(0.395, 0.643, 0.442, 0.772), fit=(0.95, 0.95), rotate=-60),
    },
    "uz-kortockam": {
        "karpa": dict(photo="test/ed38826632f2ef38", box=(0.1, 0.954, 0.074, 0.878), fit=(0.98, 0.95)),
        "skapis": dict(photo="validation/9afab31afacbba12", box=(0.204, 0.896, 0.091, 0.936), fit=(0.98, 0.99), anchor="bottom"),
        "coin": dict(photo="validation/e762e179faed5749", box=(0.038, 0.939, 0.038, 0.948), fit=(0.92, 0.92)),
    },
    "jumta-balodis": {
        # one photo of a flock in flight: four birds, four wing beats, all pinned by the beak
        "balodis_augsa": dict(photo=FLOCK, box=(0.475, 0.665, 0.175, 0.385), pin=(0.657, 0.276, 121, 48, 0.52),
                              grey=0.35, colours=20),
        "balodis_leja": dict(photo=FLOCK, box=(0.425, 0.615, 0.505, 0.665), pin=(0.612, 0.522, 121, 48, 0.52),
                             grey=0.35, colours=20),
        "balodis_plane": dict(photo=FLOCK, box=(0.285, 0.525, 0.815, 0.965), pin=(0.516, 0.860, 121, 48, 0.52),
                              grey=0.35, colours=20),
        "balodis_apdullis": dict(photo=FLOCK, box=(0.115, 0.445, 0.005, 0.245), fit=(0.98, 0.95), grey=0.35,
                                 colours=20, rotate=25),
        # a 1950s children's flap hat (Finnish museum photo), ear flaps hanging down beside the head
        "cepure": dict(photo="validation/cc2fc2f77ec703e5", box=(0.12, 0.84, 0.04, 0.80), place=(95, 14, 123, 50),
                       fit=(1, 1), anchor="bottom", colours=12, lift=1.4, grey=0.8, tint=((122, 62, 40), 0.45), contrast=1.4),
        "kaija1": dict(photo="test/aa085b73c1df05f1", box=(0.0, 0.76, 0.1, 0.82), flip=True, place=(0, 0, 104, 58),
                       fit=(0.98, 0.98), colours=14, lift=1.35, grey=0.3),
        "kaija2": dict(photo="test/4cf969b653a23e31", box=(0.22, 0.86, 0.1, 0.95), place=(0, 6, 104, 64),
                       fit=(0.98, 0.98), colours=14),
        "kakis": dict(photo=CAT, box=(0.0, 0.93, 0.07, 0.97), fit=(0.86, 0.9), anchor="bottom", lift=1.25, colour=1.0, colours=24,
                      eyes="open"),
        "kakis_mirkt": dict(photo=CAT, box=(0.0, 0.93, 0.07, 0.97), fit=(0.86, 0.9), anchor="bottom", lift=1.25, colour=1.0,
                            colours=24, eyes="shut"),
        "kakis_kepa": dict(photo=CAT, box=(0.0, 0.93, 0.07, 0.97), fit=(0.86, 0.9), anchor="bottom", lift=1.25, colour=1.0,
                           colours=24, eyes="open", paw=("test/017c776a67956dd9", (0.40, 0.64, 0.2, 0.62), (54, 12, 78, 48), -20),
                           paw_lift=0.5),
        "gailis": dict(photo="test/2530c0af68019228", box=(0.13, 1.0, 0.0, 1.0), place=(0, 0, 88, 60), fit=(1, 1),
                       anchor="bottom", keep_below=60, colours=16, contrast=1.3, colour=1.3),
        "zigulis": dict(photo=CAR, box=(0.085, 0.925, 0.36, 0.69), fit=(0.98, 0.94), anchor="bottom",
                        paint=CAR_STICKERS, pale_from="zigulis_netirs"),
        "zigulis_netirs": dict(photo=CAR, box=(0.085, 0.925, 0.36, 0.69), fit=(0.98, 0.94), anchor="bottom",
                               paint=CAR_STICKERS, pale_from="zigulis"),
        "seklina": dict(photo="test/49fc6bf532ed8086", box=SEED, fit=(0.8, 0.92), colours=10, lift=0.7, contrast=1.5),
        "davana": dict(photo="test/c30b97e7f2118e42", box=(0.6, 0.84, 0.18, 0.42), fit=(0.9, 0.9), colours=10, lift=1.25, grey=0.6),
        "spalva": dict(photo="test/5b327d5afeb001c3", box=(0.05, 0.8, 0.05, 0.9), fit=(0.98, 0.9), rotate=-52,
                       lift=4.0, grey=1.0, colours=8),
    },
}


# Lo-resolution scenery layers made from photographed sky: clouds only, in a few
# palette tones, tiling sideways so the game can drift them (ps.sky_layer).
# game -> (file under the game's assets, photo, size in lo pixels, tones, extra options)
_P = dict(daugava=(36, 54, 79), tram=(63, 111, 168), concrete=(142, 140, 132), plaster=(239, 230, 207))


def _mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


CLOUDS = "validation/787157682055e26b"
SCENERY = {
    "tirgus-cirtiens": ("lo/makoni.png", CLOUDS, (400, 60),
                        [_mix(_P["concrete"], (255, 250, 235), 0.35), _mix(_P["concrete"], (255, 250, 235), 0.65),
                         _P["plaster"], (255, 255, 255)], dict(box=(0, 1, 0, 0.6), cut=(0.45, 0.85))),
    "jumta-balodis": ("makoni.png", CLOUDS, (480, 80),
                      [_mix(_P["tram"], _P["plaster"], 0.45), _mix(_P["tram"], _P["plaster"], 0.7), _P["plaster"],
                       _mix(_P["plaster"], (255, 250, 235), 0.5)], dict(cut=(0.45, 0.85))),
    "uz-kortockam": ("makoni.png", CLOUDS, (480, 60),
                     [_mix(_P["daugava"], _P["concrete"], 0.18), _mix(_P["daugava"], _P["concrete"], 0.36),
                      _mix(_P["daugava"], _P["plaster"], 0.45)], dict(box=(0, 1, 0.3, 1), cut=(0.45, 0.9))),
}


def scenery(game):
    if game not in SCENERY:
        return
    name, ref, size, tones, opts = SCENERY[game]
    ps.sky_layer(ps.photo(ref), size, tones, **opts).save(os.path.join(ROOT, "games", game, "assets", name), optimize=True)
    print(f"{game}/{name}: photo scenery")


def cell_for(img_h, h):
    if h is None:
        return ps.CELL
    return max(1, round(img_h / (2 * h)))


def canvas_for(size, cell):
    return (-(-size[0] // cell) * cell, -(-size[1] // cell) * cell)


def fitted(im, size):
    """Crop or pad (top-left kept) back to the exact canvas the game expects."""
    if im.size == size:
        return im
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(im, (0, 0))
    return out


def redden(im):
    """Grade a pale spotted cap to fly-agaric red; warts and stem keep their colour."""
    arr = np.array(im.convert("RGBA")).astype(np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    sat = (arr[..., :3].max(-1) - arr[..., :3].min(-1)) / 255.0
    lum = arr[..., :3].mean(-1) / 255.0
    k = np.clip((0.9 - lum) * 5, 0, 1) * (arr[..., 3] > 0)        # everything but the white warts...
    rows = np.linspace(0, 1, arr.shape[0])[:, None]
    k = k * np.clip((0.72 - rows) * 8, 0, 1)                        # ...and the stem below the cap
    arr[..., 0] = r + (np.clip(lum * 330 + 40, 0, 235) - r) * k
    arr[..., 1] = g + (lum * 60 - g) * k
    arr[..., 2] = b + (lum * 55 - b) * k
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def gilded(im):
    arr = np.array(im.convert("RGBA")).astype(np.float32)
    lum = arr[..., :3].mean(-1, keepdims=True) / 255.0
    gold = np.concatenate([lum * 300 + 30, lum * 215 + 10, lum * 60], -1)
    arr[..., :3] = arr[..., :3] * 0.25 + gold * 0.75
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def difference(base, variant, cell):
    """The pixels a drawn variant adds to its drawn base, on the digitized grid."""
    a = np.array(ps.pixelate(base, cell)).astype(np.int32)
    b = np.array(ps.pixelate(variant, cell))
    changed = (np.abs(a - b.astype(np.int32)).sum(-1) > 90) & (b[..., 3] > 0)
    b[~changed] = 0
    return Image.fromarray(b)


def graded(im, grey=0.0, lift=1.0):
    """Take colour out of / brighten an RGBA cut-out, alpha kept."""
    a = im.getchannel("A")
    rgb = im.convert("RGB")
    if grey:
        rgb = ImageEnhance.Color(rgb).enhance(1 - grey)
    if lift != 1.0:
        rgb = ImageEnhance.Brightness(rgb).enhance(lift)
    rgb.putalpha(a)
    return rgb


def cat_eyes(im, how):
    """A black cat's eyes (what is yellow in the top part of the cut-out) as round discs big enough to
    survive the shrink: "open" bright yellow, "shut" fur with a pale lid line across."""
    from scipy import ndimage
    arr = np.array(im.convert("RGBA")).astype(np.float32)
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    rows = np.arange(arr.shape[0])[:, None] / arr.shape[0]
    sat = arr[..., :3].max(-1) - arr[..., :3].min(-1)
    eye = (r > 150) & (g > 120) & (b < 110) & (np.abs(r - g) < 70) & (sat > 60) & (a > 0) & (rows < 0.4) & (rows > 0.1)
    eye = ndimage.binary_opening(eye, iterations=1)
    lab, n = ndimage.label(eye)
    if not n:
        return im
    sizes = ndimage.sum(eye, lab, range(1, n + 1))
    keep = 1 + np.argsort(sizes)[::-1][:2]
    yy, xx = np.mgrid[:arr.shape[0], :arr.shape[1]]
    rad = arr.shape[0] / 30
    fur = np.median(arr[(a > 0) & (rows < 0.4)][:, :3], axis=0)
    for cy, cx in ndimage.center_of_mass(eye, lab, keep):
        disc = (yy - cy) ** 2 + (xx - cx) ** 2 <= (rad * 1.3) ** 2
        if how == "open":
            arr[(yy - cy) ** 2 + (xx - cx) ** 2 <= rad * rad, :3] = (255, 232, 20)
        else:
            arr[disc, :3] = fur
            arr[(np.abs(yy - cy) <= rad / 3) & (np.abs(xx - cx) <= rad * 1.2), :3] = (150, 140, 120)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def painted(im, boxes):
    """Paint boxes (x0, x1, y0, y1 as fractions of the photo) over with the colour around them: the
    median of a thin ring just outside each box, so a sticker on a car door becomes plain door."""
    arr = np.array(im).astype(np.float32)
    W, H = im.size
    for x0, x1, y0, y1 in boxes:
        a, b, c, d = int(x0 * W), int(x1 * W), int(y0 * H), int(y1 * H)
        m = max(3, (b - a) // 12)
        ring = np.concatenate([arr[c - m:c, a:b].reshape(-1, 3), arr[d:d + m, a:b].reshape(-1, 3),
                               arr[c:d, a - m:a].reshape(-1, 3), arr[c:d, b:b + m].reshape(-1, 3)])
        arr[c:d, a:b] = np.median(ring, axis=0)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def cut_from(spec):
    """The photo's subject cut out, and the crop's top-left corner in photo pixels."""
    im = ps.photo(spec["photo"])
    if spec.get("paint"):
        im = painted(im, spec["paint"])
    x0, y0, _, _ = crop_rect(im, spec["box"])
    return ps.largest_part(ps.cutout(crop(im, spec["box"]))), (x0, y0), im.size


def pinned(cut, canvas, cell, point, at, scale, colours=24, flip=False, contrast=1.18, colour=1.15):
    """Digitize `cut` at a fixed scale so that its pixel `point` lands on canvas pixel `at`."""
    if flip:
        cut = cut.transpose(Image.FLIP_LEFT_RIGHT)
        point = (cut.width - 1 - point[0], point[1])
    cut = ps.grade(cut, contrast, colour)
    k = scale / cell
    w, h = max(1, round(cut.width * k)), max(1, round(cut.height * k))
    arr = np.array(cut).astype(np.float32)
    arr[..., :3] *= arr[..., 3:4] / 255.0
    small = np.array(Image.fromarray(arr.clip(0, 255).astype(np.uint8)).resize((w, h), Image.BOX)).astype(np.float32)
    al = small[..., 3:4].clip(1, 255)
    small[..., :3] = (small[..., :3] * 255.0 / al).clip(0, 255)
    small = ps.reduce_colours(Image.fromarray(small.astype(np.uint8)), colours)
    cw, ch = canvas[0] // cell, canvas[1] // cell
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    out.paste(small, (round(at[0] / cell - point[0] * k), round(at[1] / cell - point[1] * k)), small)
    out = ps.outline(out)
    return out.resize((cw * cell, ch * cell), Image.NEAREST)


def pale_extra(im, other, canvas, cell):
    """The pale pixels (sparkles, a splat) drawn sprite `im` has where drawn sprite `other` has none,
    found at full size and thickened a pixel so thin sparkle lines survive the move onto the grid."""
    from PIL import ImageFilter
    a = np.array(fitted(im, canvas)).astype(np.int32)
    b = np.array(fitted(other, canvas)).astype(np.int32)
    lum = a[..., :3].mean(-1)
    pale = (lum > 175) & (a[..., :3].max(-1) - a[..., :3].min(-1) < 70) & (a[..., 3] > 100)
    changed = np.abs(a - b).sum(-1) > 90
    keep = pale & changed
    col = np.median(a[keep][:, :3], axis=0) if keep.any() else np.array([240, 235, 220])
    out = np.zeros(a.shape, np.uint8)
    out[keep] = a[keep]
    mask = Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    grow = (np.array(mask) > 0) & ~keep
    out[grow, :3] = col
    out[grow, 3] = 255
    return ps.pixelate(Image.fromarray(out), cell)


def photo_sprite(spec, canvas, cell, drawn, im):
    cut, (ox, oy), (W, H) = cut_from(spec)
    if spec.get("cap_red"):
        cut = redden(cut)
    if spec.get("gold"):
        cut = gilded(cut)
    if spec.get("eyes"):
        cut = cat_eyes(cut, spec["eyes"])
    if spec.get("drop_dark"):                  # the dark inside of a hat seen from below
        from scipy import ndimage
        arr = np.array(cut)
        arr[arr[..., :3].mean(-1) < spec["drop_dark"]] = 0
        arr = np.array(ps.largest_part(Image.fromarray(arr)))
        solid = arr[..., 3] > 110
        shut = ndimage.binary_closing(solid, iterations=max(4, solid.shape[0] // 10))
        hole = ndimage.binary_fill_holes(shut) & ~solid       # the opening: closed with the fur's own shade
        arr[hole, :3] = (np.median(arr[solid][:, :3], axis=0) * 0.55).astype(np.uint8)
        arr[hole, 3] = 255
        cut = Image.fromarray(arr)
    cut = graded(cut, spec.get("grey", 0.0), spec.get("lift", 1.0))
    if spec.get("tint"):                       # (colour, amount): pull toward a palette colour
        c, f = spec["tint"]
        a = cut.getchannel("A")
        cut = Image.blend(cut.convert("RGB"), Image.new("RGB", cut.size, c), f)
        cut.putalpha(a)
    colours = spec.get("colours", 24)
    if spec.get("pin"):
        fx, fy, x, y, scale = spec["pin"]
        return pinned(cut, canvas, cell, (fx * W - ox, fy * H - oy), (x, y), scale, colours,
                      flip=spec.get("flip", False), colour=spec.get("colour", 1.15))
    x0, y0, x1, y1 = spec.get("place", (0, 0) + tuple(canvas))
    part = (x1 - x0, y1 - y0)
    fit = spec.get("fit", (0.95, 0.95))
    out = Image.new("RGBA", canvas, (0, 0, 0, 0))
    out.paste(ps.digitize(cut, part, (part[0] * fit[0], part[1] * fit[1]), colours, cell=cell,
                          anchor=spec.get("anchor", "center"), flip=spec.get("flip", False),
                          rotate=spec.get("rotate", 0), colour=spec.get("colour", 1.15),
                          contrast=spec.get("contrast", 1.18)), (x0, y0))
    if spec.get("paw"):
        ref, box, (px0, py0, px1, py1), rot = spec["paw"]
        paw, _, _ = cut_from(dict(photo=ref, box=box))
        paw = graded(paw, 1.0, spec.get("paw_lift", 0.8))
        pp = (px1 - px0, py1 - py0)
        out.alpha_composite(ps.digitize(paw, pp, pp, 10, cell=cell, rotate=rot), (px0, py0))
    if spec.get("keep_below") is not None:
        y = spec["keep_below"]
        rod = np.array(ps.pixelate(fitted(im, canvas), cell))
        arr = np.array(out)
        arr[y:] = rod[y:]
        out = Image.fromarray(arr)
    if spec.get("like"):
        out.alpha_composite(difference(fitted(drawn[spec["like"][0]], canvas), fitted(im, canvas), cell))
    if spec.get("pale_from"):
        out.alpha_composite(pale_extra(im, drawn[spec["pale_from"]], canvas, cell))
    return out


def run(game, drawn_root, only=None):
    src = os.path.join(drawn_root, "games", game, "assets")
    dst = os.path.join(ROOT, "games", game, "assets")
    drawn = {f[:-4]: Image.open(os.path.join(src, f)).convert("RGBA")
             for f in sorted(os.listdir(src)) if f.endswith(".png")}
    for name, im in drawn.items():
        if name in SKIP or (game, name) in SKIP or (only and name not in only):
            continue
        cell = cell_for(im.height, HEIGHT[game].get(name))
        spec = PHOTOS[game].get(name)
        if spec is None:
            out = ps.pixelate(fitted(im, canvas_for(im.size, cell)), cell)
        else:
            out = photo_sprite(dict(spec), canvas_for(im.size, cell), cell, drawn, im)
        fitted(out, im.size).save(os.path.join(dst, name + ".png"))
        print(f"{game}/{name}: {'photo' if spec else 'drawn'}, pixel {cell}")
    if not only:
        scenery(game)


def crop_rect(im, box, pad=0.06):
    W, H = im.size
    x0, x1, y0, y1 = box
    px, py = (x1 - x0) * pad, (y1 - y0) * pad
    return (int(max(0, x0 - px) * W), int(max(0, y0 - py) * H),
            int(min(1, x1 + px) * W), int(min(1, y1 + py) * H))


def crop(im, box, pad=0.06):
    return im.crop(crop_rect(im, box, pad))


if __name__ == "__main__":
    args = sys.argv[1:]
    drawn_root = ROOT
    if "--drawn" in args:
        i = args.index("--drawn")
        drawn_root = args[i + 1]
        del args[i:i + 2]
    if "--scenery" in args:          # only the photographed scenery layers (no cut-outs, no rembg)
        args.remove("--scenery")
        for game in args or list(SCENERY):
            scenery(game)
        sys.exit()
    only = None
    if "--only" in args:             # just these sprites, e.g. --only kakis,kakis_mirkt
        i = args.index("--only")
        only = set(args[i + 1].split(","))
        del args[i:i + 2]
    for game in args or list(PHOTOS):
        run(game, drawn_root, only)
