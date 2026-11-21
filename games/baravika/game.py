"""Baravika as an engine plug-in. The rules live in core.py; this file only
translates between the engine (rbg) and the rules, and adds the game feel:
core.Rules notes what happened where in `events`, and react() turns each one
into particles, pops and sounds through ctx.fx."""
import math
import os
import random

import pygame
from rbg import Game, Result
from rbg.juice import ease_out_back, ease_out_cubic

from . import core
from .ambient import ForestLife, ForestPhotos
from .anim import Stretch, Blinker, Clocks, breathe, land, recoil, wobble, pop_in
from .core import Rules, format_score, LANE_W, W, H, HOR, FOOT, SQUAT_PICK, ROUND_S

SOUNDS = {"plink": "coin", "plink3": "coin", "bzzt": "lose", "plop": "miss",
          "klik": "blip", "fanfara": "fanfare", "grab": "hit", "alnis": "blip", "ai": "miss"}

MOSS, MOSSDARK = core.P["moss"], core.P["mossdark"]


def jar(points):
    """Tenths of a jar as the HUD prints them: 10 -> '1', 6 -> '0,6'."""
    whole, tenth = divmod(abs(int(points)), 10)
    return f"{whole},{tenth}" if tenth else f"{whole}"


DEEP_SQUAT = 0.6           # squat depth that takes hold of the giant bolete

class Baravika(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.fx = ctx.fx
        me = ctx.players[0] if ctx.players else None
        self.rules = Rules(seed=ctx.seed, record=ctx.record or 0,
                           best=(me.best if me and me.best else 0),
                           texts=lambda key, **kw: ctx.t("b." + key, **kw))
        self.lane = 0
        self.giant_seen = False
        self.haul_t = 0.0
        self.last_sec = None
        self.hurry = False
        assets = os.path.join(os.path.dirname(__file__), "assets")
        for name in sorted(os.listdir(assets)):    # load every picture now, not on its first frame
            if name.endswith(".png"):
                ctx.image(name)
        self.life = ForestLife(ctx.image)          # backdrop life, its own random stream
        self.photos = ForestPhotos(ctx.image)      # the forest itself, from photographs
        # character animation: draw-time only, its own random stream
        self.arng = random.Random()
        self.st = Stretch()
        self.blink = Blinker(self.arng)
        self.clk = Clocks()
        self.at = 0.0                              # animation clock
        self.bx = W / 2                            # the basket's drawn x, eased after the lane
        self.ghosts = []                           # picked things on their way out
        self.om_state = None
        self.end_said = False
        self.prev_basket = 0                       # what was in the basket last tick, for the dusk
        self.norm_met = False                      # today's norm already reached
        self.norm_label = ctx.t("b.hud_norma") + " "
        self.day_line = ctx.t("b.jauna_diena")

    def format_score(self, n):
        return format_score(n).upper()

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
        r = self.rules
        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        r.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        self.life.tick(dt)
        squat = inp.level("TUPIES")
        # The giant used to want both hands at the ankles. The camera may see no lower than
        # the knees, so a deep squat is the grab now: no hands or feet have to be in view.
        r.update(dt, {"lane": inp.value("JOSLA"), "squat": squat,
                      "hands_low": 1.0 if squat >= DEEP_SQUAT else 0.0})
        self.animate(dt)
        for s in r.sounds:
            self.ctx.sound(SOUNDS.get(s, "blip"))
        self.feel(dt)
        if r.finished:
            res = r.result()
            return Result(res["score"], detail=res["details"])
        return None

    # ---- game feel ---------------------------------------------------------
    def basket_xy(self):
        r = self.rules
        return W / 2 + r.eff_lane * LANE_W, H - 1 + r.depth * 8

    def sound(self, name, volume=1.0, pitch=None):
        self.ctx.sound(name, volume, pitch)

    def feel(self, dt):
        r, fx, pal = self.rules, self.fx, self.ctx.pal
        bx, by = self.basket_xy()
        if r.phase == "play":
            # body moves: a side step kicks up moss, a deep squat thumps the basket down
            if r.eff_lane != self.lane:
                fx.dust(W / 2 + self.lane * LANE_W, H - 4, 6, MOSS, 24)
                fx.dust(bx, H - 4, 5, MOSS, 20)
                self.sound("step", 0.5)
                self.lane = r.eff_lane
            if r.prev_depth < SQUAT_PICK <= r.depth:
                fx.dust(bx, H - 3, 8, MOSS, 40)
                self.sound("step", 0.35, -3)
            # the giant has stopped the walk: make it ring like a find
            giant = next((i for i in r.items if i["kind"] == "milzis" and i["state"] == "grow"
                          and i["z"] <= 0.10), None)
            if giant and not self.giant_seen:
                self.giant_seen = True
                x, y, _ = core.project(giant["lane"], giant["z"])
                fx.ring(x, y - 30, 4, 46, pal.amber, 0.6, 2)
                fx.burst(x, y - 30, pal.amber, 18, 60, gravity=-20)
                self.sound("bell", 0.7)
            # pulling the giant loose: moss tears up in little bursts
            if r.haul and r.haul["progress"] < 1.0:
                self.haul_t -= dt
                if self.haul_t <= 0:
                    self.haul_t = 0.14
                    x, y, _ = core.project(r.haul["item"]["lane"], r.haul["item"]["z"])
                    fx.burst(x, y, MOSSDARK, 5, 50, gravity=220, spread=1.8)
                    fx.shake(0.06)
                    self.sound("crunch", 0.35)
            # the last seconds count down out loud, the music speeds up
            left = r.day_left
            if (left <= 15) != self.hurry:               # the last seconds of every day
                self.hurry = left <= 15
                music = getattr(self.ctx, "music", None)
                if music:
                    music(hurry=self.hurry)
            sec = int(left + 0.999)
            if 0 < sec <= 5 and sec != self.last_sec:
                self.sound("count", 0.6, pitch=0 if sec > 1 else 5)
                fx.bump("time")
            self.last_sec = sec
            if (not self.norm_met and r.day_picked >= r.need
                    and not any(e["kind"] == "day" for e in r.events)):  # enough for today: the rest is extra
                self.norm_met = True
                fx.ring(W / 2, 19, 4, 34, pal.verdigris, 0.45, 2)
                fx.burst(W / 2, 19, pal.verdigris, 14, 70)
                fx.pop(self.ctx.t("b.norma_ir"), W / 2, 34, pal.verdigris, 1.5, life=1.2, rise=8)
                fx.bump("norm")
                self.sound("chime", 0.7)
            if 0 < sec <= 5 and not self.norm_met and sec != getattr(self, "_norm_sec", None):
                fx.bump("norm")                          # short of the norm: it shouts with the clock
            self._norm_sec = sec
        kinds = [e["kind"] for e in r.events]
        self._tell_flow(hits=kinds.count("pick") + kinds.count("giant"),
                        misses=sum(kinds.count(k) for k in ("musmire", "tarpaina", "omite_took", "giant_lost")))
        for e in r.events:
            self.react(e, bx, by)
        self.prev_basket = r.basket

    def react(self, e, bx, by):
        fx, pal, k = self.fx, self.ctx.pal, e["kind"]
        x, y = e["x"], e["y"]
        self.anim_react(e, bx, by)
        if k == "pick":
            col = pal.amber if e["item"] == "gailenes" else pal.brick
            n = fx.combo(window=5.0)
            fx.good(x, y - 14, None, col)
            fx.burst(bx, by - 30, col, 6, 40)                 # it lands in the basket
            fx.pop("+" + jar(e["points"]), bx, by - 44, pal.amber)
            fx.bump("basket")
            if hasattr(self.ctx, "combo_sound"):
                self.ctx.combo_sound(n)
            if n >= 3:
                fx.pop(f"X{n}", x + 16, y - 40, pal.plaster, scale=1 + min(n, 8) * 0.12, rise=14)
            if n in (5, 10, 15):
                fx.banner(f"KOMBO X{n}", pal.amber, 2.0, 1.0, y=34)
                fx.confetti(n=24)
                self.sound("power", 0.6)
        elif k == "musmire":
            fx.break_combo()
            fx.bad(x, y - 14, "-" + jar(e["lost"]) if e["lost"] else None)
            fx.shake(0.25)                                    # the worst thing in the forest
            if e["items"]:
                for c in (pal.brick, pal.amber):
                    fx.shards(bx, by - 28, c, min(4 + e["items"] // 2, 10), 110)
            fx.burst(x, y - 14, pal.plaster, 8, 60)           # the white spots
            fx.bump("score")
            fx.bump("basket")
            self.sound("hurt", 0.8)
        elif k == "tarpaina":
            fx.break_combo()
            fx.burst(x, y - 10, pal.concrete, 10, 45, gravity=220)
            fx.dust(x, y, 5, MOSSDARK, 14)
            fx.shake(0.12)
            self.sound("crunch", 0.5)
        elif k == "junk":
            fx.sparks(x, y - 10, pal.plaster, 8)
            fx.ring(x, y - 10, 2, 14, pal.verdigris)
            self.sound("chime", 0.5)
        elif k == "blocked":
            fx.dust(x, y, 8, MOSSDARK, 30)
            fx.shake(0.12)
            self.sound("thud", 0.6)
        elif k == "one_hand":
            fx.ring(x, y - 30, 4, 30, pal.amber, 0.35)
            self.sound("boing", 0.4)
        elif k == "moose":
            fx.dust(x, y, 12, MOSSDARK, 50)
            fx.shake(0.15)
            self.sound("thud", 0.8, -4)
        elif k == "giant_grab":
            fx.dust(x, y, 10, MOSS, 40)
            fx.shake(0.15)
            fx.hitstop(0.05)
            self.sound("thud", 0.7)
        elif k == "giant_loose":
            fx.ring(x, y - 40, 4, 34, pal.amber, 0.4, 2)
            fx.sparks(x, y - 40, pal.amber, 10)
            self.sound("power", 0.6)
        elif k == "giant":
            fx.big(x, y - 40, "+" + jar(core.POINTS["milzis"]), pal.amber)
            fx.shards(x, y, MOSSDARK, 10, 120)
            fx.confetti(n=60)
            fx.bump("basket")
            self.sound("bell", 0.8)
        elif k == "giant_drop":
            fx.bad(x, y - 30)
            fx.dust(x, y, 10, MOSS, 40)
            self.sound("thud", 0.8)
        elif k == "giant_lost":
            fx.dust(x, y, 10, MOSSDARK, 40)
            self.sound("whoosh", 0.6)
        elif k == "omite_took":
            fx.break_combo()
            fx.burst(x, y - 14, pal.concrete, 8, 50)
            fx.dust(x, y, 6, MOSS, 20)
            fx.shake(0.1)
            self.sound("swish", 0.7)
        elif k == "omite_beaten":
            fx.sparks(x, y, pal.amber, 8)
            fx.pop("!", x, y - 10, pal.amber, 2.0)
            self.sound("swish", 0.5, 4)
        elif k == "seal":                                    # a jar goes down to the cellar
            fx.ring(bx, by - 30, 4, 26, pal.verdigris, 0.5, 2)
            fx.burst(bx, by - 30, pal.verdigris, 12, 70)
            self.sound("chime", 0.6)
        elif k == "day":                                     # dusk with the norm met: a new day
            self.norm_met = False
            self.clk.start("day")
            fx.flash(pal.amber, 0.25, 90)
            fx.confetti(n=70)
            fx.ring(W / 2, 19, 4, 44, pal.amber, 0.5, 2)
            fx.pop("+" + jar(core.DAY_BONUS), W / 2 + 46, 10, pal.amber, 1.5, life=1.2, rise=6)
            fx.bump("score")
            fx.bump("norm")
            for i in range(min(self.prev_basket, 8)):         # the day's basket goes off to the cellar
                self.ghosts.append(dict(name="baravika" if i % 3 else "gailenes", x0=bx - 20 + (i % 6) * 8,
                                        y0=by - 22, x1=W / 2, y1=6, h=18, age=-0.07 * i, life=0.5, how="fly"))
            if self.prev_basket:
                fx.burst(bx, by - 30, pal.verdigris, 12, 70)
        elif k == "full":
            fx.big(bx, by - 30, "+" + jar(core.FULL_BONUS), pal.amber)
            fx.confetti(n=80)
        elif k == "end":
            r = self.rules
            self.sound("bell", 0.7)
            fx.flash(pal.plaster, 0.2, 80)
            if r.score > 0 and r.score > (r.record or 0) and r.record:
                fx.confetti(n=90)
                fx.banner(self.ctx.t("b.hud_rekords") + "!", pal.amber, 3.0, 2.2, y=140)
                self.sound("fanfare", 0.8)
            elif r.score > 0 and r.score > (r.best or 0) and r.best:
                fx.confetti(n=40)

    # ---- character animation ------------------------------------------------
    def animate(self, dt):
        """Clocks for the draw-time animation. Reads the rules, never changes them."""
        r = self.rules
        self.at += dt
        self.clk.tick(dt)
        self.blink.tick(dt)
        target = W / 2 + r.eff_lane * LANE_W
        self.bx += (target - self.bx) * min(1.0, dt * 16)
        if abs(target - self.bx) < 0.3:
            self.bx = target
        o = r.omite
        st = o["state"] if o else None
        if st != self.om_state:
            if st == "come":
                self.clk.start("om_come")
            self.om_state = st
        if r.phase in ("end", "done") and r.end_t > 1.2 and not self.end_said:
            self.end_said = True
            self.clk.start("om_end")                # her line on the end card: a little hop
        keep = []
        for gh in self.ghosts:
            gh["age"] += dt
            if gh["age"] < gh["life"]:
                keep.append(gh)
        self.ghosts = keep

    def anim_react(self, e, bx, by):
        k, x, y = e["kind"], e["x"], e["y"]
        s = max(0.2, (y - HOR) / (FOOT - HOR))              # inverse of core.project
        hgt = {"gailenes": 36}.get(e.get("item"), 30 if e.get("item") in core.JUNK else 52)
        top = (bx, by - 26)
        if k == "pick":
            self.clk.start("catch")
            self.ghosts.append(dict(name=e["item"], x0=x, y0=y + 2 * s, x1=top[0], y1=top[1] + 8,
                                    h=hgt * s, age=0.0, life=0.26, how="fly"))
            o = self.rules.omite
            if o and o["state"] == "beaten":
                self.clk.start("om_huff")
        elif k == "musmire":
            self.clk.start("hit")
            self.ghosts.append(dict(name="musmire", x0=x, y0=y + 2 * s, h=52 * s, age=0.0,
                                    life=0.22, how="burst"))
        elif k == "tarpaina":
            self.clk.start("yuck")
            self.ghosts.append(dict(name="tarpaina", x0=x, y0=y + 2 * s, h=52 * s, age=0.0,
                                    life=0.45, how="toss", side=1 if x < W / 2 else -1))
        elif k == "junk":
            self.ghosts.append(dict(name=e["item"], x0=x, y0=y + 2 * s, h=30 * s, age=0.0,
                                    life=0.5, how="lift"))
        elif k == "omite_took":
            o = self.rules.omite
            self.clk.start("om_glee")
            if o:
                item = o["item"]
                going_flip = o["side"] <= 0
                tx = o["x"] + (17 if going_flip else -17)
                self.ghosts.append(dict(name=item["kind"], x0=x, y0=y + 2 * s, x1=tx, y1=FOOT - 20,
                                        h=(36 if item["kind"] == "gailenes" else 52) * s,
                                        age=0.0, life=0.3, how="fly"))
        elif k in ("giant_grab", "giant_loose", "giant", "giant_drop"):
            self.clk.start(k)
            if k == "giant":
                self.clk.start("catch_big")
        elif k == "moose":
            self.clk.start("moose")

    def draw_ghost(self, g, gh):
        if gh["age"] < 0:                            # waiting its turn
            return
        img = self.ctx.image(gh["name"] + ".png")
        f = gh["age"] / gh["life"]
        if gh["how"] == "fly":                       # into the basket on an arc, shrinking
            e = ease_out_cubic(f)
            x = gh["x0"] + (gh["x1"] - gh["x0"]) * e
            y = gh["y0"] + (gh["y1"] - gh["y0"]) * f * f - math.sin(f * math.pi) * 16
            sc = 1 - 0.55 * f
            self.st.draw(g, img, x, y, gh["h"] * sc, sx=1 - 0.15 * math.sin(f * math.pi),
                         sy=1 + 0.2 * math.sin(f * math.pi), angle=f * 140)
        elif gh["how"] == "burst":                   # the fly agaric puffs up and is gone
            sc = 1 + 0.35 * ease_out_cubic(f)
            self.st.draw(g, img, gh["x0"], gh["y0"], gh["h"] * sc, alpha=255 * (1 - f))
        elif gh["how"] == "toss":                    # the wormy one is flung aside
            x = gh["x0"] + gh["side"] * 50 * f
            y = gh["y0"] - math.sin(f * math.pi) * 22 + 20 * f * f
            self.st.draw(g, img, x, y, gh["h"] * (1 - 0.3 * f), angle=-gh["side"] * 260 * f,
                         alpha=255 * min(1.0, 2.2 * (1 - f)))
        else:                                        # a find held up to look at
            y = gh["y0"] - 18 * ease_out_back(min(1.0, f * 2))
            self.st.draw(g, img, gh["x0"], y, gh["h"] * (1 + 0.25 * f),
                         alpha=255 * min(1.0, 3 * (1 - f)))

    def draw_omite(self, g, c, end_card):
        r, clk, t = self.rules, self.clk, self.at
        face = "omite"
        x, y, h, flip = c["x"], c["y"], c["h"], c["flip"]
        sx, sy = breathe(t, 0.0, 1.4, 0.018)
        ang = 0.0
        if end_card:
            a = r.end_t
            p = pop_in(a, 0.4)
            sx, sy = sx * p, sy * p
            ea = clk.age("om_end")
            if ea < 0.9:                             # her line: a pleased little hop
                face = "omite_prieks"
                if ea < 0.32:
                    y -= math.sin(ea / 0.32 * math.pi) * 6
                else:
                    lx, ly = land(ea - 0.32, 0.35, 0.18)
                    sx, sy = sx * lx, sy * ly
        else:
            o = r.omite
            st, ot = o["state"], o["t"]
            if st == "come":
                step = ot * 5.5 * math.pi            # a quick determined waddle
                y -= abs(math.sin(step)) * 2.2
                travel = -o["side"]                  # she walks in from her side
                ang = math.sin(step) * 3 - travel * 3
            elif st == "took":
                face = "omite_prieks"
                if ot < 0.3:                         # got it: hop of glee
                    y -= math.sin(ot / 0.3 * math.pi) * 6
                    sx, sy = sx * 0.94, sy * 1.07
                elif ot < 0.6:
                    lx, ly = land(ot - 0.3, 0.3, 0.2)
                    sx, sy = sx * lx, sy * ly
                else:
                    step = (ot - 0.6) * 7 * math.pi
                    y -= abs(math.sin(step)) * 2.5
                    ang = math.sin(step) * 4
            else:                                    # beaten: a huff and a head shake, then off
                ang = wobble(ot, 0.7, 6, 26)
                if ot < 0.25:
                    lx, ly = recoil(ot, 0.25, 0.12)
                    sx, sy = sx * lx, sy * ly
                if ot > 0.5:
                    step = (ot - 0.5) * 6 * math.pi
                    y -= abs(math.sin(step)) * 2
                    ang += math.sin(step) * 3
        if face == "omite" and self.blink.shut:
            face = "omite_mirkst"
        self.st.draw(g, self.ctx.image(face + ".png"), x, y, h, sx, sy, flip=flip, angle=ang)

    def draw_item(self, g, c, it):
        """A mushroom (or a find) on the path: sprouts with an overshoot, the one
        in reach leans toward you a little, the giant strains as it is pulled."""
        r = self.rules
        age = it["age"]
        grow = min(1.0, age / 0.5)
        if grow <= 0:
            return
        full = c["h"] / grow
        sx = sy = 1.0
        ang = 0.0
        if age < 0.5:
            f = age / 0.5
            p = ease_out_back(f)
            sx, sy = p * (1 - 0.12 * math.sin(f * math.pi)), p * (1 + 0.12 * math.sin(f * math.pi))
        h = full
        if h * sy < 1:
            return
        if it["kind"] == "milzis":
            if r.haul and r.haul["item"] is it:
                pr = r.haul["progress"]
                sx, sy = sx * (1 - 0.06 * pr), sy * (1 + 0.1 * pr)
            ga = self.clk.age("giant_loose")
            if ga < 0.4:
                lx, ly = land(ga, 0.4, 0.2)
                sx, sy = sx * lx, sy * ly
        elif (r.phase == "play" and it["lane"] == r.eff_lane
              and core.PICK_NEAR <= it["z"] <= core.PICK_FAR and not r._blocked(it["lane"])):
            k = math.sin(self.at * 9 + id(it) % 7) * 0.035     # in reach: a small eager bob
            sx, sy = sx * (1 - k * 0.5), sy * (1 + k)
        self.st.draw(g, self.ctx.image(c["name"] + ".png"), c["x"], c["y"], h, sx, sy,
                     flip=c["flip"], angle=ang, alpha=c["alpha"])

    def draw_moose(self, g, c):
        m = self.rules.moose
        if m is None:
            g.sprite(self.ctx.image("alnis.png"), c["x"], c["y"], h=c["h"], anchor="midbottom", flip=c["flip"])
            return
        x, y = c["x"], c["y"]
        sx, sy = breathe(self.at, 1.0, 0.9, 0.012)
        ang = 0.0
        walking = m["state"] == "leave" or m["t"] < 0.8
        if walking:
            step = m["t"] * 4.5 * math.pi
            y -= abs(math.sin(step)) * 2.5
            ang = math.sin(step) * 2
        else:
            lx, ly = land(m["t"] - 0.8, 0.4, 0.12)     # pulls up and plants its feet
            sx, sy = sx * lx, sy * ly
        self.st.draw(g, self.ctx.image("alnis.png"), x, y, c["h"], sx, sy, flip=c["flip"], angle=ang)

    def basket_pose(self):
        """(dx, sx, sy, angle) for the basket and what is in it."""
        r, clk = self.rules, self.clk
        px = W / 2 + r.eff_lane * LANE_W
        dx = self.bx - px
        ang = max(-7.0, min(7.0, dx * 0.12))          # swings behind the step
        sx, sy = recoil(clk.age("catch"), 0.3, 0.12)
        if clk.within("catch_big", 0.45):
            sx, sy = recoil(clk.age("catch_big"), 0.45, 0.25)
        ang += wobble(clk.age("hit"), 0.6, 10, 24)    # the fly agaric empties it
        ang += wobble(clk.age("yuck"), 0.35, 4, 30)
        return dx, sx, sy, ang

    # ---- draw --------------------------------------------------------------
    def draw(self, g):
        k = g.scale
        fx = self.fx
        life = self.life
        photos = self.photos
        r = self.rules
        back = True                      # still drawing the forest itself (lo rects)
        # the mushrooms in the order core.draw lists them, to know which sprite is which
        trip = r.trip > 0
        queue = []
        for it in sorted(r.items, key=lambda i: -i["z"]):
            if it["state"] == "grow":
                queue.append(it)
                if trip and it["kind"] not in core.JUNK:
                    queue.append(None)   # the trip face over it
        qi = 0
        bdx, bsx, bsy, bang = self.basket_pose()
        lift = 46 * (1 - bsy)            # the basket rim dips with the squash
        for i, c in enumerate(r.draw()):
            op = c["op"]
            if i == 2:
                life.far_wall(g)         # after the sky, under the far trunks
                if photos.ok:            # the photographed forest stands in for the drawn one
                    sway = math.sin(r.t * 5.0) * 4 if trip else 0.0
                    photos.far_trunks(g, sway)
                    photos.ground(g, r.scroll)
                    photos.near(g, r.scroll, sway, core.project)
            if (back and photos.ok and i >= 2 and op == "rect" and c["layer"] == "lo"
                    and not (c["color"] == core.P["plaster"] and c["y"] == FOOT + 4)):
                continue                 # a drawn trunk or moss stripe: already photographed
            if back and (op != "rect" or c["layer"] != "lo"):
                back = False             # the forest is done: life goes in before the path
                life.canopy_and_light(g)
                life.squirrel_sprite(g)
            if op == "rect":
                if c["w"] <= 0 or c["h"] <= 0:
                    continue
                if c["layer"] == "lo":
                    pygame.draw.rect(g.lo, c["color"], (round(c["x"]), round(c["y"]),
                                                        max(1, round(c["w"])), max(1, round(c["h"]))))
                else:
                    box = pygame.Rect(round(c["x"] * k), round(c["y"] * k),
                                      max(1, round(c["w"] * k)), max(1, round(c["h"] * k)))
                    if c.get("alpha", 255) < 255:
                        veil = pygame.Surface(box.size, pygame.SRCALPHA)
                        veil.fill((*c["color"], c["alpha"]))
                        g.hd.blit(veil, box)
                    else:
                        g.hd.fill(c["color"], box)
            elif op == "sprite":
                name = c["name"]
                if qi < len(queue):      # still on the path's things
                    it = queue[qi]
                    qi += 1
                    if it is not None:
                        self.draw_item(g, c, it)
                        continue
                if c["h"] < 1:
                    continue
                if name == "omite":
                    self.draw_omite(g, c, end_card=c["h"] > 100)
                elif name == "alnis":
                    self.draw_moose(g, c)
                elif name == "grozs":
                    for gh in self.ghosts:   # picked things land in the basket, behind its front
                        self.draw_ghost(g, gh)
                    self.st.draw(g, self.ctx.image("grozs.png"), c["x"] + bdx, c["y"], c["h"],
                                 bsx * fx.bump_scale("basket", 1.0, 0.12, 0.3), bsy, angle=bang)
                elif name in ("baravika", "gailenes"):             # what is in the basket
                    g.sprite(self.ctx.image(name + ".png"), c["x"] + bdx - bang * 0.4, c["y"] + lift,
                             h=c["h"], anchor="midbottom", flip=c["flip"])
                else:
                    g.sprite(self.ctx.image(name + ".png"), c["x"], c["y"], h=c["h"],
                             anchor="midbottom", flip=c["flip"], alpha=c["alpha"])
            elif op == "text":
                scale = 2 if c["size"] >= 12 else 1
                color, plate, text = c["color"], None, c["text"]
                if c.get("id") in ("score", "time"):
                    scale = fx.bump_scale(c["id"], scale)
                if c.get("id") == "time" and self.norm_met and r.phase == "play":
                    color = core.P["verdigris"]          # the norm is in: the clock is no threat
                elif text.startswith(self.norm_label) and r.phase == "play":
                    plate = core.P["balsam"]             # today's norm: readable over the forest
                    scale = fx.bump_scale("norm", 1.0, 0.5, 0.35)
                    if not self.norm_met and r.day_left <= 10:
                        color = core.P["brick"]          # short of it with the day running out
                elif text == self.day_line:
                    da = self.clk.age("day")             # the new day's line, big and punching in
                    scale = 2 * (pop_in(da, 0.3) if da < 0.3 else 1.0)
                    if scale <= 0.1:
                        continue
                g.text(text, round(c["x"]), round(c["y"]), color, scale=scale, align=c["align"],
                       layer="hd", shadow=core.P["balsam"], plate=plate)
