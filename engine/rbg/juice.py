"""Game feel shared by every game: particles, screen shake, score pops,
hit-stop and flashes. The engine gives each round one FX as ctx.fx, ticks it
before Game.update and draws it after Game.draw, so a game only calls it:

    ctx.fx.burst(x, y, pal.amber)          # chunky pixel spray
    ctx.fx.pop("+10", x, y)                # score that punches in and floats up
    ctx.fx.shake(0.4)                      # trauma 0..1, adds up, eases out
    ctx.fx.hitstop(0.06)                   # freeze the game for a few frames
    ctx.fx.flash(pal.carmine, 0.2)         # whole-screen tint that fades
    g.text(score, ..., scale=ctx.fx.bump_scale("score"))   # HUD number that jumps

Everything is in lo units (320x180) and snapped to the lo pixel grid so it
matches the 8-bit look, but drawn on the hd layer so it sits above sprites.
"""
import math
import random
import pygame
from .palette import pal

MAX_PARTICLES = 600
MAX_SHAKE = 5.0           # lo pixels at full trauma


# ---- easing ----------------------------------------------------------------
def clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else t


def ease_out_cubic(t):
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_out_back(t, s=1.70158):
    t = clamp01(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def ease_out_elastic(t):
    t = clamp01(t)
    if t in (0.0, 1.0):
        return t
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1


def punch(t, amount=0.5):
    """1 + a quick overshoot that settles: for scale on a hit. t is 0..1."""
    t = clamp01(t)
    return 1 + amount * math.sin(t * math.pi) * (1 - t)


def squash(t, amount=0.3):
    """(sx, sy) for a landing squash that springs back. t is 0..1."""
    k = amount * math.exp(-6 * t) * math.cos(t * 14)
    return 1 + k, 1 - k


# ---- the pieces ------------------------------------------------------------
class Particle:
    __slots__ = ("x", "y", "vx", "vy", "g", "drag", "life", "age", "c0", "c1",
                 "size", "kind", "spin")

    def __init__(self, x, y, vx, vy, life, c0, c1=None, size=1.0, g=120.0,
                 drag=1.5, kind="px"):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.g, self.drag = g, drag
        self.life, self.age = life, 0.0
        self.c0, self.c1 = c0, c1 if c1 is not None else c0
        self.size, self.kind = size, kind
        self.spin = 0.0


class Pop:
    __slots__ = ("text", "x", "y", "color", "scale", "life", "age", "vy", "banner")

    def __init__(self, text, x, y, color, scale, life, vy, banner=False):
        self.text, self.x, self.y = text, x, y
        self.color, self.scale = color, scale
        self.life, self.age, self.vy = life, 0.0, vy
        self.banner = banner


class Ring:
    __slots__ = ("x", "y", "r0", "r1", "color", "life", "age", "width")

    def __init__(self, x, y, r0, r1, color, life, width):
        self.x, self.y, self.r0, self.r1 = x, y, r0, r1
        self.color, self.life, self.age, self.width = color, life, 0.0, width


class FX:
    def __init__(self, rng=None):
        self.rng = rng if rng is not None else random.Random()
        self.parts = []
        self.pops = []
        self.rings = []
        self.trauma = 0.0
        self.freeze = 0.0
        self._flash = None            # (color, life, age)
        self._bumps = {}              # name -> age
        self.t = 0.0
        self.combo_n = 0
        self.combo_t = 0.0
        self._veil = None
        self._puffs = {}

    # ---- what games call -------------------------------------------------
    def burst(self, x, y, color=None, n=14, speed=70.0, life=0.55, size=1.5,
              gravity=140.0, spread=math.tau, angle=-math.pi / 2, fade_to=None):
        """A spray of chunky pixels. angle/spread aim it (radians, 0 = right)."""
        color = pal.amber if color is None else color
        r = self.rng
        for _ in range(n):
            a = angle + (r.random() - 0.5) * spread
            v = speed * (0.35 + 0.65 * r.random())
            self._add(Particle(x, y, math.cos(a) * v, math.sin(a) * v,
                               life * (0.6 + 0.6 * r.random()), color,
                               fade_to if fade_to is not None else pal.dark(color, 0.5),
                               size * (1 + r.random()), gravity))

    def sparks(self, x, y, color=None, n=10, speed=120.0):
        """Fast short streaks: a clean cut or a hard hit."""
        color = pal.plaster if color is None else color
        r = self.rng
        for _ in range(n):
            a = r.random() * math.tau
            v = speed * (0.5 + 0.5 * r.random())
            self._add(Particle(x, y, math.cos(a) * v, math.sin(a) * v,
                               0.18 + 0.15 * r.random(), color, pal.amber, 1, 0, 4.0, "streak"))

    def dust(self, x, y, n=8, color=None, width=10):
        """A low puff for landings, steps and squats."""
        color = pal.concrete if color is None else color
        r = self.rng
        for _ in range(n):
            side = -1 if r.random() < 0.5 else 1
            self._add(Particle(x + side * r.random() * width / 2, y,
                               side * (15 + 30 * r.random()), -8 - 18 * r.random(),
                               0.35 + 0.3 * r.random(), pal.lite(color, 0.2), pal.dark(color, 0.2),
                               1.5 + r.random() * 1.5, -10, 3.0, "puff"))

    def confetti(self, x=160, y=-4, n=60, colors=None):
        """Celebration from above: records, bonuses, level ups."""
        colors = colors or (pal.amber, pal.carmine, pal.verdigris, pal.tram, pal.plaster)
        r = self.rng
        for _ in range(n):
            p = Particle(x + (r.random() - 0.5) * 300, y - r.random() * 30,
                         (r.random() - 0.5) * 60, 10 + 40 * r.random(),
                         2.0 + r.random() * 1.5, r.choice(colors), None, 1.5, 30, 0.8, "flake")
            p.spin = r.random() * math.tau
            self._add(p)

    def splash(self, x, y, color=None, n=16):
        """Water: drops up and out that fall back."""
        color = pal.lite(pal.tram, 0.3) if color is None else color
        self.burst(x, y, color, n, speed=90, life=0.7, gravity=260, spread=1.6,
                   fade_to=pal.plaster)
        self.ring(x, y, 2, 14, pal.plaster, 0.35, 1)

    def shards(self, x, y, color, n=8, speed=90.0):
        """Bigger tumbling bits: something chopped or broken."""
        r = self.rng
        for _ in range(n):
            a = -math.pi / 2 + (r.random() - 0.5) * 2.4
            v = speed * (0.5 + 0.5 * r.random())
            p = Particle(x, y, math.cos(a) * v, math.sin(a) * v, 0.8 + 0.4 * r.random(),
                         color, pal.dark(color, 0.4), 2 + r.random() * 2, 300, 0.6, "shard")
            p.spin = r.random() * math.tau
            self._add(p)

    def ring(self, x, y, r0=2, r1=18, color=None, life=0.3, width=1):
        """An expanding circle: a catch, a pickup, a beat."""
        self.rings.append(Ring(x, y, r0, r1, pal.plaster if color is None else color, life, width))

    def pop(self, text, x, y, color=None, scale=1.0, life=0.9, rise=26.0):
        """Text that punches in, floats up and fades: '+10', 'LIELISKI!'.
        Drawn with a dark ring around the letters so it reads over any backdrop."""
        self.pops.append(Pop(str(text), x, y, pal.amber if color is None else color,
                             scale, life, rise))
        if len(self.pops) > 24:
            self.pops.pop(0)

    def banner(self, text, color=None, scale=3.0, life=1.2, y=60):
        """A big centre call: 'KOMBO x5', 'ĀTRĀK!'. A new banner takes the place of
        one still showing at the same height: two big words on top of each other
        read as neither."""
        self.pops = [q for q in self.pops if not (q.banner and abs(q.y - y) < 12)]
        self.pop(text, 160, y, color if color is not None else pal.amber, scale, life, rise=6)
        self.pops[-1].banner = True

    def shake(self, amount=0.3):
        """Add trauma (0..1). The offset is trauma squared, so small hits stay small."""
        self.trauma = min(1.0, self.trauma + amount)

    def hitstop(self, secs=0.05):
        """Freeze the game for a moment so a hit lands. Effects keep moving."""
        self.freeze = max(self.freeze, min(0.2, secs))

    def flash(self, color=None, secs=0.15, alpha=150):
        self._flash = (pal.plaster if color is None else color, secs, 0.0, alpha)

    def bump(self, name="score"):
        """Mark a HUD item as just changed; bump_scale(name) then jumps."""
        self._bumps[name] = 0.0

    def bump_scale(self, name="score", base=1.0, amount=0.6, secs=0.25):
        age = self._bumps.get(name)
        if age is None or age >= secs:
            return base
        return base * punch(age / secs, amount)

    def combo(self, x=None, y=None, window=1.5):
        """Count a hit in a chain. Returns the chain length; hits more than
        `window` seconds apart start over."""
        self.combo_n = self.combo_n + 1 if self.combo_t > 0 else 1
        self.combo_t = window
        return self.combo_n

    def break_combo(self):
        n, self.combo_n, self.combo_t = self.combo_n, 0, 0.0
        return n

    # ---- the presets: one call, a whole reaction -------------------------
    def good(self, x, y, text=None, color=None):
        """A clean hit: sparks, ring, pop, a tiny freeze."""
        color = pal.amber if color is None else color
        self.sparks(x, y, pal.plaster, 8)
        self.burst(x, y, color, 10, 80)
        self.ring(x, y, 3, 16, color)
        if text:
            self.pop(text, x, y - 8, color)
        self.hitstop(0.035)
        self.bump("score")

    def bad(self, x=None, y=None, text=None):
        """A mistake: red flash, shake, a falling pop."""
        self.shake(0.45)
        self.flash(pal.carmine, 0.18, 110)
        if x is not None:
            self.burst(x, y, pal.carmine, 10, 50, gravity=200)
            if text:
                self.pop(text, x, y - 8, pal.carmine, rise=-10)

    def big(self, x, y, text=None, color=None):
        """A bonus or a boss beaten: everything at once."""
        color = pal.amber if color is None else color
        self.burst(x, y, color, 30, 130, life=0.9)
        self.sparks(x, y, pal.white, 16, 160)
        self.ring(x, y, 4, 40, color, 0.5, 2)
        self.ring(x, y, 2, 26, pal.plaster, 0.4, 1)
        self.shake(0.35)
        self.hitstop(0.08)
        self.flash(pal.plaster, 0.12, 90)
        if text:
            self.pop(text, x, y - 10, color, scale=2.0, life=1.3)
        self.bump("score")

    # ---- engine side -----------------------------------------------------
    @property
    def frozen(self):
        return self.freeze > 0

    def update(self, dt):
        self.t += dt
        self.freeze = max(0.0, self.freeze - dt)
        self.trauma = max(0.0, self.trauma - dt * 1.6)
        if self.combo_t > 0:
            self.combo_t -= dt
            if self.combo_t <= 0:
                self.combo_n = 0
        for k in list(self._bumps):
            self._bumps[k] += dt
            if self._bumps[k] > 2:
                del self._bumps[k]
        if self._flash:
            c, life, age, a = self._flash
            age += dt
            self._flash = (c, life, age, a) if age < life else None
        keep = []
        for p in self.parts:
            p.age += dt
            if p.age >= p.life:
                continue
            f = math.exp(-p.drag * dt)
            p.vx *= f
            p.vy = p.vy * f + p.g * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.spin += dt * 9
            keep.append(p)
        self.parts = keep
        for q in self.pops:
            q.age += dt
        self.pops = [q for q in self.pops if q.age < q.life]
        for r in self.rings:
            r.age += dt
        self.rings = [r for r in self.rings if r.age < r.life]

    def offset(self):
        if self.trauma <= 0:
            return 0.0, 0.0
        k = self.trauma * self.trauma * MAX_SHAKE
        t = self.t
        # two detuned sines per axis: smooth, not white-noise jitter
        return (k * (math.sin(t * 61.0) * 0.6 + math.sin(t * 97.3 + 1.7) * 0.4),
                k * (math.sin(t * 73.1 + 0.4) * 0.6 + math.sin(t * 113.9 + 2.9) * 0.4))

    def draw(self, g):
        dx, dy = self.offset()
        if dx or dy:
            g.nudge(dx, dy)
        s = g.scale
        hd = g.hd
        for r in self.rings:
            f = r.age / r.life
            rad = r.r0 + (r.r1 - r.r0) * ease_out_cubic(f)
            col = pal.mix(r.color, pal.balsam, f * 0.6)
            w = max(1, round(r.width * s * (1 - f * 0.5)))
            pygame.draw.circle(hd, col, (round(r.x) * s, round(r.y) * s), max(w, round(rad * s)), w)
        for p in self.parts:
            f = p.age / p.life
            col = pal.mix(p.c0, p.c1, f)
            if p.kind == "streak":
                x0, y0 = p.x - p.vx * 0.03, p.y - p.vy * 0.03
                pygame.draw.line(hd, col, (round(x0) * s, round(y0) * s), (round(p.x) * s, round(p.y) * s), s)
                continue
            size = p.size
            if p.kind == "puff":
                size *= 1 + f
            elif p.kind == "flake":
                size *= abs(math.cos(p.spin)) * 0.8 + 0.2
            else:
                size *= 1 - f * 0.6
            w = max(1, round(size)) * s
            h = w
            if p.kind == "flake":
                w = s * max(1, round(p.size))
            elif p.kind == "shard":
                h = max(s, round(w * (0.4 + 0.6 * abs(math.sin(p.spin)))))
            px, py = round(p.x - size / 2) * s, round(p.y - size / 2) * s
            if p.kind == "puff":
                surf = self._puffs.get((w, h))
                if surf is None:
                    surf = self._puffs[(w, h)] = pygame.Surface((w, h))
                surf.fill(col)
                surf.set_alpha(round(200 * (1 - f)))
                hd.blit(surf, (px, py))
            else:
                hd.fill(col, (px, py, w, h))
        for q in self.pops:
            f = q.age / q.life
            sc = q.scale * (ease_out_back(min(1.0, q.age / 0.16)) if q.age < 0.16 else 1.0)
            y = q.y - q.vy * ease_out_cubic(f)
            if sc <= 0.05:
                continue
            # fade by see-through, not by mixing the colour: one cached picture of the
            # word serves its whole life (a mixed colour was a new picture every frame)
            alpha = 255 if f < 0.7 else round(255 - 150 * (f - 0.7) / 0.3)
            # blink out over the last fifth, the 8-bit way
            if f > 0.8 and int(q.age * 30) % 2:
                continue
            g.text(q.text, q.x, y - 3 * sc, q.color, scale=sc, align="center",
                   outline=pal.balsam, layer="hd", alpha=alpha)
        if self._flash:
            c, life, age, a = self._flash
            alpha = round(a * (1 - age / life))
            if alpha > 0:
                # tint the 320x180 world layer, not the full-resolution one:
                # the same flash for a hundredth of the pixels (sprites stay
                # crisp on top, which reads well). Kept cheap for the camera.
                if self._veil is None or self._veil[0] != c:
                    v = pygame.Surface(g.lo.get_size())
                    v.fill(c)
                    self._veil = (c, v)
                v = self._veil[1]
                v.set_alpha(min(255, round(alpha * 1.3)))
                g.lo.blit(v, (0, 0))

    def _add(self, p):
        if len(self.parts) >= MAX_PARTICLES:
            self.parts.pop(0)
        self.parts.append(p)
