#!/usr/bin/env python3
"""Digitized photo pieces for the living backdrops (polish round 3).

  uv run --with pillow --with numpy --with scipy --with rembg --with onnxruntime \
      python tools/digitize_scenery.py

Writes a few extra assets next to the games' own sprites; nothing a game's
make_assets.py or tools/digitize_games.py writes is touched:

  baravika/meza_tals.png       far pine wall, an 8-bit lo layer (320 x 62)
  baravika/vavere.png          a red squirrel that crosses the far forest now and then
  kanala-piles/kaija.png       a gull standing on the far embankment wall
  kanala-piles/kaija_lido.png  a gull gliding over the canal

All photos are Open Images, CC BY 2.0, credited in CREDITS.md.
"""
import os

import numpy as np
from PIL import Image, ImageEnhance

import photosprite as ps
from digitize_games import crop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NIGHT = (24, 38, 60)
DAUGAVA = (36, 54, 79)


def out(game, name):
    return os.path.join(ROOT, "games", game, "assets", name + ".png")


def far_pines():
    """The far forest wall behind Baravika's drawn trunks: a real pine wood,
    shrunk to lo pixels, hazed toward the forest night colour so it sits far back."""
    im = ps.photo("test/2263d178d6c14c60")
    W, H = im.size
    im = im.crop((0, 0, W, int(H * 0.62)))                  # canopy and trunks, no floor
    im = im.resize((320, 62), Image.LANCZOS)
    arr = np.array(im).astype(np.float32)
    lum = arr.mean(-1, keepdims=True)
    # the pale sky between the crowns becomes the game's own dusk, darker at the top
    rows = np.linspace(0, 1, arr.shape[0])[:, None, None]
    dusk = np.array(NIGHT, np.float32) * (1 - rows) + np.array(DAUGAVA, np.float32) * rows
    sky = np.clip((lum - 150) / 40, 0, 1)
    arr = arr * (1 - sky) + dusk * sky
    im = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    layer = ps.backdrop(im, size=(320, 62), colours=8, tint=NIGHT, tint_amount=0.55, contrast=0.85, colour=1.3, dither=False)
    layer.save(out("baravika", "meza_tals"))


def red_squirrel(im):
    """Grade a grey squirrel's coat to the rust of a Latvian red squirrel; the pale belly stays."""
    arr = np.array(im.convert("RGBA")).astype(np.float32)
    lum = arr[..., :3].mean(-1, keepdims=True) / 255.0
    rust = np.concatenate([lum * 190 + 80, lum * 85 + 18, lum * 40 + 6], -1)
    k = np.clip((0.86 - lum) * 2.2, 0, 0.92)
    arr[..., :3] = arr[..., :3] * (1 - k) + rust * k
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def sprite(ref, box, canvas, fit, cell=2, **kw):
    cut = ps.largest_part(ps.cutout(crop(ps.photo(ref), box)))
    if kw.pop("rust", False):
        cut = red_squirrel(cut)
    lift = kw.pop("lift", 1.0)
    if lift != 1.0:
        a = cut.getchannel("A")
        cut = ImageEnhance.Brightness(cut.convert("RGB")).enhance(lift)
        cut.putalpha(a)
    return ps.digitize(cut, canvas, fit, cell=cell, **kw)


def main():
    far_pines()
    # drawn about 9 lo units high: 36 sprite pixels, two per digitized pixel
    sprite("test/2a28a6dbfeeed164", (0.15, 0.92, 0.08, 0.62), (60, 36), (58, 34),
           anchor="bottom", rust=True, colours=16, contrast=1.35).save(out("baravika", "vavere"))
    sprite("test/1f9e442ffc11ccde", (0.36, 0.63, 0.30, 0.83), (28, 40), (26, 38),
           anchor="bottom", colours=12).save(out("kanala-piles", "kaija"))
    sprite("test/cc2cd347c10183c5", (0.484, 0.760, 0.044, 0.19), (64, 24), (62, 22),
           colours=12, lift=1.7).save(out("kanala-piles", "kaija_lido"))
    for game, name in (("baravika", "meza_tals"), ("baravika", "vavere"),
                       ("kanala-piles", "kaija"), ("kanala-piles", "kaija_lido")):
        print(f"{game}/{name}: {os.path.getsize(out(game, name))} bytes")


if __name__ == "__main__":
    main()
