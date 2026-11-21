"""The player's own body, dressed: a 90s tracksuit, a knitted cap and a face,
drawn as chunky 8-bit pixels so the player looks like the other drawn people
in the games instead of a flat silhouette.

g.figure(inp, style="dressed") uses it. The joints come from the same mirror
as the flat figure (ui.figure_points), so what a game tests is still exactly
what is drawn. Drawn at lo resolution into a small box around the body, then
scaled up with hard pixels onto the hd layer.
"""
import pygame
from .palette import pal
from . import ui

SKIN = (232, 190, 160)
SKIN_DARK = (196, 146, 118)


def outfit(slot=0, color=None):
    """Colours for a player: the jacket carries the player's colour."""
    jacket = color if color is not None else (pal.amber if slot == 0 else pal.lite(pal.tram, 0.1))
    return {
        "jacket": jacket,
        "jacket_dark": pal.dark(jacket, 0.3),
        "stripe": pal.plaster,
        "trousers": pal.dark(pal.daugava, 0.1),
        "trousers_dark": pal.dark(pal.daugava, 0.45),
        "shoe": pal.balsam,
        "cap": pal.carmine if slot == 0 else pal.verdigris,
        "skin": SKIN,
        "skin_dark": SKIN_DARK,
        "ink": pal.balsam,
    }


def _limb(surf, col, a, b, w):
    pygame.draw.line(surf, col, a, b, w)
    pygame.draw.circle(surf, col, b, max(1, w // 2))
    pygame.draw.circle(surf, col, a, max(1, w // 2))


def draw_dressed(surf, body, cx, floor_y, height, colours, ref_x=0.0, ref_floor=ui.FLOOR_Y,
                 ref_height=ui.DEMO_HEIGHT, outline=True, blink=False, shadow=True):
    """Draw on surf in its own pixels (lo units, 1 px = 1 lo unit). Returns the joints."""
    if body is None or len(body.joints) < 4:
        return None
    s, p = ui.figure_points(body, cx, floor_y, height, ref_x, ref_floor, ref_height)
    # knees toward the camera splay out, as in the flat figure
    for side, sign in (("l", -1), ("r", 1)):
        hip, knee, ankle = p.get(side + "_hip"), p.get(side + "_knee"), p.get(side + "_ankle")
        if hip and knee and ankle:
            fwd = (hip[2] + ankle[2]) / 2 - knee[2]
            if fwd > 0.02:
                p[side + "_knee"] = (knee[0] + sign * fwd * s * 0.9, knee[1], knee[2])

    def xy(n):
        return (round(p[n][0]), round(p[n][1]))

    have = lambda *ns: all(n in p for n in ns)
    c = colours
    limb = max(3, round(0.115 * s))
    ink = c["ink"]

    if shadow:
        sw = round(0.30 * s)
        pygame.draw.ellipse(surf, pal.dark(pal.daugava, 0.5), (round(cx - sw), round(floor_y - 1), sw * 2, 3))

    def legs(grow):
        for side in ("l", "r"):
            if have(side + "_hip", side + "_knee", side + "_ankle"):
                col = ink if grow else c["trousers"]
                _limb(surf, col, xy(side + "_hip"), xy(side + "_knee"), limb + 1 + grow * 2)
                _limb(surf, col, xy(side + "_knee"), xy(side + "_ankle"), limb + grow * 2)
                if not grow:                                  # the white side stripe
                    out = -1 if side == "l" else 1
                    h, k, a = xy(side + "_hip"), xy(side + "_knee"), xy(side + "_ankle")
                    pygame.draw.line(surf, c["stripe"], (h[0] + out, h[1] + 1), (k[0] + out, k[1]), 1)
                    pygame.draw.line(surf, c["stripe"], (k[0] + out, k[1]), (a[0] + out, a[1] - 1), 1)
                ax, ay = xy(side + "_ankle")
                fw = limb + 2 + grow * 2
                pygame.draw.ellipse(surf, ink if grow else c["shoe"],
                                    (ax - fw // 2 + (-2 if side == "l" else 2), ay - 2 - grow, fw + 1, 4 + grow * 2))

    def torso(grow):
        if not have("l_shoulder", "r_shoulder", "r_hip", "l_hip"):
            return
        ls, rs, rh, lh = xy("l_shoulder"), xy("r_shoulder"), xy("r_hip"), xy("l_hip")
        poly = [(ls[0] - 3, ls[1] - 1), (rs[0] + 3, rs[1] - 1), (rh[0] + 3, rh[1] + 3), (lh[0] - 3, lh[1] + 3)]
        if grow:
            pygame.draw.polygon(surf, ink, poly, 0)
            pygame.draw.polygon(surf, ink, poly, 3)
            return
        pygame.draw.polygon(surf, c["jacket"], poly)
        # shading down the far side, a zip and a ribbed hem
        mid_top = ((ls[0] + rs[0]) // 2, (ls[1] + rs[1]) // 2)
        mid_bot = ((lh[0] + rh[0]) // 2, (lh[1] + rh[1]) // 2 + 2)
        pygame.draw.polygon(surf, c["jacket_dark"], [(mid_top[0] + 3, mid_top[1]), (rs[0] + 3, rs[1] - 1), (rh[0] + 3, rh[1] + 3), (mid_bot[0] + 3, mid_bot[1] + 1)])
        pygame.draw.line(surf, c["stripe"], (mid_top[0], mid_top[1] + 2), mid_bot, 1)
        pygame.draw.line(surf, c["jacket_dark"], (lh[0] - 3, lh[1] + 2), (rh[0] + 3, rh[1] + 2), 2)
        pygame.draw.line(surf, c["stripe"], (ls[0], ls[1]), (rs[0], rs[1]), 1)      # collar

    def arms(grow):
        for side in ("l", "r"):
            if have(side + "_shoulder", side + "_elbow", side + "_wrist"):
                col = ink if grow else c["jacket"]
                _limb(surf, col, xy(side + "_shoulder"), xy(side + "_elbow"), limb + grow * 2)
                _limb(surf, col, xy(side + "_elbow"), xy(side + "_wrist"), limb - 1 + grow * 2)
                if not grow:
                    sh, el, wr = xy(side + "_shoulder"), xy(side + "_elbow"), xy(side + "_wrist")
                    pygame.draw.line(surf, c["stripe"], sh, el, 1)
                    pygame.draw.line(surf, c["stripe"], el, wr, 1)
                wx, wy = xy(side + "_wrist")
                r = max(2, round(0.05 * s)) + grow
                pygame.draw.circle(surf, ink if grow else c["skin"], (wx, wy), r)

    def head(grow):
        if "nose" not in p:
            return
        hx, hy = xy("nose")
        r = max(4, round(0.14 * s))
        if grow:
            pygame.draw.circle(surf, ink, (hx, hy), r + 1)
            pygame.draw.rect(surf, ink, (hx - r - 1, hy - r - 3, 2 * r + 3, r + 2))
            return
        if have("l_shoulder", "r_shoulder"):                      # neck
            nb = ((xy("l_shoulder")[0] + xy("r_shoulder")[0]) // 2, xy("l_shoulder")[1])
            pygame.draw.line(surf, c["skin_dark"], (hx, hy + r - 1), nb, max(2, limb - 1))
        pygame.draw.circle(surf, c["skin"], (hx, hy), r)
        # knitted cap with a turned-up brim and a bobble
        pygame.draw.rect(surf, c["cap"], (hx - r, hy - r - 2, 2 * r + 1, r + 1))
        pygame.draw.rect(surf, pal.dark(c["cap"], 0.3), (hx - r, hy - 2, 2 * r + 1, 2))
        pygame.draw.circle(surf, c["stripe"], (hx, hy - r - 3), 2)
        # face: two eyes (a line when blinking) and cheeks
        ey = hy + 1
        if blink:
            pygame.draw.line(surf, ink, (hx - 3, ey + 1), (hx - 2, ey + 1))
            pygame.draw.line(surf, ink, (hx + 2, ey + 1), (hx + 3, ey + 1))
        else:
            surf.fill(ink, (hx - 3, ey, 2, 2))
            surf.fill(ink, (hx + 2, ey, 2, 2))
        surf.fill(pal.lite(pal.carmine, 0.4), (hx - 5, ey + 3, 2, 1))
        surf.fill(pal.lite(pal.carmine, 0.4), (hx + 4, ey + 3, 2, 1))
        surf.fill(SKIN_DARK, (hx - 1, ey + 4, 3, 1))

    if outline:
        legs(1)
        torso(1)
        arms(1)
        head(1)
    legs(0)
    torso(0)
    arms(0)
    head(0)
    return p


class Dresser:
    """Keeps a small scratch surface and draws dressed figures onto g.hd."""

    PAD = 14

    def __init__(self):
        self._lo = None
        self._blink = {}

    def draw(self, g, body, cx, floor_y, height, colours, alpha=255, now=0.0, slot=0, **ref):
        if body is None:
            return
        _, p = ui.figure_points(body, cx, floor_y, height, **ref)
        xs = [v[0] for v in p.values()] + [cx]
        ys = [v[1] for v in p.values()] + [floor_y]
        x0, y0 = int(min(xs)) - self.PAD, int(min(ys)) - self.PAD - 6
        x1, y1 = int(max(xs)) + self.PAD, int(max(ys)) + self.PAD
        w, h = max(1, x1 - x0), max(1, y1 - y0)
        if self._lo is None or self._lo.get_width() < w or self._lo.get_height() < h:
            self._lo = pygame.Surface((max(w, 120), max(h, 160)), pygame.SRCALPHA, 32)
        surf = self._lo
        surf.fill((0, 0, 0, 0))
        blink = (now + slot * 1.7) % 3.6 < 0.12                   # a blink every few seconds
        draw_dressed(surf, body, cx - x0, floor_y - y0, height, colours, blink=blink, **ref)
        part = surf.subsurface((0, 0, w, h))
        k = g.scale
        big = pygame.transform.scale(part, (w * k, h * k))
        if alpha < 255:
            big.set_alpha(max(0, int(alpha)))
        g.hd.blit(big, (x0 * k, y0 * k))
