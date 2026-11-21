"""Two drawing layers: an 8-bit 320x180 canvas scaled in whole steps, and a
full-resolution layer above it for high-definition sprites."""
import pygame
from . import font
from .palette import pal

LO_W, LO_H = 320, 180
SPRITE_DENSITY = 4          # sprite pixels per lo unit when no height is given


def pick_render_scale(desktop, cap=4):
    """How big to draw for a full-screen display: (scale, gpu).
    The picture is drawn at 320*scale by 180*scale. Drawing gets slower with the
    square of the scale, so a display bigger than `cap` steps gets the picture
    drawn at `cap` and the graphics card enlarges it to fill the screen (gpu True).
    4 is the default cap because sprites carry 4 pixels per lo unit: drawing any
    bigger only enlarges them on the processor, which the graphics card does for free."""
    fit = max(1, min(desktop[0] // LO_W, desktop[1] // LO_H))
    if fit <= cap:
        return fit, False
    return max(1, cap), True


def pick_display(sizes, wanted=None):
    """Which display to open full screen on. wanted = an index from --display;
    otherwise the biggest one, and of equal ones the last (an external screen
    is listed after the built-in one)."""
    if not sizes:
        return 0
    if wanted is not None:
        return max(0, min(len(sizes) - 1, wanted))
    return max(range(len(sizes)), key=lambda i: (sizes[i][0] * sizes[i][1], i))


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

    def figure(self, inp, color=None, alpha=255, outline=None, hands=None, shadow=True, style="flat"):
        """Draw a player's own body as a flat figure, where `inp.stage(...)` put it.
        It moves as the player moves, eased to the screen's frame rate. color
        defaults to the player's colour (amber, light blue for player two).
        style="dressed" draws the same body as a chunky 8-bit person in a
        tracksuit and knitted cap (the jacket in the player's colour) instead.
        Draws on the hd layer, so call order is draw order."""
        body, f = getattr(inp, "body", None), getattr(inp, "frame", None)
        if body is None or f is None:
            return
        from . import ui
        cx, floor_y, height, follow = inp._stage
        if style == "dressed":
            from . import costume
            if getattr(self, "_dresser", None) is None:
                self._dresser = costume.Dresser()
            self._dresser.draw(self, body, cx, floor_y, height, costume.outfit(inp.slot, color),
                               alpha=alpha, now=pygame.time.get_ticks() / 1000, slot=inp.slot,
                               ref_x=f.base.spot_x if follow else body.hip[0],
                               ref_floor=f.base.ankle_y, ref_height=f.base.height)
            return
        if color is None:
            color = pal.amber if inp.slot == 0 else pal.lite(pal.tram, 0.35)
        k = self.scale
        target = self.hd
        if alpha < 255:
            if getattr(self, "_fig", None) is None:
                self._fig = pygame.Surface(self.hd.get_size(), pygame.SRCALPHA, 32)
            target = self._fig
            target.fill((0, 0, 0, 0))
        ui.draw_figure(target, body, cx * k, floor_y * k, height * k, color,
                       ref_x=f.base.spot_x if follow else body.hip[0], ref_floor=f.base.ankle_y,
                       ref_height=f.base.height, outline=outline, hands=hands, shadow=shadow)
        if alpha < 255:
            target.set_alpha(max(0, int(alpha)))
            self.hd.blit(target, (0, 0))

    # ---- text ----------------------------------------------------------
    def text_width(self, s, scale=1):
        return font.text_width(s, scale)

    def text(self, s, x, y, color=None, scale=1, align="left", shadow=None, layer="lo", plate=None,
             outline=None, alpha=255):
        """Shared pixel font. x, y and scale are in lo units on both layers.
        plate: a colour to fill behind the text, so a HUD line stays readable
        over a busy backdrop (drawn on the lo layer).
        outline: a colour for a one-pixel ring around every letter, the way to keep
        a word readable over a photo without a plate (pal.balsam is the usual one).
        alpha: below 255 the text is see-through (for a fade)."""
        color = pal.plaster if color is None else color
        w = font.text_width(s, scale)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        if plate is not None:
            pygame.draw.rect(self.lo, plate, (round(x) - 2, round(y + 1 * scale), round(w) + 4, round(10 * scale)))
        if layer == "hd":
            px = max(1, round(scale * self.scale))
            target, k = self.hd, self.scale
        else:
            px = max(1, round(scale))
            target, k = self.lo, 1
        tx, ty = round(x * k), round(y * k)
        if shadow is not None:
            self._blit_text(target, font.render(s, shadow, px, outline),
                            tx + px - (px if outline is not None else 0),
                            ty + px - (px if outline is not None else 0), alpha)
        if outline is not None:
            self._blit_text(target, font.render(s, color, px, outline), tx - px, ty - px, alpha)
        else:
            self._blit_text(target, font.render(s, color, px), tx, ty, alpha)
        return w

    @staticmethod
    def _blit_text(target, surf, x, y, alpha):
        if alpha >= 255:
            target.blit(surf, (x, y))
            return
        if alpha <= 0:
            return
        surf.set_alpha(int(alpha))           # the surface is shared by the font cache:
        target.blit(surf, (x, y))            # put its alpha back straight after
        surf.set_alpha(255)

    # ---- output --------------------------------------------------------
    def present(self, window):
        ww, wh = window.get_size()
        ox = (ww - LO_W * self.scale) // 2 + round(self._shake[0] * self.scale)
        oy = (wh - LO_H * self.scale) // 2 + round(self._shake[1] * self.scale)
        size = (LO_W * self.scale, LO_H * self.scale)
        if (ox, oy) != (0, 0) or (ww, wh) != size:
            window.fill((0, 0, 0))          # bars around the picture, or a shaken frame
        frame = self._frame_for(window, size)
        if frame is not None:
            # scale the 8-bit layer straight into the window when the picture lies
            # inside it (nearly every frame: no copy at all), else into a reusable
            # surface of the window's own format; no alpha maths for an opaque picture
            rect = pygame.Rect((ox, oy), size)
            if window.get_rect().contains(rect) and self._scale_into(window, rect):
                pass
            else:
                pygame.transform.scale(self.lo, size, frame)
                window.blit(frame, (ox, oy))
        else:
            window.blit(pygame.transform.scale(self.lo, size), (ox, oy))
        window.blit(self.hd, (ox, oy))
        if self.crt != "off":
            self._crt(window, ox, oy, size)

    fast_present = True

    def _scale_into(self, window, rect):
        """Scale the lo layer into the part of the window at rect. False where this
        display does not allow it (then the copying path is used from then on)."""
        if self.__dict__.get("_direct_ok") is False:
            return False
        try:
            pygame.transform.scale(self.lo, rect.size, window.subsurface(rect))
            self._direct_ok = True
            return True
        except (pygame.error, ValueError):
            self._direct_ok = False
            return False

    def _frame_for(self, window, size):
        """A reusable opaque surface the size of the picture, or None where the
        window's pixel layout differs from the layers' (then the plain path is used)."""
        if not self.fast_present:
            return None
        f = self.__dict__.get("_frame")
        if f is not None and f.get_size() == size and self._frame_win == window.get_masks():
            return f
        self._frame_win = window.get_masks()
        ok = window.get_bytesize() == 4 and window.get_masks()[:3] == self.lo.get_masks()[:3]
        self._frame = pygame.Surface(size, 0, window) if ok else None
        return self._frame

    def _crt(self, window, ox, oy, size):
        """Faint dark line every lo row and a soft vignette: a hint of an old
        arcade tube. Cheap on purpose (the camera's pose model shares the CPU):
        the lines are multiply-fills over a quarter of the rows' pixels, and the
        vignette is four thin edge strips, not a full-screen alpha blit."""
        k = self.scale
        if k >= 3:
            line = max(1, k // 4)
            shade = (222, 222, 222)
            w = size[0]
            for y in range(oy + k - line, oy + size[1], k):
                window.fill(shade, (ox, y, w, line), special_flags=pygame.BLEND_MULT)
        for strip, pos in self._vignette(size):
            window.blit(strip, (ox + pos[0], oy + pos[1]))

    def _vignette(self, size):
        if self._crt_cache is not None and self._crt_cache[0] == size:
            return self._crt_cache[1]
        steps = 16
        band = round(steps * min(size) * 0.007) + 1
        ov = pygame.Surface(size, pygame.SRCALPHA, 32)
        for i in range(steps):
            a = 3 + i // 2
            inset = round((steps - i) * min(size) * 0.007)
            r = pygame.Rect(0, 0, size[0], size[1]).inflate(-2 * inset, -2 * inset)
            edge = pygame.Surface(size, pygame.SRCALPHA, 32)
            edge.fill((10, 6, 12, a))
            edge.fill((0, 0, 0, 0), r)
            ov.blit(edge, (0, 0))
        w, h = size
        rects = [pygame.Rect(0, 0, w, band), pygame.Rect(0, h - band, w, band),
                 pygame.Rect(0, band, band, h - 2 * band), pygame.Rect(w - band, band, band, h - 2 * band)]
        strips = [(ov.subsurface(r).copy(), r.topleft) for r in rects]
        self._crt_cache = (size, strips)
        return strips

    def window_to_lo(self, window, pos):
        ww, wh = window.get_size()
        ox = (ww - LO_W * self.scale) // 2
        oy = (wh - LO_H * self.scale) // 2
        return ((pos[0] - ox) / self.scale, (pos[1] - oy) / self.scale)
