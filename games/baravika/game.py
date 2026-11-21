"""Baravika as an engine plug-in. The rules live in core.py; this file only
translates between the engine (rbg) and the rules, and adds the game feel:
core.Rules notes what happened where in `events`, and react() turns each one
into particles, pops and sounds through ctx.fx."""
import pygame
from rbg import Game, Result

from . import core
from .ambient import ForestLife
from .core import Rules, format_score, LANE_W, W, H, FOOT, SQUAT_PICK, ROUND_S

SOUNDS = {"plink": "coin", "plink3": "coin", "bzzt": "lose", "plop": "miss",
          "klik": "blip", "fanfara": "fanfare", "grab": "hit", "alnis": "blip", "ai": "miss"}

MOSS, MOSSDARK = core.P["moss"], core.P["mossdark"]


def jar(points):
    """Tenths of a jar as the HUD prints them: 10 -> '1', 6 -> '0,6'."""
    whole, tenth = divmod(abs(int(points)), 10)
    return f"{whole},{tenth}" if tenth else f"{whole}"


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
        self.life = ForestLife(ctx.image)          # backdrop life, its own random stream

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
        r.update(dt, {"lane": inp.value("JOSLA"), "squat": inp.level("TUPIES"),
                      "hands_low": inp.level("ABAS_ROKAS")})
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
            left = ROUND_S - r.t
            if left <= 15 and not self.hurry:
                self.hurry = True
                music = getattr(self.ctx, "music", None)
                if music:
                    music(hurry=True)
            sec = int(left + 0.999)
            if 0 < sec <= 5 and sec != self.last_sec:
                self.sound("count", 0.6, pitch=0 if sec > 1 else 5)
                fx.bump("time")
            self.last_sec = sec
        kinds = [e["kind"] for e in r.events]
        self._tell_flow(hits=kinds.count("pick") + kinds.count("giant"),
                        misses=sum(kinds.count(k) for k in ("musmire", "tarpaina", "omite_took", "giant_lost")))
        for e in r.events:
            self.react(e, bx, by)

    def react(self, e, bx, by):
        fx, pal, k = self.fx, self.ctx.pal, e["kind"]
        x, y = e["x"], e["y"]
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

    # ---- draw --------------------------------------------------------------
    def draw(self, g):
        k = g.scale
        fx = self.fx
        life = self.life
        back = True                      # still drawing the forest itself (lo rects)
        for i, c in enumerate(self.rules.draw()):
            op = c["op"]
            if i == 2:
                life.far_wall(g)         # after the sky, under the drawn far trunks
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
                if c["h"] >= 1:
                    h = c["h"]
                    if c["name"] == "grozs":
                        h *= fx.bump_scale("basket", 1.0, 0.25, 0.3)
                    g.sprite(self.ctx.image(c["name"] + ".png"), c["x"], c["y"], h=h,
                             anchor="midbottom", flip=c["flip"], alpha=c["alpha"])
            elif op == "text":
                scale = 2 if c["size"] >= 12 else 1
                if c.get("id") in ("score", "time"):
                    scale = fx.bump_scale(c["id"], scale)
                g.text(c["text"], round(c["x"]), round(c["y"]), c["color"],
                       scale=scale, align=c["align"], layer="hd")
