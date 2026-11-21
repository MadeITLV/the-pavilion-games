#!/usr/bin/env python3
"""Second pass over the sprites of five games (Tirgus cirtiens does the same
inside its own make_assets.py).

  python3 tools/digitize_games.py [game ...] [--drawn ROOT]
  python3 tools/digitize_games.py --scenery [game ...]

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
        ("pedejais-tramvajs", "alnis")}                                 # tools/digitize_tramvajs.py now

# game -> sprite -> photo and how it sits on the sprite's canvas.
#   fit: part of the canvas (w, h fractions) the subject is scaled into; anchor center/bottom
#   like: take what differs between drawn sprite `like[0]` and this one (a worm, a headband) and lay it on top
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
    "jumta-balodis": {},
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


def run(game, drawn_root):
    src = os.path.join(drawn_root, "games", game, "assets")
    dst = os.path.join(ROOT, "games", game, "assets")
    drawn = {f[:-4]: Image.open(os.path.join(src, f)).convert("RGBA")
             for f in sorted(os.listdir(src)) if f.endswith(".png")}
    for name, im in drawn.items():
        if name in SKIP or (game, name) in SKIP:
            continue
        cell = cell_for(im.height, HEIGHT[game].get(name))
        spec = PHOTOS[game].get(name)
        if spec is None:
            out = ps.pixelate(fitted(im, canvas_for(im.size, cell)), cell)
        else:
            spec = dict(spec)
            canvas = canvas_for(im.size, cell)
            src_im = ps.largest_part(ps.cutout(crop(ps.photo(spec["photo"]), spec["box"])))
            if spec.get("cap_red"):
                src_im = redden(src_im)
            if spec.get("gold"):
                src_im = gilded(src_im)
            out = ps.digitize(src_im, canvas, (canvas[0] * spec["fit"][0], canvas[1] * spec["fit"][1]), cell=cell,
                              anchor=spec.get("anchor", "center"), flip=spec.get("flip", False),
                              rotate=spec.get("rotate", 0), colour=spec.get("colour", 1.15))
            if spec.get("like"):
                extra = difference(fitted(drawn[spec["like"][0]], canvas), fitted(im, canvas), cell)
                out.alpha_composite(extra)
        fitted(out, im.size).save(os.path.join(dst, name + ".png"))
        print(f"{game}/{name}: {'photo' if spec else 'drawn'}, pixel {cell}")
    scenery(game)


def crop(im, box, pad=0.06):
    W, H = im.size
    x0, x1, y0, y1 = box
    px, py = (x1 - x0) * pad, (y1 - y0) * pad
    return im.crop((int(max(0, x0 - px) * W), int(max(0, y0 - py) * H),
                    int(min(1, x1 + px) * W), int(min(1, y1 + py) * H)))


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
    for game in args or list(PHOTOS):
        run(game, drawn_root)
