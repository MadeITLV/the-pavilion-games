"""Turn photographs into digitized sprites: the subject is cut out of a real
photo, shrunk to a low resolution and reduced to a small palette, the way early
1990s arcade games made sprites from filmed actors and props.

Used by each game's make_assets.py. Needs pillow, numpy and, for cutting the
subject out of its background, rembg (pip install pillow numpy rembg onnxruntime).

Photos are named by their Open Images id (all CC BY 2.0, credited in
CREDITS.md) or by a path to a local file. Downloads are kept in tools/.cache.
"""
import csv
import io
import os
import urllib.request

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("PHOTO_CACHE", os.path.join(HERE, ".cache"))
BUCKET = "https://open-images-dataset.s3.amazonaws.com/{subset}/{id}.jpg"
CELL = 2            # screen-sprite pixels per digitized pixel (sprites are authored 4 per lo unit)
INK = (24, 18, 24)

_session = None
used = {}           # photo id -> subset, for the credits


def photo(ref):
    """Open a photo by 'subset/id' (Open Images) or by file path."""
    if os.path.exists(ref):
        return Image.open(ref).convert("RGB")
    subset, pid = ref.split("/")
    used[pid] = subset
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, pid + ".jpg")
    if not os.path.exists(path):
        with urllib.request.urlopen(BUCKET.format(subset=subset, id=pid), timeout=60) as r:
            data = r.read()
        with open(path, "wb") as f:
            f.write(data)
    return Image.open(path).convert("RGB")


def cutout(im, model="isnet-general-use"):
    """RGBA copy of im with the background removed."""
    global _session
    from rembg import new_session, remove
    if _session is None or _session[0] != model:
        _session = (model, new_session(model))
    return remove(im, session=_session[1], post_process_mask=True)


def largest_part(rgba):
    """Drop everything but the biggest connected piece of the cut-out."""
    from scipy import ndimage
    arr = np.array(rgba)
    lab, n = ndimage.label(arr[..., 3] > 110)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        arr[lab != 1 + int(np.argmax(sizes))] = 0
    return Image.fromarray(arr)


def _hard_alpha(a, cut=110):
    return np.where(a >= cut, 255, 0).astype(np.uint8)


def reduce_colours(rgba, colours=24, dither=True, bits=5):
    """Small adaptive palette on a 15-bit colour grid, hard-edged alpha."""
    arr = np.array(rgba.convert("RGBA"))
    alpha = _hard_alpha(arr[..., 3])
    rgb = Image.fromarray(arr[..., :3])
    # build the palette from the opaque pixels only, so the background takes no slots
    opaque = arr[..., :3][alpha > 0]
    if len(opaque) == 0:
        return Image.fromarray(np.dstack([arr[..., :3], alpha]))
    strip = Image.fromarray(opaque.reshape(1, -1, 3))
    palim = strip.quantize(colours, method=Image.MEDIANCUT, dither=Image.NONE)
    pal = np.array(palim.getpalette()[:colours * 3], dtype=np.int32).reshape(-1, 3)
    step = 256 >> bits
    pal = np.clip((pal // step) * step + step // 2, 0, 255)
    holder = Image.new("P", (1, 1))
    flat = [int(v) for v in pal.flatten()]
    holder.putpalette(flat + flat[:3] * (256 - len(pal)))
    q = rgb.quantize(palette=holder, dither=Image.FLOYDSTEINBERG if dither else Image.NONE).convert("RGB")
    return Image.fromarray(np.dstack([np.array(q), alpha]))


def outline(rgba, colour=INK):
    """One-pixel dark rim around the opaque shape (grows the image by nothing: keep a margin)."""
    arr = np.array(rgba)
    a = arr[..., 3] > 0
    grow = a.copy()
    grow[1:, :] |= a[:-1, :]; grow[:-1, :] |= a[1:, :]
    grow[:, 1:] |= a[:, :-1]; grow[:, :-1] |= a[:, 1:]
    rim = grow & ~a
    arr[rim] = (*colour, 255)
    return Image.fromarray(arr)


def grade(im, contrast=1.18, colour=1.15, sharpen=True):
    """A little punch before shrinking, so the small sprite does not go muddy."""
    a = im.getchannel("A") if im.mode == "RGBA" else None
    rgb = im.convert("RGB")
    if sharpen:
        rgb = rgb.filter(ImageFilter.UnsharpMask(radius=3, percent=60, threshold=2))
    rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    rgb = ImageEnhance.Color(rgb).enhance(colour)
    if a is not None:
        rgb.putalpha(a)
    return rgb


def digitize(im, canvas, fit, colours=24, cell=CELL, rim=True, dither=True, rotate=0, flip=False,
             anchor="center", contrast=1.18, colour=1.15):
    """RGBA cut-out -> finished sprite.

    canvas  (w, h) of the saved sprite in sprite pixels (4 per lo unit)
    fit     (w, h) box, same units, that the subject is scaled to fit inside
    cell    size of one digitized pixel in sprite pixels
    anchor  "center" or "bottom": where the subject sits on the canvas
    """
    if rotate:
        im = im.rotate(rotate, expand=True, resample=Image.BICUBIC)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    box = Image.fromarray(_hard_alpha(np.array(im.getchannel("A")), 40)).getbbox()
    im = grade(im.crop(box), contrast, colour)
    cw, ch = canvas[0] // cell, canvas[1] // cell
    k = min(fit[0] / cell / im.width, fit[1] / cell / im.height)
    w, h = max(1, round(im.width * k)), max(1, round(im.height * k))
    # premultiplied shrink, so background colour never bleeds into the edge
    arr = np.array(im).astype(np.float32)
    arr[..., :3] *= arr[..., 3:4] / 255.0
    small = np.array(Image.fromarray(arr.clip(0, 255).astype(np.uint8)).resize((w, h), Image.BOX)).astype(np.float32)
    al = small[..., 3:4].clip(1, 255)
    small[..., :3] = (small[..., :3] * 255.0 / al).clip(0, 255)
    small = Image.fromarray(small.astype(np.uint8))
    small = reduce_colours(small, colours, dither)
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    x = (cw - w) // 2
    y = (ch - h) // 2 if anchor == "center" else ch - h - 1
    out.paste(small, (x, y))
    if rim:
        out = outline(out)
    return out.resize((cw * cell, ch * cell), Image.NEAREST)


def from_photo(ref, box=None, pad=0.06, **kw):
    """Photo reference -> digitized sprite. box is (xmin, xmax, ymin, ymax) as fractions."""
    im = photo(ref)
    if box:
        W, H = im.size
        x0, x1, y0, y1 = box
        px, py = (x1 - x0) * pad, (y1 - y0) * pad
        im = im.crop((int(max(0, x0 - px) * W), int(max(0, y0 - py) * H),
                      int(min(1, x1 + px) * W), int(min(1, y1 + py) * H)))
    model = kw.pop("model", "isnet-general-use")
    cut = cutout(im, model)
    if kw.pop("largest", True):
        cut = largest_part(cut)
    return digitize(cut, **kw)


def pixelate(im, cell=CELL, colours=24, rim=False, dither=False):
    """Bring a drawn sprite onto the same pixel grid and colour depth as the photo sprites."""
    w, h = im.size[0] // cell, im.size[1] // cell
    arr = np.array(im.convert("RGBA")).astype(np.float32)
    arr[..., :3] *= arr[..., 3:4] / 255.0
    small = np.array(Image.fromarray(arr.clip(0, 255).astype(np.uint8)).resize((w, h), Image.BOX)).astype(np.float32)
    al = small[..., 3:4].clip(1, 255)
    small[..., :3] = (small[..., :3] * 255.0 / al).clip(0, 255)
    out = reduce_colours(Image.fromarray(small.astype(np.uint8)), colours, dither)
    if rim:
        out = outline(out)
    return out.resize((w * cell, h * cell), Image.NEAREST)


def backdrop(im, size=(320, 180), colours=32, tint=None, tint_amount=0.0, dither=True, contrast=1.1, colour=1.0):
    """A photo as a full-screen 8-bit backdrop: cropped to fill, shrunk, graded, palette-reduced."""
    im = im.convert("RGB")
    k = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((round(im.width * k) + 1, round(im.height * k) + 1), Image.LANCZOS)
    x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    im = im.crop((x, y, x + size[0], y + size[1]))
    im = ImageEnhance.Color(ImageEnhance.Contrast(im).enhance(contrast)).enhance(colour)
    if tint and tint_amount:
        im = Image.blend(im, Image.new("RGB", size, tint), tint_amount)
    im.putalpha(255)
    return reduce_colours(im, colours, dither).convert("RGB")


BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16 + 1 / 32


def sky_layer(im, size, tones, box=None, key="white", cut=(0.25, 0.85), light=(0.1, 0.95), overlap=40):
    """Clouds cut out of a photographed sky as a lo-resolution layer that tiles sideways.

    Only the clouds are kept (the sky between them is transparent), each lo pixel
    one of a few palette tones picked by its brightness, with an ordered dither, so
    one picture drifts over any sky colour a game paints underneath.

    tones    palette colours from shade to highlight
    key      "white": cloud is what is pale against blue sky; "warm": what is lit
             warmer than a dusk sky
    cut      cloudiness that maps to fully transparent .. fully solid (dithered between)
    light    brightness range spread over the tones
    overlap  columns cross-faded so the right edge runs on into the left
    """
    im = im.convert("RGB")
    if box:
        W, H = im.size
        x0, x1, y0, y1 = box
        im = im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))
    w, h = size
    k = max((w + overlap) / im.width, h / im.height)
    im = im.resize((round(im.width * k) + 1, round(im.height * k) + 1), Image.LANCZOS)
    y = (im.height - h) // 2
    arr = np.array(im.crop((0, y, w + overlap, y + h))).astype(np.float32) / 255.0
    r, b = arr[..., 0], arr[..., 2]
    if key == "warm":
        cloud = r - b * 0.6
    else:
        cloud = arr.min(-1) - (b - r) * 0.5
    lum = arr.mean(-1)

    def norm(a):
        lo_, hi_ = np.percentile(a, 2), np.percentile(a, 99.5)
        return np.clip((a - lo_) / max(1e-6, hi_ - lo_), 0, 1)

    cloud, lum = norm(cloud), norm(lum)
    if overlap:
        f = np.linspace(0, 1, overlap, dtype=np.float32)[None, :]
        for a in (cloud, lum):
            a[:, :overlap] = a[:, w:w + overlap] * (1 - f) + a[:, :overlap] * f
    cloud, lum = cloud[:, :w], lum[:, :w]
    th = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    solid = np.clip((cloud - cut[0]) / (cut[1] - cut[0]), 0, 1) > th
    t = np.clip((lum - light[0]) / (light[1] - light[0]), 0, 1) * (len(tones) - 1)
    idx = np.clip(np.floor(t + th), 0, len(tones) - 1).astype(np.int32)
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.array(tones, np.uint8)[idx]
    out[..., 3] = np.where(solid, 255, 0)
    return Image.fromarray(out)


def credits(meta_csvs, ids=None):
    """Rows (id, title, author, page, licence) for the photos used, from Open Images metadata files."""
    want = set(ids or used)
    rows = []
    for path in meta_csvs:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["ImageID"] in want:
                    rows.append((r["ImageID"], r["Title"], r["Author"], r["OriginalLandingURL"], r["License"]))
    return sorted(rows)
