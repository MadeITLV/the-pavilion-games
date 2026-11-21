"""Character animation helpers: draw-time squash, stretch and tilt, blinks,
and short reaction clocks. Nothing here touches the rules or ctx.rng; any
randomness comes from the caller's own random.Random, so a seeded round plays
the same with or without it.

    st = Stretch()
    st.draw(g, img, x, y, h, sx=1.05, sy=0.95, anchor="midbottom", angle=3)

Each game keeps its own copy of this file so the games stay separate plug-ins.
"""
import math

import pygame
from rbg.juice import clamp01, ease_out_back, squash


class Stretch:
    """g.sprite with separate width and height scale, cached by screen size.
    sx, sy multiply the width and height the sprite would have at height h."""

    def __init__(self, limit=360):
        self.cache = {}
        self.limit = limit

    def surf(self, g, img, h, sx=1.0, sy=1.0, flip=False):
        k = g.scale
        iw, ih = img.get_size()
        hp = max(1, round(h * sy * k))
        wp = max(1, round(iw * h / ih * sx * k))
        key = (id(img), wp, hp, flip)
        hit = self.cache.get(key)
        if hit is not None and hit[0] is img:
            return hit[1]
        out = img if (wp, hp) == (iw, ih) else pygame.transform.scale(img, (wp, hp))
        if flip:
            out = pygame.transform.flip(out, True, False)
        if len(self.cache) > self.limit:
            self.cache.clear()
        self.cache[key] = (img, out)
        return out

    def draw(self, g, img, x, y, h=None, sx=1.0, sy=1.0, anchor="midbottom", flip=False,
             angle=0.0, alpha=255):
        if h is None:
            h = img.get_height() / 4
        if h * min(sx, sy) <= 0.05 or alpha <= 0:
            return None
        s = self.surf(g, img, h, sx, sy, flip)
        if angle and abs(angle) >= 0.25:
            # rotate about the anchor point, not the box centre
            w0, h0 = s.get_size()
            pivot = {"midbottom": (w0 / 2, h0), "midtop": (w0 / 2, 0),
                     "topleft": (0, 0)}.get(anchor, (w0 / 2, h0 / 2))
            off = pygame.math.Vector2(w0 / 2 - pivot[0], h0 / 2 - pivot[1]).rotate(-angle)
            s = pygame.transform.rotate(s, angle)
            r = s.get_rect(center=(round(x * g.scale + off.x), round(y * g.scale + off.y)))
        else:
            r = s.get_rect()
            px, py = round(x * g.scale), round(y * g.scale)
            setattr(r, {"midbottom": "midbottom", "midtop": "midtop", "topleft": "topleft"}
                    .get(anchor, "center"), (px, py))
        if alpha < 255:
            s = s.copy()
            s.set_alpha(int(alpha))
        g.hd.blit(s, r)
        return r


class Blinker:
    """Eyes that close for a moment every few seconds, now and then twice."""

    def __init__(self, rng, every=(2.2, 5.0), secs=0.12):
        self.rng, self.every, self.secs = rng, every, secs
        self.t = 0.0
        self.next = rng.uniform(0.4, every[1])
        self.double = False

    def tick(self, dt):
        self.t += dt
        if self.t > self.next + self.secs:
            if not self.double and self.rng.random() < 0.2:
                self.double = True
                self.next = self.t + 0.12
            else:
                self.double = False
                self.next = self.t + self.rng.uniform(*self.every)

    @property
    def shut(self):
        return self.next <= self.t <= self.next + self.secs


class Clocks:
    """Named one-shot timers: start('cheer'), then age('cheer') counts up."""

    def __init__(self):
        self.ages = {}

    def start(self, name):
        self.ages[name] = 0.0

    def tick(self, dt):
        for k in self.ages:
            self.ages[k] += dt

    def age(self, name, default=99.0):
        return self.ages.get(name, default)

    def within(self, name, secs):
        a = self.ages.get(name)
        return a is not None and a < secs


def breathe(t, phase=0.0, rate=1.6, amount=0.015):
    """(sx, sy) for a slow breath: taller and a touch narrower on the in-breath."""
    k = math.sin(t * rate * math.tau / 2 + phase) * amount
    return 1 - k * 0.5, 1 + k


def land(age, secs=0.35, amount=0.22):
    """(sx, sy): squash on landing that springs back; (1, 1) once over."""
    if age >= secs:
        return 1.0, 1.0
    return squash(age / secs, amount)


def recoil(age, secs=0.3, amount=0.14):
    """(sx, sy) for something that takes a hit from above: dips, then springs."""
    if age >= secs:
        return 1.0, 1.0
    f = age / secs
    k = amount * math.exp(-5 * f) * math.cos(f * 11)
    return 1 + k * 0.7, 1 - k


def wobble(age, secs=0.5, deg=8.0, rate=22.0):
    """An angle that shakes and settles: a thing that was hit."""
    if age >= secs:
        return 0.0
    f = age / secs
    return deg * (1 - f) ** 2 * math.sin(age * rate)


def pop_in(age, secs=0.3):
    """Scale 0 -> overshoot -> 1 for something that appears."""
    return ease_out_back(clamp01(age / secs)) if age < secs else 1.0


def fade_out(age, secs=0.2):
    """(scale, alpha) for something leaving: shrinks a little and fades."""
    f = clamp01(age / secs)
    return 1 - 0.3 * f, round(255 * (1 - f))
