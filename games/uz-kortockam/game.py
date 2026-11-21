"""Uz kortočkām: hold the squat by the Central Market and crack sunflower seeds.

This file is the only one that knows the engine. The rules live in rules.py.
The longer the squat is held, the stranger the market gets (rules.Round.stage).
"""
import math
import random

import pygame

from rbg import Game, Result
from rbg.juice import clamp01, ease_out_back, punch

from . import rules
from .rules import Round

GROUND = 150          # lo y of the pavement line the player squats on
PX = 160              # lo x of the player
BAG_X = 204           # the paper cone of seeds
PILE_X = 106          # the pile of shells
RANK_KEYS = [k for _, k in rules.RANKS]
WALK_FEET = 134       # passers-by walk along the far pavement, in front of the pavilions
ROOSTS = ((116, 108), (126, 108), (198, 108), (276, 108), (284, 108), (58, 42))   # ledges pigeons sit on
NEON = "PIENS"        # the sign on the middle pavilion: the dairy hall


NIGHT_SHOW = 3.0      # seconds the closing-time call stays up


def lerp(a, b, t):
    return a + (b - a) * t


class UzKortockam(Game):

    # ------------------------------------------------------------ round ----
    def start(self, ctx):
        self.ctx = ctx
        self.round = Round(ctx.seed)
        self.round.rng = ctx.rng
        self.clock = 0.0             # runs always, for idle animation
        self.depth = 0.0
        self.lean = 0.0
        self.banner = ("say.GATAVS", 1e9, ctx.pal.plaster)
        self.hand = 0.0              # seconds left of the hand-to-mouth pose
        self.wave = 0.0              # seconds left of the wave pose
        self.end_wait = None
        self.bits = []               # flying shells and peeled stripes
        self.tram_high = False
        self.last_event = None
        self.held_mark = 0           # whole tens of seconds held, for the milestone call
        self.was_down = False        # under the line last frame, for the squat puff
        # the street goes on around you: own random stream, so seeded rounds stay the same
        self.life_rng = random.Random(f"kortockas-life-{ctx.seed}")
        self.walkers = []
        self.next_walker = 1.0
        self.roost = [dict(spot=i, x=float(ROOSTS[i][0]), y=float(ROOSTS[i][1]), fly=0.0, ph=i * 1.3,
                           flip=i % 2 == 0) for i in (0, 2, 3, 5)]
        self.neon_off = 0.0          # seconds the sign stays dark
        self.neon_dead = -1          # a letter that buzzes out on its own
        self.windows = {}            # panel-block windows switched from the drawn pattern: (row, col) -> lit
        self.window_t = 3.0
        # body language: drawing only, own random stream
        self.anim_rng = random.Random(f"kortockas-anim-{ctx.seed}")
        self.blink, self.next_blink = 0.0, 2.0
        self.look, self.look_to, self.next_look = 0.0, 0.0, 3.0
        self.chew = 0.0              # seconds left chewing a seed
        self.grin = 0.0              # seconds left grinning at a success
        self.flinch = 0.0            # seconds left of the flinch when a stripe goes
        self.tire = 0.0              # seconds held without a rest: the legs start to shake
        self.sweat = []              # drops off the brow: [x, y, vy, age]
        self.nod = 0.0               # seconds left of the babushka's nod
        self.bab_ok = False
        self.flee = []               # bag pigeons leaving: dict(x, y, flip, vx, age)
        self.copy_t = 0.0            # how long the copycat has been there
        self.flag_t = -1.0           # how long the flag has stood on the pile
        self.night_t = 9.0           # seconds since the market last closed and the night market opened
        self.night_bonus = 0

    def _tell_flow(self, hits=0, misses=0):
        """Tell the engine's dial how the player is doing. Three misses in a row
        and the engine shows the move again in a corner box."""
        flow = getattr(self.ctx, "flow", None)
        if flow is None:
            return
        for _ in range(hits):
            flow.hit()
        for _ in range(misses):
            flow.miss()

    def update(self, dt, inp):
        r = self.round
        self.clock += dt
        self.depth = max(0.0, min(1.0, inp.level("TUPIENS")))
        self.lean = max(-1.0, min(1.0, inp.value("SVERIES")))
        events = set()
        if inp.fired("SEKLINA"):
            events.add("SEKLINA")
            self.hand = 0.22
        if inp.fired("VICINI") or inp.down("VICINI"):
            events.add("VICINI")
            self.wave = 0.6
        self.hand = max(0.0, self.hand - dt)
        self.wave = max(0.0, self.wave - dt)
        self._move_bits(dt)
        self._street(dt)
        self._body(dt)

        if self.end_wait is not None:            # a beat on KĀJAS PADEVĀS
            self.end_wait -= dt
            if self.end_wait <= 0:
                res = r.result()
                return Result(res["score"],
                              detail={"seeds": res["seeds"], "seconds": res["seconds"]},
                              title=self.ctx.t("rank." + res["rank"]))
            return None

        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        seeds_before = r.seeds
        was_excused = r.excused > 0
        r.update(dt, self.depth, self.lean, events)
        self._react(events, seeds_before)

        old = self.last_event
        if old is not None and old is not r.event and old["kind"] == "BALOZI":
            self._pigeons_leave(old)
        if r.event is not None and r.event is not self.last_event:
            # A new event has begun. Later on, some trams take the high road.
            self.tram_high = r.stage == 3 and self.ctx.rng.random() < 0.5
        self.last_event = r.event

        for key in r.messages:
            self._say(key)
        if was_excused and r.excused == 0 and r.event is None and self.depth < rules.LINE:
            self._banner("say.ATPAKAL", 1.2, self.ctx.pal.amber)
        if r.over:
            self.end_wait = 2.2
        return None

    # ------------------------------------------------------- game feel ----
    def _react(self, events, seeds_before):
        """Sound and effects for what the rules did this frame."""
        r, ctx, fx, pal = self.round, self.ctx, self.ctx.fx, self.ctx.pal
        mx, my = PX + 2, GROUND - self._hip_height() - 26        # the mouth
        down = self.depth >= rules.LINE
        if down and not self.was_down and not r.over:            # dropped under the line
            fx.dust(PX, GROUND + 4, n=6, width=18)
            if "AIZIET" in r.messages:
                ctx.sound("go", 0.6)
            else:
                ctx.sound("step", 0.35)
        self.was_down = down

        self._tell_flow(hits=r.sounds.count("KRAKS"), misses=r.sounds.count("SVITRA"))
        if "KRAKS" in r.sounds:                                  # a seed cracked
            self.chew = 0.5
            n = fx.combo(window=1.2)
            ctx.sound("crunch", 0.7)
            ctx.combo_sound(n, 0.45)
            self._spit_shell()
            fx.burst(mx - 3, my, pal.balsam, n=4, speed=45, life=0.35, size=1, gravity=220,
                     angle=math.pi * 1.15, spread=1.0, fade_to=pal.concrete)
            fx.burst(mx - 3, my, pal.plaster, n=3, speed=35, life=0.3, size=1, gravity=180,
                     angle=math.pi * 1.15, spread=1.2)
            fx.pop("+1", mx + 16, my - 12, pal.amber, scale=1.0 + min(n, 10) * 0.05, life=0.7, rise=18)
            if n >= 3 and n % 5 == 0:
                fx.pop(f"X{n}", mx + 34, my - 20, pal.amber, scale=1.6, life=0.9)
                fx.ring(mx, my, 3, 16, pal.amber, 0.3)
            fx.bump("score")
        if "DAVANA" in r.sounds:                                 # the crowd tossed seeds in
            ctx.sound("coin", 0.8)
            fx.good(BAG_X, GROUND - 14, f"+{rules.CHEER_SEEDS}", pal.amber)
        if "SVITRA" in r.sounds:                                 # a stripe peels off
            ctx.sound("miss")
            ctx.sound("hurt", 0.6)
            fx.break_combo()
            self.flinch, self.grin, self.chew = 0.45, 0.0, 0.0
            fx.bad(PX - 12, GROUND - 26)
            fx.hitstop(0.08)
            self._peel_stripe()
            fx.bump("stripes")
        if "SPARNI" in r.sounds:                                 # the pigeons are shooed off
            ctx.sound("whoosh", 0.7)
            ctx.sound("jump", 0.4)
            fx.burst(BAG_X, GROUND - 4, pal.concrete, n=14, speed=90, life=0.8, size=1,
                     gravity=40, spread=2.2, fade_to=pal.plaster)
            fx.dust(BAG_X, GROUND + 6, n=6, width=24)
        if "KNABIS" in r.sounds:                                 # a pigeon pecks one away
            ctx.sound("tick", 0.6)
            ctx.sound("hit", 0.35)
            fx.burst(BAG_X, GROUND - 6, pal.amber, n=3, speed=30, life=0.4, size=1, gravity=200)
            fx.pop("-1", BAG_X, GROUND - 16, pal.carmine, rise=-8, life=0.6)
            fx.bump("score")
        if r.seeds >= seeds_before + rules.BABUSHKA_BONUS:       # the babushka's gift
            ctx.sound("coin")
            ctx.sound("chime", 0.5)
            fx.good(BAG_X, GROUND - 14, f"+{rules.BABUSHKA_BONUS}", pal.amber)
        elif "PROM" in r.messages and r.seeds > seeds_before:    # a paying pigeon's coin
            ctx.sound("coin", 0.7)
            fx.pop("+1", BAG_X + 18, GROUND - 14, pal.amber)
            fx.bump("score")
        if any(m in r.messages for m in ("NOTUREJIES", "PIEKLAJIGI", "PROM", "PUBLIKA")):
            self.grin = 0.7
        if "NOTUREJIES" in r.messages:                           # the tram went by
            ctx.sound("power", 0.5)
            fx.ring(PX, GROUND - 30, 4, 30, pal.verdigris, 0.4, 2)
            fx.burst(PX, GROUND - 30, pal.verdigris, n=10, speed=70, life=0.6)
        if "VICINI" in events and "SPARNI" not in r.sounds and not r.over:
            ctx.sound("swish", 0.25)

        mark = int(r.t // 10)                                    # every 10 s held
        if mark > self.held_mark and not r.over and "SLEDZAS" in r.messages:
            self.held_mark = mark                                # closing time has the screen to itself
        if mark > self.held_mark and not r.over:
            self.held_mark = mark
            ctx.sound("chime", 0.7)
            fx.banner(ctx.t("say.HELD", s=mark * 10), pal.amber, scale=2.0, life=1.3, y=56)
            fx.ring(PX, GROUND - 18, 6, 44, pal.amber, 0.5, 2)
            fx.bump("time")
            if mark % 3 == 0:
                fx.confetti(n=30)

        if r.over and self.end_wait is None:                     # KĀJAS PADEVĀS
            ctx.sound("lose")
            fx.shake(0.4)
            fx.dust(PX, GROUND + 4, n=14, width=30)

    # ----------------------------------------------------- body language --
    def _body(self, dt):
        """Blinks, glances, chewing, tired legs and the babushka's nod. Drawing only."""
        k, r = self.anim_rng, self.round
        self.blink = max(0.0, self.blink - dt)
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink = 0.12
            self.next_blink = k.uniform(1.8, 4.5) if k.random() < 0.85 else 0.22
        self.next_look -= dt
        if self.next_look <= 0:                    # a glance round the market now and then
            self.look_to = k.choice((-1.0, 0.0, 0.0, 1.0))
            self.next_look = k.uniform(2.0, 5.0)
        ev = r.event
        want = ev["side"] * (1 if ev["state"] == "WARN" or ev["kind"] != "VECMAMINA" else 0.5) \
            if ev and ev["kind"] in ("TRAMVAJS", "VECMAMINA") else (0.8 if ev else self.look_to)
        self.look += (want - self.look) * min(1.0, dt * 8)
        for name in ("chew", "grin", "flinch", "nod"):
            setattr(self, name, max(0.0, getattr(self, name) - dt))
        if r.phase == "SPELE" and self.depth >= rules.LINE and r.excused == 0:
            self.tire += dt
        else:
            self.tire = max(0.0, self.tire - dt * 4)
        if self._shake_amp() > 0.55 and k.random() < dt * 1.2 and not r.over:
            hx = PX + math.sin(self.lean * 0.42) * 30
            self.sweat.append([hx + k.choice((-6, 6)), GROUND - self._hip_height() - 32, -10.0, 0.0])
        for d in self.sweat:
            d[3] += dt
            d[2] += 160 * dt
            d[1] += d[2] * dt
        self.sweat = [d for d in self.sweat if d[3] < 0.6]
        ok = bool(ev and ev["kind"] == "VECMAMINA" and ev["ok"])
        if ok and not self.bab_ok:
            self.nod = 0.9                          # she nods to a polite young man
        self.bab_ok = ok
        if r.stage >= 2 or r.over:
            self.copy_t += dt
        for f in self.flee:
            f["age"] += dt
            f["x"] += f["vx"] * dt
            f["y"] -= (50 + 60 * f["age"]) * dt
        self.flee = [f for f in self.flee if f["age"] < 1.2]
        self.night_t += dt
        if self.flag_t >= 0:
            self.flag_t += dt

    def _shake_amp(self):
        """0..1: how much the legs shake after a long squat without a rest."""
        return clamp01((self.tire - 10.0) / 30.0)

    def _pigeons_leave(self, ev):
        k = self.anim_rng
        for x, y, flip in self._pigeon_spots(ev):
            self.flee.append(dict(x=x, y=y, flip=flip, vx=(1 if x >= BAG_X else -1) * k.uniform(50, 90),
                                  age=k.uniform(0.0, 0.08)))

    # --------------------------------------------------------- messages ----
    def _banner(self, key, seconds, color):
        self.banner = (key, seconds, color)

    def _say(self, key):
        pal = self.ctx.pal
        r = self.round
        if key == "TRAMVAJS":
            key = "TRAMVAJS_R" if r.event["side"] > 0 else "TRAMVAJS_L"
            self.ctx.sound("blip")
            return self._banner("say." + key, 4.0, pal.amber)
        if key == "BALOZI":
            if r.stage == 3:
                key = "BALOZI_MAKSA"
            return self._banner("say." + key, 6.0, pal.amber)
        if key == "VECMAMINA":
            return self._banner("say." + key, 5.0, pal.amber)
        good = key in ("AIZIET", "NOTUREJIES", "PIEKLAJIGI", "PROM", "PUBLIKA", "SLEDZAS")
        last = ("KAJAS_PADEVAS", "SLEDZAS")
        long = 2.2 if key in last else 1.3
        if key == "SLEDZAS":
            return self._night_opens()
        if key in last or self.banner[0] != "say.KAJAS_PADEVAS":      # closing time is not the end any more
            self._banner("say." + key, long, pal.verdigris if good else pal.carmine)

    def _night_opens(self):
        """Closing time with the player still down: the shutters come down, the stripes
        are paid for, and the night market lights up for the next stretch."""
        r, ctx, fx, pal = self.round, self.ctx, self.ctx.fx, self.ctx.pal
        self.night_t = 0.0
        self.night_bonus = rules.CLOSING_BONUS * r.stripes
        if self.banner[0] != "say.KAJAS_PADEVAS":
            self.banner = (self.banner[0], 0, self.banner[2])    # the big two-line call takes over
        ctx.sound("fanfare")
        ctx.sound("coin", 0.8)
        fx.confetti(n=50)
        fx.flash(pal.amber, 0.25, 70)
        fx.shake(0.2)
        fx.ring(PX, GROUND - 30, 6, 60, pal.amber, 0.6, 2)
        fx.pop(f"+{self.night_bonus}", 288, 26, pal.amber, scale=1.6, life=1.6, rise=10)
        fx.bump("score")
        fx.bump("stripes")
        self.grin = 1.5
        for row in range(6):                                     # night: most of the block is home
            for col in range(5):
                self.windows[(row, col)] = (row * 3 + col * 2 + r.closings) % 5 != 0

    # -------------------------------------------------------- particles ----
    def _spit_shell(self):
        rng = self.ctx.fx.rng
        hx, hy = PX + 2, GROUND - self._hip_height() - 26
        for _ in range(2):
            self.bits.append({"img": "shell.png", "x": hx, "y": hy, "vx": rng.uniform(-70, -25),
                              "vy": rng.uniform(-60, -20), "g": 260, "a": rng.uniform(0, 360),
                              "spin": rng.uniform(-500, 500), "life": 1.2, "floor": GROUND + 4})

    def _peel_stripe(self):
        rng = self.ctx.fx.rng
        self.bits.append({"img": None, "x": PX - 12, "y": GROUND - 26, "vx": rng.uniform(-25, 25),
                          "vy": -34, "g": 12, "a": 20, "spin": 220, "life": 2.0, "floor": 999})

    def _move_bits(self, dt):
        for b in self.bits:
            b["life"] -= dt
            b["vy"] += b["g"] * dt
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            b["a"] += b["spin"] * dt
            if b["y"] > b["floor"]:
                b["y"], b["vx"], b["vy"], b["spin"] = b["floor"], 0, 0, 0
        self.bits = [b for b in self.bits if b["life"] > 0]

    # ------------------------------------------------------ street life ----
    def _street(self, dt):
        """People, pigeons, the sign and the windows: none of it touches the round."""
        k, r = self.life_rng, self.round
        self.next_walker -= dt
        if self.next_walker <= 0 and len(self.walkers) < 3:
            d = k.choice((-1, 1))
            self.walkers.append(dict(x=-8.0 if d > 0 else 328.0, d=d, v=k.uniform(9, 18), ph=k.random(),
                                     coat=k.choice(("carmine", "brick", "concrete", "tram", "amber", "verdigris")),
                                     hat=k.choice(("cap", "scarf", "fur", "bare")), bag=k.random() < 0.5,
                                     tall=k.randint(0, 3)))
            self.next_walker = k.uniform(3.0, 8.0)
        for w in self.walkers:
            w["x"] += w["d"] * w["v"] * dt
        self.walkers = [w for w in self.walkers if -12 <= w["x"] <= 332]
        # pigeons on the ledges: a tram coming scares them all off, then they drift back
        ev = r.event
        scared = ev is not None and ev["kind"] == "TRAMVAJS"
        taken = {p["spot"] for p in self.roost}
        for p in self.roost:
            if scared and p["fly"] == 0.0:
                p["fly"] = 0.001
            if p["fly"] > 0:
                p["fly"] += dt
                p["x"] += (60 if p["flip"] else -60) * dt
                p["y"] -= 40 * dt
                if p["fly"] > 2.5 and not scared:              # land somewhere free
                    free = [i for i in range(len(ROOSTS)) if i not in taken] or [p["spot"]]
                    p["spot"] = k.choice(free)
                    taken.add(p["spot"])
                    p["x"], p["y"] = ROOSTS[p["spot"]]
                    p["fly"] = 0.0
            elif k.random() < dt * 0.15:                       # turn round now and then
                p["flip"] = not p["flip"]
        # the neon buzzes: mostly on, now and then it stutters out
        self.neon_off = max(0.0, self.neon_off - dt)
        if self.neon_off == 0.0 and k.random() < dt * 0.25:
            self.neon_off = k.choice((0.06, 0.12, 0.25, 0.6))
        if k.random() < dt * 0.08:
            self.neon_dead = k.randrange(len(NEON)) if self.neon_dead < 0 else -1
        # someone in the block switches a light on or off
        self.window_t -= dt
        if self.window_t <= 0:
            self.window_t = k.uniform(2.0, 6.0)
            key = (k.randrange(6), k.randrange(5))
            self.windows[key] = not self.windows.get(key, (key[0] * 5 + key[1] * 3 + key[0] * key[1]) % 4 == 0)

    def _walker(self, lo, pal, w):
        """A passer-by on the far pavement, faded into the dusk."""
        back = pal.dark(pal.daugava, 0.1)
        haze = lambda c: pal.mix(c, back, 0.5)
        x, d = int(w["x"]), w["d"]
        step = int((self.clock * w["v"] * 0.3 + w["ph"]) * 2) % 2
        top = WALK_FEET - 19 - w["tall"]
        coat, ink = haze(getattr(pal, w["coat"])), haze(pal.balsam)
        lo.fill(ink, (x - 2 + step * 2, WALK_FEET - 5, 1, 5))       # legs, one stepping out
        lo.fill(ink, (x + 1 - step * 2, WALK_FEET - 5, 1, 5))
        lo.fill(coat, (x - 3, top + 5 + step, 7, 10))               # coat
        lo.fill(haze((226, 184, 156)), (x - 2, top + step, 5, 5))   # face
        lo.fill(ink, (x + (1 if d > 0 else -1), top + 2 + step, 1, 1))
        hat = w["hat"]
        if hat == "cap":
            lo.fill(ink, (x - 2, top - 1 + step, 5, 2))
            lo.fill(ink, (x + 2 * d, top + step, 2, 1))
        elif hat == "scarf":
            lo.fill(haze(pal.carmine), (x - 3, top - 1 + step, 7, 3))
        elif hat == "fur":
            lo.fill(haze(pal.dark(pal.brick, 0.4)), (x - 3, top - 2 + step, 7, 3))
        if w["bag"]:
            lo.fill(haze(pal.plaster), (x + 4 * d - (1 if d < 0 else 0), top + 10 + step, 2, 4))

    # ============================================================ draw ====
    def _crowd_hint(self, g, ready, clock):
        """Tell the people standing behind the player that they can join in."""
        if getattr(self, "watchers", 0) and ready and int(clock * 2) % 4:
            g.text(self.ctx.t("crowd.hint"), 160, 168, self.ctx.pal.plaster, align="center",
                   shadow=self.ctx.pal.balsam, layer="hd")

    def draw(self, g):
        r = self.round
        pal = g.pal
        ev = r.event
        if ev and ev["kind"] == "TRAMVAJS" and ev["state"] == "LIVE" and not self.tram_high:
            g.shake(0, int(math.sin(self.clock * 60) * 1.5))

        self._backdrop(g)
        self._roost_pigeons(g)
        if ev and ev["kind"] == "TRAMVAJS":
            self._tram(g, ev)
        self._pile(g)

        if ev and ev["kind"] == "VECMAMINA":
            self._babushka(g, ev, back=True)       # only the wardrobe goes behind you
        g.sprite(self.ctx.image("tuta.png"), BAG_X, GROUND + 5, anchor="midbottom")
        if r.stage >= 2 or r.over:
            self._copycat(g)
        self._player(g)
        self._sweat(g)
        if ev and ev["kind"] == "BALOZI":
            self._pigeons(g, ev)
        self._fleeing(g)
        if ev and ev["kind"] == "VECMAMINA":
            self._babushka(g, ev)
        self._bits(g)
        self._hud(g)
        self._crowd_hint(g, r.cheer_ready, self.clock)

    # ---------------------------------------------------------- backdrop --
    def _backdrop(self, g):
        lo, pal = g.lo, g.pal
        late = self.round.stage == 3
        night = self.round.closings > 0
        lo.fill(pal.dark(pal.daugava, 0.45) if night else pal.dark(pal.daugava, 0.25) if late else pal.daugava)
        clouds = self.ctx.image("makoni.png")       # dusk clouds cut out of a photographed sky
        clouds.set_alpha(150)
        cw = clouds.get_width()
        off = -int(self.clock * 1.8) % cw
        lo.blit(clouds, (off - cw, 14))
        lo.blit(clouds, (off, 14))
        if late:                                   # the sky gives up too
            for i in range(14):
                x = (i * 53 + int(self.clock * 6)) % 320
                y = 6 + (i * 37) % 60
                lo.set_at((x, y), pal.plaster)
                if i % 4 == 0:
                    g.sprite(self.ctx.image("seed.png"), x, y + 8, h=5, angle=(self.clock * 40 + i * 50) % 360,
                             alpha=170)
        # a panel block on the left and the arched market pavilions: digitized photographs
        lo.blit(self._block(), (0, 42))
        pygame.draw.line(lo, pal.dark(pal.plaster, 0.25), (0, 42), (75, 42))
        lo.blit(self.ctx.image("paviljoni.png"), (0, 51))
        for x0 in (84, 164, 244):
            pygame.draw.rect(lo, pal.balsam, (x0 + 7, 107, 66, 7))
            pygame.draw.rect(lo, pal.carmine, (x0 + 8, 108, 64, 5))
            pygame.draw.rect(lo, pal.balsam, (x0 + 30, 114, 20, 20))
        self._neon(g, 204, 55)
        self._stalls(g)
        for w in self.walkers:
            self._walker(lo, pal, w)
        # street: cobbles with the rails in them, from a photograph
        lo.blit(self.ctx.image("iela.png"), (0, 134))
        pygame.draw.line(lo, pal.dark(pal.concrete, 0.35), (0, 144), (320, 144))     # the kerb of the stop

    def _stalls(self, g):
        """Closing time: each stall's shutter rattles down, then the night market's
        bulbs come on under the awnings and stay, twinkling."""
        if self.round.closings <= 0:
            return
        lo, pal, t = g.lo, g.pal, self.night_t
        down = clamp01(t / 0.35) if t < 1.3 else clamp01(1 - (t - 1.3) / 0.5)
        for x0 in (84, 164, 244):
            if down > 0:                                         # the corrugated shutter
                h = round(20 * down)
                pygame.draw.rect(lo, pal.concrete, (x0 + 30, 114, 20, h))
                for y in range(114 + 2, 114 + h, 3):
                    pygame.draw.line(lo, pal.dark(pal.concrete, 0.3), (x0 + 30, y), (x0 + 49, y))
            if t < 1.3:
                continue
            for i in range(9):                                   # the string of bulbs, sagging
                bx = x0 + 9 + i * 8
                by = 114 + round(3 * math.sin(i / 8 * math.pi))
                on = (i + int(self.clock * 3) + x0) % 7 != 0 and t > 1.3 + i * 0.06
                col = (pal.amber, pal.lite(pal.carmine, 0.3), pal.plaster)[(i + x0 // 80) % 3]
                lo.fill(col if on else pal.dark(col, 0.6), (bx, by, 2, 2))

    def _block(self):
        """The panel block, with the flats whose lights are on copied in from the lit photograph.
        Rebuilt only when a light changes."""
        lit = tuple(self.windows.get((row, col), (row * 5 + col * 3 + row * col) % 4 == 0)
                    for row in range(6) for col in range(5))
        if getattr(self, "_block_key", None) != lit:
            surf = self.ctx.image("bloks.png").copy()
            on = self.ctx.image("bloks_lit.png")
            w, h = surf.get_width() / 5, surf.get_height() / 6
            for i, l in enumerate(lit):
                if l:
                    row, col = divmod(i, 5)
                    r = pygame.Rect(round(col * w), round(row * h), round((col + 1) * w) - round(col * w),
                                    round((row + 1) * h) - round(row * h))
                    surf.blit(on, r, r)
            self._block_key, self._block_surf = lit, surf
        return self._block_surf

    def _neon(self, g, cx, y):
        """PIENS in red neon on the dairy hall's dome, buzzing. y is the top of the letters."""
        lo, pal = g.lo, g.pal
        w = g.text_width(NEON)
        x = cx - w / 2
        pygame.draw.rect(lo, pal.balsam, (int(x) - 3, y - 2, int(w) + 5, 11))
        on = pal.lite(pal.carmine, 0.3)
        for i, ch in enumerate(NEON):
            lit = self.neon_off == 0.0 and i != self.neon_dead
            g.text(ch, x + i * g.text_width("A"), y - 3, on if lit else pal.dark(pal.carmine, 0.3))

    def _roost_pigeons(self, g):
        img = self.ctx.image("pigeon.png")
        for p in self.roost:
            if p["fly"] > 0:
                if p["x"] < -10 or p["x"] > 330 or p["y"] < -10:
                    continue
                flap = math.sin(p["fly"] * 30) * 20
                g.sprite(img, p["x"], p["y"], h=6, anchor="midbottom", flip=p["flip"], angle=flap)
            else:
                peck = math.sin(self.clock * 2.3 + p["ph"]) > 0.75
                g.sprite(img, p["x"], p["y"], h=6, anchor="midbottom", flip=p["flip"],
                         angle=(-25 if p["flip"] else 25) if peck else 0)

    def _tram(self, g, ev):
        lo, pal = g.lo, g.pal
        w = 150
        if ev["state"] == "WARN":
            # an arrow showing which way to lean
            if int(self.clock * 6) % 2 == 0:
                s = ev["side"]
                cx = 160 + s * 60
                pygame.draw.polygon(lo, pal.amber, [(cx - s * 8, 54), (cx + s * 8, 64), (cx - s * 8, 74)])
            return
        p = ev["t"] / rules.WINDOW["TRAMVAJS"]
        s = ev["side"]
        x = int(lerp(-w - 10, 330, p)) if s > 0 else int(lerp(330, -w - 10, p))
        y = 14 + int(math.sin(self.clock * 4) * 4) if self.tram_high else 98
        lo.blit(self._tram_image(s < 0), (x, y - 2))     # a photographed tram, repainted
        if not self.tram_high:
            pygame.draw.line(lo, pal.balsam, (x + w // 2 - 8, y - 1), (x + w // 2, y - 12))
            pygame.draw.line(lo, pal.balsam, (x + w // 2 + 8, y - 1), (x + w // 2, y - 12))
            pygame.draw.line(lo, pal.balsam, (0, y - 12), (320, y - 12))
        if ev["stage"] == 3:                       # the driver is a cat now
            front = x + w - 14 if s > 0 else x + 14
            g.sprite(self.ctx.image("cat.png"), front, y + 9, h=12, flip=s < 0)
        if self.tram_high:                         # little wings, obviously
            for dx in (30, w - 30):
                up = int(math.sin(self.clock * 18) * 6)
                pygame.draw.polygon(lo, pal.plaster, [(x + dx - 8, y), (x + dx + 8, y), (x + dx, y - 10 - up)])

    def _tram_image(self, flip):
        if not hasattr(self, "_trams"):
            img = self.ctx.image("tramvajs.png")
            self._trams = (img, pygame.transform.flip(img, True, False))
        return self._trams[1 if flip else 0]

    def _pile(self, g):
        """The shell pile grows with every seed and ends up taller than the market."""
        lo, pal = g.lo, g.pal
        n = self.round.seeds
        if n <= 0:
            return
        h = min(128.0, 3.0 + n * 1.25)
        half = 8 + h * 0.34
        base = GROUND + 8
        pts = [(PILE_X - half, base), (PILE_X - half * 0.45, base - h * 0.72), (PILE_X, base - h),
               (PILE_X + half * 0.5, base - h * 0.66), (PILE_X + half, base)]
        pygame.draw.polygon(lo, pal.balsam, [(x, y - 1) for x, y in pts])
        pygame.draw.polygon(lo, pal.dark(pal.plaster, 0.2), pts)
        for i in range(int(h * 1.6)):              # speckles, fixed per position
            fy = ((i * 37) % 100) / 100.0
            fx = (((i * 61) % 100) / 100.0 - 0.5) * 2 * (1 - fy) * 0.8
            col = pal.plaster if i % 3 else pal.concrete
            lo.set_at((int(PILE_X + fx * half), int(base - 1 - fy * h * 0.92)), col)
        if h > 88:                                 # higher than the pavilions: plant the flag
            if self.flag_t < 0:
                self.flag_t = 0.0
            fl = self.ctx.image("flag.png")
            k = ease_out_back(self.flag_t / 0.4)
            g.sprite(fl, PILE_X + 3, base - h + 1, h=max(1.0, fl.get_height() / 4 * k), anchor="midbottom",
                     angle=math.sin(self.clock * 3) * 3)

    # ------------------------------------------------------------ people --
    def _hip_height(self):
        return lerp(31.0, 9.0, self.depth)

    def _player(self, g):
        """Drawn straight onto the hd layer so the squat follows the real depth."""
        pal, s = g.pal, g.scale
        hd = g.hd
        suit, skin, out = pal.daugava, (236, 200, 170), pal.balsam
        stripes = self.round.stripes
        hip_h = self._hip_height()
        lean = self.lean * 0.42                    # radians
        amp = self._shake_amp()
        wob = (math.sin(self.clock * 19) * 0.7 + math.sin(self.clock * 31) * 0.35) * amp
        hip_h += wob                               # tired legs tremble
        breath = math.sin(self.clock * 2.6) * 0.45 * (1 + amp)    # and he breathes harder
        jolt = math.sin(self.flinch * 40) * 2.2 * (self.flinch / 0.45)
        if self.round.over:
            hip_h, lean, breath, jolt = 3.0, 0.0, 0.0, 0.0     # sat down on the pavement

        def P(x, y):
            return (int(x * s), int(y * s))

        def limb(a, b, w, col=suit, striped=True):
            pygame.draw.line(hd, out, P(*a), P(*b), int((w + 1.0) * s))
            pygame.draw.circle(hd, out, P(*a), int((w + 1.0) * s / 2))
            pygame.draw.circle(hd, out, P(*b), int((w + 1.0) * s / 2))
            pygame.draw.line(hd, col, P(*a), P(*b), int(w * s))
            pygame.draw.circle(hd, col, P(*a), int(w * s / 2))
            pygame.draw.circle(hd, col, P(*b), int(w * s / 2))
            if striped and stripes > 0:
                dx, dy = b[0] - a[0], b[1] - a[1]
                ln = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / ln, dx / ln
                for i in range(stripes):
                    o = (i - (stripes - 1) / 2) * 1.05
                    pygame.draw.line(hd, pal.plaster, P(a[0] + nx * o, a[1] + ny * o),
                                     P(b[0] + nx * o, b[1] + ny * o), max(1, int(0.4 * s)))

        def knee(hip, foot, side):
            L = 16.5
            dx, dy = foot[0] - hip[0], foot[1] - hip[1]
            d = min(math.hypot(dx, dy), 2 * L - 0.01)
            mx, my = hip[0] + dx / 2, hip[1] + dy / 2
            off = math.sqrt(max(0.0, L * L - d * d / 4))
            return (mx + side * off, my - off * 0.12)

        hip = (PX + math.sin(lean) * 4 + wob * 0.4, GROUND - hip_h)
        shoulder_c = (hip[0] + math.sin(lean) * 19, hip[1] - math.cos(lean) * 19 - breath)
        head = (shoulder_c[0] + math.sin(lean) * 9 + jolt, shoulder_c[1] - math.cos(lean) * 9 - breath * 0.4
                - (0.8 if self.grin > 0 else 0) + 0.6 * math.sin(self.chew * 40) * (self.chew > 0))

        # shadow
        sh = pygame.Surface((int(44 * s), int(8 * s)), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 90), sh.get_rect())
        hd.blit(sh, (int((PX - 22) * s), int((GROUND - 1) * s)))

        knees = {}
        for side in (-1, 1):
            foot = (PX + side * 9, GROUND)
            hp = (hip[0] + side * 4, hip[1])
            if self.round.over:
                kn = (PX + side * 16, GROUND - 9)
                foot = (PX + side * 24, GROUND + 1)
            else:
                kn = knee(hp, foot, side)
            knees[side] = kn
            limb(kn, foot, 5.2)
            limb(hp, kn, 6.0)
            pygame.draw.ellipse(hd, out, (int((foot[0] - 5.5) * s), int((foot[1] - 2.5) * s), int(11 * s), int(5.5 * s)))
            pygame.draw.ellipse(hd, pal.plaster,
                                (int((foot[0] - 4.8) * s), int((foot[1] - 1.9) * s), int(9.6 * s), int(4.2 * s)))

        # torso
        tx, ty = math.sin(lean), -math.cos(lean)
        nx, ny = -ty, tx
        quad = [(hip[0] - nx * 7, hip[1] - ny * 7), (hip[0] + nx * 7, hip[1] + ny * 7),
                (shoulder_c[0] + nx * 8.5, shoulder_c[1] + ny * 8.5),
                (shoulder_c[0] - nx * 8.5, shoulder_c[1] - ny * 8.5)]
        pygame.draw.polygon(hd, out, [P(*p) for p in quad])
        pygame.draw.lines(hd, out, True, [P(*p) for p in quad], int(1.6 * s))
        inner = [(lerp(p[0], (hip[0] + shoulder_c[0]) / 2, 0.08), lerp(p[1], (hip[1] + shoulder_c[1]) / 2, 0.08))
                 for p in quad]
        pygame.draw.polygon(hd, suit, [P(*p) for p in inner])
        pygame.draw.line(hd, pal.lite(suit, 0.45), P(*shoulder_c), P(*hip), max(1, int(0.5 * s)))   # zip

        # arms
        for side in (-1, 1):
            sh_pt = (shoulder_c[0] + nx * 8 * side, shoulder_c[1] + ny * 8 * side)
            if side == 1 and self.hand > 0:                       # seed to the mouth
                elbow = (sh_pt[0] + 6, sh_pt[1] + 4)
                hand = (head[0] + 3, head[1] + 4)
            elif side == -1 and self.wave > 0:                    # shoo
                sw = math.sin(self.clock * 22) * 7
                elbow = (sh_pt[0] - 7, sh_pt[1] - 5)
                hand = (elbow[0] - 3 + sw, elbow[1] - 12)
            elif self.round.over:
                elbow = (sh_pt[0] + side * 5, sh_pt[1] + 9)
                hand = (elbow[0] + side * 4, GROUND - 2)
            elif abs(self.lean) > 0.25 and side * self.lean < 0:  # the far arm swings out for balance
                b = clamp01((abs(self.lean) - 0.25) / 0.5)
                elbow = (sh_pt[0] + side * (5 + 3 * b), sh_pt[1] + 5 - 4 * b)
                hand = (elbow[0] + side * (3 + 5 * b), elbow[1] + 4 - 7 * b + math.sin(self.clock * 9) * 0.6 * b)
            else:                                                 # resting on the knees
                kn = knees[side]
                hand = (kn[0] - side * 1, kn[1] - 3)
                elbow = ((sh_pt[0] + hand[0]) / 2 + side * 4, (sh_pt[1] + hand[1]) / 2 + 2)
            limb(sh_pt, elbow, 4.6)
            limb(elbow, hand, 4.2)
            pygame.draw.circle(hd, out, P(*hand), int(3.2 * s))
            pygame.draw.circle(hd, skin, P(*hand), int(2.6 * s))

        # head with a flat cap
        pygame.draw.circle(hd, out, P(*head), int(8.3 * s))
        pygame.draw.circle(hd, skin, P(*head), int(7.6 * s))
        cap = pygame.Rect(int((head[0] - 8) * s), int((head[1] - 9) * s), int(16 * s), int(8 * s))
        pygame.draw.ellipse(hd, out, cap.inflate(int(1.2 * s), int(1.2 * s)))
        pygame.draw.ellipse(hd, pal.concrete, cap)
        pygame.draw.rect(hd, out, (int((head[0] - 8.6) * s), int((head[1] - 4.2) * s), int(17.2 * s), int(1.6 * s)))
        tired = self.round.over or self.round.up_timer > 0.5 or self.flinch > 0
        for side in (-1, 1):
            ex, ey = head[0] + side * 2.8 + self.look * 0.9, head[1] - 0.6
            if self.blink > 0 and not tired or self.grin > 0 and not tired:   # shut, or smiling, eyes
                pygame.draw.line(hd, out, P(ex - 1.1, ey + (0.3 if self.grin > 0 else 0)),
                                 P(ex + 1.1, ey + (0.3 if self.grin > 0 else 0)), max(1, int(0.5 * s)))
            elif tired:
                pygame.draw.line(hd, out, P(ex - 1.2, ey - 1), P(ex + 1.2, ey + 1), max(1, int(0.5 * s)))
                pygame.draw.line(hd, out, P(ex - 1.2, ey + 1), P(ex + 1.2, ey - 1), max(1, int(0.5 * s)))
            else:
                pygame.draw.circle(hd, out, P(ex, ey), int(0.9 * s))
            pygame.draw.ellipse(hd, (226, 140, 130), (int((ex + side * 1.4 - 1.2) * s), int((ey + 2.0) * s),
                                                      int(2.4 * s), int(1.4 * s)))
        if self.hand > 0 or self.chew > 0 and int(self.chew * 12) % 2:
            pygame.draw.circle(hd, out, P(head[0], head[1] + 3.6), int(1.1 * s))
        elif self.grin > 0:                                       # a wide grin
            pygame.draw.arc(hd, out, (int((head[0] - 3) * s), int((head[1] + 0.6) * s), int(6 * s), int(4 * s)),
                            math.pi, 2 * math.pi, max(1, int(0.7 * s)))
        else:
            pygame.draw.arc(hd, out, (int((head[0] - 2) * s), int((head[1] + 1.2) * s), int(4 * s), int(3 * s)),
                            math.pi, 2 * math.pi, max(1, int(0.5 * s)))

    def _sweat(self, g):
        drop = self.ctx.pal.lite(self.ctx.pal.tram, 0.6)
        for x, y, _, age in self.sweat:
            g.hd.fill(drop, (int(x * g.scale), int(y * g.scale), max(1, g.scale // 2 + 1), g.scale))

    def _copycat(self, g):
        """The pigeon in a tracksuit squats beside you and copies your squat."""
        x = 238
        up = (1.0 - self.depth) * 7.0
        angle = 0
        if self.round.over:
            up = 0
            if self.round.t >= rules.RANKS[-1][0]:
                angle = -35                           # it bows to a legend
        bob = math.sin(self.clock * 3) * 0.6
        bob += (math.sin(self.clock * 19) * 0.7) * self._shake_amp()      # its legs shake with yours
        k = ease_out_back(self.copy_t / 0.35)                             # pops in beside you
        if k <= 0.05:
            return
        g.sprite(self.ctx.image("pigeon_suit.png"), x, GROUND + 5 - up + bob, h=16 * k, anchor="midbottom",
                 flip=True, angle=angle + math.sin(self.clock * 1.3) * 2 * (1 - self.round.over))

    def _pigeon_spots(self, ev):
        """Where the bag pigeons sit: (x, y, flip) each."""
        n = {1: 2, 2: 3, 3: 4}[ev["stage"]]
        if ev["stage"] == 3:                           # an orderly queue, coins ready
            return [(BAG_X + 18 + i * 17, GROUND + 9, True) for i in range(n)]
        return [(BAG_X + (-12, 12, 0)[i], GROUND + (8, 9, -8)[i], BAG_X + (-12, 12, 0)[i] > BAG_X) for i in range(n)]

    def _pigeons(self, g, ev):
        late = ev["stage"] == 3
        img = self.ctx.image("pigeon.png")
        for i, (x, y, flip) in enumerate(self._pigeon_spots(ev)):
            t = ev["t"] - i * 0.12                     # they drop in one after another
            if t <= 0:
                continue
            land = ease_out_back(t / 0.3)
            y -= (1 - min(1.0, t / 0.3)) * 26          # glide down onto the bag
            flap = math.sin(t * 40) * 18 if t < 0.3 else 0
            peck = math.sin(self.clock * 9 + i * 1.7) > 0.3 and t > 0.3
            h = 16 * max(0.3, land)
            if late:
                g.sprite(img, x, y, h=h, anchor="midbottom", flip=True, angle=flap)
                if t > 0.3:
                    g.sprite(self.ctx.image("coin.png"), x - 9, y - 9 + math.sin(self.clock * 6 + i) * 1.5)
            else:
                g.sprite(img, x, y, h=h, anchor="midbottom", flip=flip,
                         angle=flap + (-18 if x <= BAG_X else 18) * peck)

    def _fleeing(self, g):
        img = self.ctx.image("pigeon.png")
        for f in self.flee:
            a = int(255 * (1 - clamp01((f["age"] - 0.7) / 0.5)))
            g.sprite(img, f["x"], f["y"], h=16 * (1 - 0.3 * clamp01(f["age"])), anchor="midbottom",
                     flip=f["vx"] > 0, angle=math.sin(f["age"] * 38) * 22, alpha=a)

    def _babushka(self, g, ev, back=False):
        total = rules.WARN["VECMAMINA"] + rules.WINDOW["VECMAMINA"]
        t = ev["t"] + (rules.WARN["VECMAMINA"] if ev["state"] == "LIVE" else 0.0)
        p = t / total
        s = ev["side"]
        x = lerp(-40, 360, p) if s > 0 else lerp(360, -40, p)
        cargo = ev["cargo"]
        skating = cargo == "SKRITULSLIDAS"
        bob = 0.0 if skating else abs(math.sin(self.clock * 7)) * 2.0
        y = GROUND + 22 - bob
        flip = s < 0
        img = self.ctx.image
        if back != (cargo in ("SKAPIS", "SKRITULSLIDAS")) and back:
            return
        if back:                                       # the wardrobe goes on her back
            g.sprite(img("skapis.png"), x - s * 18, y - 3, h=74, anchor="midbottom", angle=s * 7)
            return
        if skating:
            g.sprite(img("skates.png"), x, y + 4, h=7, anchor="midbottom", flip=flip)
        face, tilt = "babushka", (0.0 if skating else math.sin(self.clock * 7) * 2.0 * s)   # a waddle
        if self.nod > 0:                               # nods twice to a polite young man
            face = "babushka_prieks"
            tilt = -s * 7 * abs(math.sin((0.9 - self.nod) * 2 * math.pi / 0.9 * 1.0))
        elif ev["ok"]:
            face = "babushka_prieks"
        elif ev["state"] == "LIVE" and abs(x - PX) < 80:   # still squatting in front of her
            face = "babushka_dusmas"
            tilt = math.sin(self.clock * 9) * 3       # shakes her head
        elif self.blink > 0:
            face = "babushka_mirkt"
        g.sprite(img(face + ".png"), x, y, h=62, anchor="midbottom", flip=flip, angle=tilt)
        if cargo == "TIKLINS":
            g.sprite(img("tiklins.png"), x + s * 10, y - 3, h=24, anchor="midbottom")
        elif cargo == "KARPA":
            g.sprite(img("karpa.png"), x + s * 8, y - 30 + math.sin(self.clock * 14) * 1.0, flip=flip,
                     angle=math.sin(self.clock * 14) * 5)
        elif cargo == "PAKLAJS":
            g.sprite(img("paklajs.png"), x, y - 46, h=12, angle=s * 12)

    def _bits(self, g):
        pal, s = g.pal, g.scale
        for b in self.bits:
            alpha = int(255 * min(1.0, b["life"] / 0.4))
            if b["img"]:
                g.sprite(self.ctx.image(b["img"]), b["x"], b["y"], angle=b["a"], alpha=alpha)
            else:                                      # a peeled stripe fluttering off
                strip = pygame.Surface((int(14 * s), int(1.2 * s)), pygame.SRCALPHA)
                strip.fill((*pal.plaster, alpha))
                strip = pygame.transform.rotate(strip, b["a"])
                g.hd.blit(strip, strip.get_rect(center=(int(b["x"] * s), int(b["y"] * s))))

    # --------------------------------------------------------------- hud --
    def _hud(self, g):
        r, pal, lo, t = self.round, g.pal, g.lo, self.ctx.t
        pygame.draw.rect(lo, pal.balsam, (0, 0, 320, 16))
        g.sprite(self.ctx.image("seed.png"), 8, 8, h=11)
        fx = self.ctx.fx
        g.text(t("hud.seeds", n=r.seeds), 16, 2, pal.amber, scale=fx.bump_scale("score"))
        g.text(t("hud.time", s=int(r.t)), 160, 2, pal.plaster, align="center",
               scale=fx.bump_scale("time", amount=0.4))
        if self.ctx.record:
            g.text(t("hud.record", n=self.ctx.format_score(self.ctx.record)), 262, 2, pal.concrete, align="right")
        for i in range(rules.STRIPES):                 # the stripes left on the tracksuit
            col = pal.plaster if i < r.stripes else pal.dark(pal.concrete, 0.5)
            pygame.draw.rect(lo, pal.daugava, (272 + i * 11, 2, 9, 12))
            pygame.draw.rect(lo, col, (275 + i * 11, 3, 3, 10))

        # squat gauge: how low you are against the line
        gx, gy, gh = 8, 30, 96
        pygame.draw.rect(lo, pal.balsam, (gx - 2, gy - 2, 12, gh + 4))
        pygame.draw.rect(lo, pal.dark(pal.concrete, 0.4), (gx, gy, 8, gh))
        line_y = gy + int(gh * rules.LINE)
        ok = self.depth >= rules.LINE or r.excused > 0
        my = gy + int((gh - 6) * self.depth)
        pygame.draw.rect(lo, pal.verdigris if ok else pal.carmine, (gx, my, 8, 6))
        pygame.draw.line(lo, pal.amber, (gx - 3, line_y), (gx + 28, line_y))
        lw = g.text_width(t("hud.line"))
        pygame.draw.rect(lo, pal.balsam, (gx + 11, line_y - 12, lw + 3, 11))   # keep it off the windows
        g.text(t("hud.line"), gx + 13, line_y - 11, pal.amber)
        if r.up_timer > 0 and not r.over:               # the stripe is about to go
            frac = min(1.0, r.up_timer / rules.UP_GRACE)
            pygame.draw.rect(lo, pal.carmine, (gx - 2, gy + gh + 4, int(12 * frac), 3))

        # the tram's lean meter
        ev = r.event
        if ev and ev["kind"] == "TRAMVAJS" and ev["state"] == "LIVE":
            frac = min(1.0, ev["held"] / rules.LEAN_HOLD)
            pygame.draw.rect(lo, pal.balsam, (110, 46, 100, 7))
            pygame.draw.rect(lo, pal.verdigris if frac >= 1 else pal.amber, (111, 47, int(98 * frac), 5))

        key, left, color = self.banner
        if r.phase == "GATAVS":
            key, left, color = "say.GATAVS", 1.0, pal.plaster
        elif ev is None and key in ("say.TRAMVAJS_L", "say.TRAMVAJS_R", "say.VECMAMINA", "say.BALOZI",
                                    "say.BALOZI_MAKSA"):
            left = 0
        if left > 0:
            if key != "say.GATAVS" or int(self.clock * 2) % 2 == 0:
                big = 2 if g.text_width(t(key), 2) <= 300 else 1
                g.text(t(key), 160, 22 if big == 2 else 28, color, scale=big, align="center", shadow=pal.balsam)
            if r.phase != "GATAVS":
                self.banner = (key, left - 1 / 60, color)
        if self.night_t < NIGHT_SHOW and not r.over:              # closing time, then the night market
            k = ease_out_back(self.night_t / 0.3)
            g.text(t("night.title"), 160, 22, pal.lite(pal.verdigris, 0.3), scale=max(0.5, 2 * k),
                   align="center", shadow=pal.balsam, layer="hd")
            if self.night_t > 0.8:
                k2 = ease_out_back((self.night_t - 0.8) / 0.3)
                line = t("night.open") if r.closings <= 1 else t("night.nth", n=r.closings)
                g.text(line, 160, 40, pal.amber, scale=max(0.5, 2 * k2), align="center",
                       shadow=pal.balsam, layer="hd")
        if r.over:
            res = r.result()
            g.text(t("say.SUMMA", seeds=res["seeds"], seconds=res["seconds"]), 160, 50, pal.plaster,
                   align="center", shadow=pal.balsam)
            g.text(t("rank." + res["rank"]), 160, 64, pal.amber, align="center", shadow=pal.balsam)
