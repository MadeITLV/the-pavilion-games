"""Shared pixel font: 5x7 capitals with Latvian marks, in a 6x12 cell."""
import pygame

GLYPHS = {
 'A':["01110","10001","10001","11111","10001","10001","10001"],
 'B':["11110","10001","10001","11110","10001","10001","11110"],
 'C':["01111","10000","10000","10000","10000","10000","01111"],
 'D':["11110","10001","10001","10001","10001","10001","11110"],
 'E':["11111","10000","10000","11110","10000","10000","11111"],
 'F':["11111","10000","10000","11110","10000","10000","10000"],
 'G':["01111","10000","10000","10011","10001","10001","01111"],
 'H':["10001","10001","10001","11111","10001","10001","10001"],
 'I':["11111","00100","00100","00100","00100","00100","11111"],
 'J':["00111","00001","00001","00001","00001","10001","01110"],
 'K':["10001","10010","10100","11000","10100","10010","10001"],
 'L':["10000","10000","10000","10000","10000","10000","11111"],
 'M':["10001","11011","10101","10101","10001","10001","10001"],
 'N':["10001","11001","10101","10011","10001","10001","10001"],
 'O':["01110","10001","10001","10001","10001","10001","01110"],
 'P':["11110","10001","10001","11110","10000","10000","10000"],
 'Q':["01110","10001","10001","10001","10101","10010","01101"],
 'R':["11110","10001","10001","11110","10100","10010","10001"],
 'S':["01111","10000","10000","01110","00001","00001","11110"],
 'T':["11111","00100","00100","00100","00100","00100","00100"],
 'U':["10001","10001","10001","10001","10001","10001","01110"],
 'V':["10001","10001","10001","10001","10001","01010","00100"],
 'W':["10001","10001","10001","10101","10101","11011","10001"],
 'X':["10001","10001","01010","00100","01010","10001","10001"],
 'Y':["10001","10001","01010","00100","00100","00100","00100"],
 'Z':["11111","00001","00010","00100","01000","10000","11111"],
 '0':["01110","10001","10011","10101","11001","10001","01110"],
 '1':["00100","01100","00100","00100","00100","00100","01110"],
 '2':["01110","10001","00001","00010","00100","01000","11111"],
 '3':["11110","00001","00001","01110","00001","00001","11110"],
 '4':["00010","00110","01010","10010","11111","00010","00010"],
 '5':["11111","10000","11110","00001","00001","10001","01110"],
 '6':["00110","01000","10000","11110","10001","10001","01110"],
 '7':["11111","00001","00010","00100","01000","01000","01000"],
 '8':["01110","10001","10001","01110","10001","10001","01110"],
 '9':["01110","10001","10001","01111","00001","00001","01110"],
 '.':["00000","00000","00000","00000","00000","01100","01100"],
 ',':["00000","00000","00000","00000","00000","00100","01000"],
 '!':["00100","00100","00100","00100","00100","00000","00100"],
 '?':["01110","10001","00001","00010","00100","00000","00100"],
 ':':["00000","00100","00100","00000","00100","00100","00000"],
 ';':["00000","00100","00100","00000","00100","00100","01000"],
 '-':["00000","00000","00000","11111","00000","00000","00000"],
 '+':["00000","00100","00100","11111","00100","00100","00000"],
 '/':["00001","00001","00010","00100","01000","10000","10000"],
 '(':["00010","00100","01000","01000","01000","00100","00010"],
 ')':["01000","00100","00010","00010","00010","00100","01000"],
 '%':["11001","11001","00010","00100","01000","10011","10011"],
 "'":["00100","00100","01000","00000","00000","00000","00000"],
 '"':["01010","01010","00000","00000","00000","00000","00000"],
 '*':["00000","10101","01110","11111","01110","10101","00000"],
 '=':["00000","00000","11111","00000","11111","00000","00000"],
 '<':["00010","00100","01000","10000","01000","00100","00010"],
 '>':["01000","00100","00010","00001","00010","00100","01000"],
 '_':["00000","00000","00000","00000","00000","00000","11111"],
 ' ':["00000"]*7,
}
# Latvian letters: base glyph plus a mark (macron, caron, cedilla)
MARKS = {'Ā':('A','m'),'Ē':('E','m'),'Ī':('I','m'),'Ū':('U','m'),
         'Č':('C','c'),'Š':('S','c'),'Ž':('Z','c'),
         'Ķ':('K','d'),'Ļ':('L','d'),'Ņ':('N','d'),'Ģ':('G','d')}
MARK_ROWS = {'m': {-2: "01110"}, 'c': {-3: "01010", -2: "00100"},
             'd': {8: "00100", 9: "01000"}}

CELL_W, CELL_H, TOP = 6, 13, 3      # lines are set 12 apart; row 13 holds the tail of a cedilla
LATVIAN_ALPHABET = "AĀBCČDEĒFGĢHIĪJKĶLĻMNŅOPRSŠTUŪVZŽ"
CHARSET = set(GLYPHS) | set(MARKS)


def normalise(s):
    return str(s).upper()


def unsupported(s):
    """Characters of s the font cannot draw."""
    return sorted({ch for ch in normalise(s) if ch not in CHARSET and ch != '\n'})


def _rows(ch):
    base, mark = MARKS.get(ch, (ch, None))
    rows = dict(enumerate(GLYPHS.get(base, GLYPHS['?'])))
    if mark:
        rows.update(MARK_ROWS[mark])
    return rows


_cache = {}
MODE = "alpha"          # how glyph surfaces are built; choose_mode() picks one that works here
_KEY = (255, 0, 255)


def text_width(s, scale=1):
    n = len(normalise(s))
    return max(0, (n * CELL_W - 1) * scale)


def _pixels(s):
    """Font pixels of the string at 1x: [(x, y)]."""
    out = []
    for i, ch in enumerate(s):
        for gy, row in _rows(ch).items():
            for gx, bit in enumerate(row):
                if bit == '1':
                    out.append((i * CELL_W + gx, gy + TOP))
    return out


def _outlined(s):
    """Font pixels of the string with a one-pixel ring around every stroke, at 1x and
    moved one pixel right and down so the ring fits: ([ink], [ring])."""
    ink = {(x + 1, y + 1) for x, y in _pixels(s)}
    ring = {(x + dx, y + dy) for x, y in ink for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - ink
    return sorted(ink), sorted(ring)


def _build(s, color, px, mode, outline=None):
    w, h = max(1, len(s) * CELL_W - 1), CELL_H
    color = tuple(color)[:3]
    if outline is None:
        layers = [(_pixels(s), color)]
    else:
        ink, ring = _outlined(s)
        w, h = w + 2, h + 2
        layers = [(ring, tuple(outline)[:3]), (ink, color)]
    if mode == "alpha":
        # raw RGBA bytes, then the same convert_alpha() route that loaded PNG sprites take
        buf = bytearray(w * h * 4)
        for pts, c in layers:
            rgba = bytes((*c, 255))
            for x, y in pts:
                o = (y * w + x) * 4
                buf[o:o + 4] = rgba
        small = pygame.image.frombuffer(bytes(buf), (w, h), "RGBA")
        surf = pygame.transform.scale(small, (w * px, h * px)) if px != 1 else small.copy()
        if pygame.display.get_surface() is not None:
            surf = surf.convert_alpha()
        return surf
    # "key": no per-pixel alpha at all, one colour stands for "see through"
    used = {c for _, c in layers}
    key = next(k for k in (_KEY, (0, 255, 255), (1, 2, 3)) if k not in used)
    small = pygame.Surface((w, h))
    small.fill(key)
    for pts, c in layers:
        for x, y in pts:
            small.set_at((x, y), c)
    surf = pygame.transform.scale(small, (w * px, h * px)) if px != 1 else small
    surf.set_colorkey(key)
    return surf


CACHE_MAX = 600


def render(s, color, px, outline=None):
    """Surface with the string drawn at px screen pixels per font pixel.
    outline: a colour for a one-font-pixel ring around the letters, so they read
    over a photo; the surface is then one font pixel bigger on every side (blit it
    px up and left of where the plain text would go)."""
    s = normalise(s)
    key = (s, tuple(color), px, MODE, None if outline is None else tuple(outline))
    surf = _cache.get(key)
    if surf is None:
        # drop the oldest few instead of emptying the whole cache: emptying it made
        # every line on the screen be drawn anew in one frame, a visible hitch
        while len(_cache) >= CACHE_MAX:
            del _cache[next(iter(_cache))]
        surf = _cache[key] = _build(s, color, px, MODE, outline)
    return surf


def _works(mode, like):
    """Draw a letter onto a surface like the real target and read the pixels back."""
    try:
        probe = like.copy()
        back, ink = (10, 20, 200), (250, 40, 30)
        probe.fill(back)
        probe.blit(_build("I", ink, 2, mode), (4, 4))
        on = probe.get_at((4 + 2 * 2, 4 + (TOP + 3) * 2))[:3]       # the stem of the I
        off = probe.get_at((4, 4 + (TOP + 3) * 2))[:3]             # beside it
        corner = probe.get_at((4, 4))[:3]                           # above it
        return on == ink and off == back and corner == back
    except Exception:
        return False


def choose_mode(like):
    """Pick a glyph-building method that really draws on this machine. Some
    pygame/SDL builds blit small per-pixel-alpha surfaces as solid boxes."""
    global MODE
    for mode in ("alpha", "key"):
        if _works(mode, like):
            MODE = mode
            _cache.clear()
            return mode
    MODE = "key"
    _cache.clear()
    return None
