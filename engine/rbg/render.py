"""Two drawing layers: an 8-bit 320x180 canvas scaled in whole steps, and a
full-resolution layer above it for high-definition sprites."""
import pygame
from . import font
from .palette import pal

LO_W, LO_H = 320, 180
SPRITE_DENSITY = 4          # sprite pixels per lo unit when no height is given


class G:
    """What a game's draw(g) receives."""

    def __init__(self, scale):
        self.scale = scale
        self.pal = pal
        self.W, self.H = LO_W, LO_H
        # Both layers are plain 32-bit RGBA, the one surface format every blit
        # path here shares, whatever the display's own format is.
        self.lo = pygame.Surface((LO_W, LO_H), pygame.SRCALPHA, 32)
        self.hd = pygame.Surface((LO_W * scale, LO_H * scale), pygame.SRCALPHA, 32)
        self.font_mode = font.choose_mode(self.lo)
        if self.font_mode != "alpha":
            import sys
            print(f"note: text drawing fell back to {self.font_mode!r} on this machine "
                  f"(pygame {pygame.version.ver}, SDL {pygame.get_sdl_version()})", file=sys.stderr)
        self._shake = (0, 0)
        self._scaled = {}
        self.crt = "soft"            # "soft": faint scanlines and vignette, "off": clean pixels
        self._crt_cache = None

    def begin(self):
        self.lo.fill(pal.balsam)
        self.hd.fill((0, 0, 0, 0))
        self._shake = (0, 0)

    def shake(self, dx, dy):
        self._shake = (dx, dy)

    def nudge(self, dx, dy):
        """Add to this frame's shake (ctx.fx uses it, so a game's own shake still counts)."""
        self._shake = (self._shake[0] + dx, self._shake[1] + dy)

    # ---- sprites -------------------------------------------------------
    def _fit(self, img, h_px, flip):
        key = (id(img), h_px, flip)
        hit = self._scaled.get(key)
        if hit is not None and hit[0] is img:
            return hit[1]
        w_px = max(1, round(img.get_width() * h_px / img.get_height()))
        if (w_px, h_px) == img.get_size():
            out = img
        else:
            out = pygame.transform.scale(img, (w_px, h_px))     # hard pixels, never smoothed
        if flip:
            out = pygame.transform.flip(out, True, False)
        if len(self._scaled) > 800:
            self._scaled.clear()
        self._scaled[key] = (img, out)       # keep img alive so id() stays unique
        return out

    def sprite(self, img, x, y, h=None, anchor="center", flip=False, angle=0, alpha=255):
        """Draw a high-definition sprite at lo position (x, y). h is its height in lo units."""
        if h is None:
            h = img.get_height() / SPRITE_DENSITY
        h_px = max(1, round(h * self.scale))
        s = self._fit(img, h_px, flip)
        if angle:
            s = pygame.transform.rotate(s, angle)
        if alpha < 255:
            s = s.copy()
            s.set_alpha(max(0, int(alpha)))
        r = s.get_rect()
        px, py = round(x * self.scale), round(y * self.scale)
        if anchor == "center":
            r.center = (px, py)
        elif anchor == "midbottom":
            r.midbottom = (px, py)
        elif anchor == "topleft":
            r.topleft = (px, py)
        elif anchor == "midtop":
            r.midtop = (px, py)
        else:
            raise ValueError(f"sprite anchor {anchor!r}: use center, midbottom, midtop or topleft")
        self.hd.blit(s, r)
        return r

    # ---- text ----------------------------------------------------------
    def text_width(self, s, scale=1):
        return font.text_width(s, scale)

    def text(self, s, x, y, color=None, scale=1, align="left", shadow=None, layer="lo"):
        """Shared pixel font. x, y and scale are in lo units on both layers."""
        color = pal.plaster if color is None else color
        w = font.text_width(s, scale)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        if layer == "hd":
            px = max(1, round(scale * self.scale))
            target, k = self.hd, self.scale
        else:
            px = max(1, round(scale))
            target, k = self.lo, 1
        if shadow is not None:
            target.blit(font.render(s, shadow, px), (round(x * k) + px, round(y * k) + px))
        target.blit(font.render(s, color, px), (round(x * k), round(y * k)))
        return w

    # ---- output --------------------------------------------------------
    def present(self, window):
        ww, wh = window.get_size()
        ox = (ww - LO_W * self.scale) // 2 + round(self._shake[0] * self.scale)
        oy = (wh - LO_H * self.scale) // 2 + round(self._shake[1] * self.scale)
        window.fill((0, 0, 0))
        big = pygame.transform.scale(self.lo, (LO_W * self.scale, LO_H * self.scale))
        window.blit(big, (ox, oy))
        window.blit(self.hd, (ox, oy))
        if self.crt != "off":
            window.blit(self._crt_overlay(), (ox, oy))

    def _crt_overlay(self):
        """Faint dark line every lo row and a soft vignette: a hint of an old
        arcade tube, made once per window size."""
        size = (LO_W * self.scale, LO_H * self.scale)
        if self._crt_cache is not None and self._crt_cache.get_size() == size:
            return self._crt_cache
        ov = pygame.Surface(size, pygame.SRCALPHA, 32)
        k = self.scale
        if k >= 3:
            line = max(1, k // 4)
            for y in range(0, size[1], k):
                ov.fill((0, 0, 0, 34), (0, y + k - line, size[0], line))
        # vignette: darken the edges in a few soft rectangular steps
        steps = 16
        for i in range(steps):
            a = 3 + i // 2
            inset = round((steps - i) * min(size) * 0.007)
            r = pygame.Rect(0, 0, size[0], size[1]).inflate(-2 * inset, -2 * inset)
            edge = pygame.Surface(size, pygame.SRCALPHA, 32)
            edge.fill((10, 6, 12, a))
            edge.fill((0, 0, 0, 0), r)
            ov.blit(edge, (0, 0))
        self._crt_cache = ov
        return ov

    def window_to_lo(self, window, pos):
        ww, wh = window.get_size()
        ox = (ww - LO_W * self.scale) // 2
        oy = (wh - LO_H * self.scale) // 2
        return ((pos[0] - ox) / self.scale, (pos[1] - oy) / self.scale)
