"""The shell: window, main loop and every screen between games."""
import math
import os
import random
import sys
import time
import traceback
import pygame

from . import font
from .contract import Context, Player, Result
from .crowd import Crowd
from .flow import Flow, start_level
from .frames import LO_W, LO_H
from .inputs import PlayerInput
from .loader import discover, GameError
from .lock import PlayerLock, IDLE, ENROLLING, ACTIVE, LOST, RELEASE, in_zone, join_pose
from .palette import pal
from .render import G
from .sound import Sound
from .store import Store, NAME_MAX

DWELL = 1.0            # seconds a hand must rest on a tile to pick it
LETTER_DWELL = 0.7

# Every word the shell shows. Latvian only; checked against the font at start.
T = {
    "arcade": "RĪGAS SPĒĻU ZĀLE",
    "join1": "NOSTĀJIES LAUKUMĀ",
    "join2": "UN PACEL ABAS ROKAS!",
    "hold": "TURI ROKAS AUGŠĀ",
    "no_games": "NAV NEVIENAS SPĒLES",
    "records": "REKORDI",
    "no_scores": "VĒL NAV REZULTĀTU",
    "hello": "SVEIKS, {name}!",
    "hello_guest": "SVEIKS, VIESI!",
    "not_me": "TAS NEESMU ES",
    "who": "KAS TU ESI?",
    "new_player": "JAUNS SPĒLĒTĀJS",
    "choose": "IZVĒLIES SPĒLI",
    "point": "RĀDI AR ROKU UN TURI",
    "record": "REKORDS: {s}",
    "best": "TAVS REKORDS: {s}",
    "forget": "AIZMIRSTI MANI",
    "forget_q": "DZĒST PROFILU UN REZULTĀTUS?",
    "yes": "JĀ",
    "no": "NĒ",
    "quit": "BEIGT",
    "try": "PAMĒĢINI",
    "good": "LABI!",
    "skip": "IZLAIST",
    "pause": "PAUZE",
    "return": "ATGRIEZIES LAUKUMĀ",
    "result": "REZULTĀTS",
    "new_record": "JAUNS REKORDS!",
    "place": "{n}. VIETA",
    "again": "VĒLREIZ",
    "other": "CITA SPĒLE",
    "enter_name": "IERAKSTI VĀRDU",
    "name_hint": "LAI TIKTU REKORDU TABULĀ",
    "erase": "DZĒST",
    "done": "GATAVS",
    "cancel": "ATCELT",
    "guest": "VIESIS",
    "error": "SPĒLES KĻŪDA",
    "back": "ATPAKAĻ",
    "wait": "MEKLĒJU SPĒLĒTĀJU...",
}
for _k, _v in T.items():
    assert not font.unsupported(_v.replace("{name}", "").replace("{s}", "").replace("{n}", "")), _k


class Tile:
    def __init__(self, tid, rect, label="", scale=1, kind="button"):
        self.id, self.rect, self.label, self.scale, self.kind = tid, pygame.Rect(rect), label, scale, kind


class Dwell:
    """Point-and-hold picking, used by every shell screen."""

    def __init__(self, tiles, hold=DWELL, delay=0.6):
        self.tiles, self.hold, self.delay = tiles, hold, delay
        self.hover, self.progress, self.age = None, 0.0, 0.0

    def update(self, dt, ptr, enter=False):
        self.age += dt
        hit = None
        if ptr is not None:
            for t in self.tiles:
                if t.rect.collidepoint(ptr.x, ptr.y):
                    hit = t.id
                    break
        if hit != self.hover:
            self.hover, self.progress = hit, 0.0
        if hit is None or self.age < self.delay:
            self.progress = 0.0
            return None
        if enter:
            self.progress = 0.0
            return hit
        self.progress += dt / self.hold
        if self.progress >= 1.0:
            self.progress = 0.0
            self.age = self.delay - 0.4            # brief rest before the next pick
            return hit
        return None


class App:
    def __init__(self, args, source):
        self.args = args
        self.source = source
        flags = pygame.FULLSCREEN if args.fullscreen else 0
        size = (0, 0) if args.fullscreen else args.window
        pygame.init()
        pygame.display.set_caption("Rīgas spēļu zāle")
        self.window = pygame.display.set_mode(size, flags)
        ww, wh = self.window.get_size()
        self.g = G(max(1, min(ww // LO_W, wh // LO_H)))
        self.sound = Sound(enabled=not args.mute, music=not getattr(args, "no_music", False))
        self.store = Store(args.data)
        every, self.errors = discover(args.games)
        for e in self.errors:
            print("game not loaded:", e, file=sys.stderr)
        self.specs = [s for s in every if not s.hidden]      # the menu
        self.direct = None
        if args.game:
            self.direct = next((s for s in every if s.id == args.game), None)
            if self.direct is None:
                raise SystemExit(f"game {args.game!r} not found or failed to load "
                                 f"(loaded: {[s.id for s in every]})")
        self.lock = PlayerLock(0, auto=bool(self.direct))
        self.ptr_inp = PlayerInput({})
        self.crowd = Crowd()
        self.recorder = None
        if args.record:
            from .sources.replay import Recorder
            self.recorder = Recorder(args.record)
        self.covers = {}
        self.player = None
        self.now = 0.0
        self.running = True
        self.overlay = False
        self.last_bodies = None
        self._cam_surfaces = {}
        self.ghosts = getattr(args, "ghosts", "menu")       # see-through people: menu / always / off
        self._ghost = None
        info = source.debug_info()
        # the debugging view opens by itself when asked for, or when the camera failed
        self.camview = bool(getattr(args, "debug", False) or (info and info.get("error")))
        self.enter = False
        self.typed = []
        self.last_body = None
        self.practiced = set()
        self.game = None
        self.fx = None
        self.spec = None
        self.inp = None
        self.dwell = None
        self.go("wait" if self.direct else "attract")

    # ------------------------------------------------------------------
    def go(self, state, **kw):
        if getattr(self, "state", None) == "play" and state != "play":
            self.sound.music_stop()
        self.state = state
        self.state_t = 0.0
        self.sv = kw                      # state variables
        self.dwell = None
        init = getattr(self, "enter_" + state, None)
        if init:
            init()

    def run(self):
        clock = pygame.time.Clock()
        last = time.perf_counter()
        while self.running:
            now = time.perf_counter()
            dt = min(0.05, now - last)
            last = now
            self.step(dt, pygame.event.get())
            pygame.display.flip()
            clock.tick(60)
        self.close()

    def close(self):
        if self.recorder:
            self.recorder.close()
        self.store.close()          # scores first: closing a camera library can crash
        self.source.close()
        pygame.quit()

    def step(self, dt, events=()):
        self.now += dt
        self.state_t += dt
        self.enter = False
        self.typed = []
        for e in events:
            if e.type == pygame.QUIT:
                self.running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    self.on_escape()
                    continue
                if e.key == pygame.K_F1:
                    self.overlay = not self.overlay
                    continue
                if e.key == pygame.K_F2:
                    self.camview = not self.camview
                    continue
                if e.key == pygame.K_F3:
                    self.ghosts = {"menu": "always", "always": "off", "off": "menu"}[self.ghosts]
                    continue
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.enter = True
                    continue
                if self.state == "name":
                    self.typed.append(e)
                    continue
            self.source.handle_event(e)
        if pygame.mouse.get_focused():
            self.source.set_mouse(*self.g.window_to_lo(self.window, pygame.mouse.get_pos()))
        frames = []
        self.source.hint(self.lock.state)
        for bf in self.source.poll(self.now):
            self.last_bodies = bf
            if self.recorder:
                self.recorder.write(bf)
            pf = self.lock.update(bf)
            if pf is not None:
                frames.append(pf)
                self.last_body = pf.body
            self.crowd.feed(bf, () if self.lock.state in (IDLE, ENROLLING) else (self.lock.track_id,))
        self.crowd.tick(dt)
        lock_events, self.lock.events = self.lock.events, []
        for ev in lock_events:
            self.mark(ev)
            if ev == "registered":
                self.on_registered()
            elif ev == "released":
                self.on_released()
        self.ptr_inp.tick(dt, frames)
        self.frames = frames
        self.g.begin()
        getattr(self, "do_" + self.state)(dt)
        if self.ghosts == "always" or (self.ghosts == "menu" and self.state not in ("play", "practice")):
            self.draw_ghosts()
        if self.state not in ("play", "practice", "attract", "wait"):
            self.draw_pointer()
        if self.overlay:
            self.draw_overlay()
        self.source.want_preview = self.camview
        if self.camview:
            self.draw_camview()
        self.g.present(self.window)

    def mark(self, kind, **data):
        """A note in the --record file, for the tuning tools."""
        if self.recorder:
            self.recorder.mark(kind, **data)

    def on_escape(self):
        if self.direct or self.state == "attract":
            self.running = False
        elif self.state in ("play", "practice", "result", "name", "forget", "error"):
            self.game = None
            self.go("menu")
        else:
            self.lock.release()

    # ---- player comes and goes -----------------------------------------
    def on_registered(self):
        self.practiced = set()
        if self.direct:
            self.player = Player(T["guest"], 0, None, True, None)
            self.start_game(self.direct, practice=self.args.practice)
            return
        m = self.lock.measures
        matches = self.store.match(m, self.lock.color)
        self.sound.play("coin")
        if not matches:
            self.player = Player(T["guest"], 0, None, True, None)
            self.go("hello", name=None)
        elif len(matches) == 1 or (matches[0][1] < 0.6 and matches[1][1] > matches[0][1] * 1.6):
            self.go("hello", name=matches[0][0]["name"], pid=matches[0][0]["id"],
                    others=[r for r, _ in matches[1:]])
        else:
            self.go("who", rows=[r for r, _ in matches])

    def accept_profile(self, row_id, name):
        self.store.seen(row_id, self.lock.measures, self.lock.color)
        self.player = Player(name, 0, None, False, row_id)

    def on_released(self):
        if self.state == "play" and self.game is not None:
            try:
                res = self.game.abort()
            except Exception:
                traceback.print_exc()
                res = None
            if isinstance(res, Result):
                self.save_round(res)
        self.game = None
        self.player = None
        if self.direct:
            self.go("wait")
        else:
            self.go("attract")

    # ---- small drawing helpers -------------------------------------------
    def cover(self, spec):
        if spec.id not in self.covers:
            img = None
            if spec.cover:
                try:
                    img = pygame.image.load(spec.cover).convert_alpha()
                except pygame.error:
                    img = None
            self.covers[spec.id] = img
        return self.covers[spec.id]

    def draw_cover(self, spec, rect, lit=False):
        g = self.g
        img = self.cover(spec)
        if img is not None:
            g.sprite(img, rect.x, rect.y, h=rect.h, anchor="topleft")
        else:
            pygame.draw.rect(g.lo, pal.tram, rect)
            words = spec.title.split()
            for i, w in enumerate(words):
                g.text(w[:7], rect.centerx, rect.y + 8 + i * 12, pal.plaster, align="center")
        pygame.draw.rect(g.lo, pal.amber if lit else pal.balsam, rect.inflate(4, 4), 2)

    def draw_tiles(self):
        g, d = self.g, self.dwell
        for t in d.tiles:
            lit = d.hover == t.id
            if t.kind == "button":
                pygame.draw.rect(g.lo, pal.amber if lit else pal.tram, t.rect)
                pygame.draw.rect(g.lo, pal.balsam, t.rect, 1)
                g.text(t.label, t.rect.centerx, t.rect.centery - 6 * t.scale + 1,
                       pal.balsam if lit else pal.plaster, scale=t.scale, align="center")
            if lit and d.progress > 0:
                w = int(t.rect.w * min(1.0, d.progress))
                pygame.draw.rect(g.lo, pal.carmine, (t.rect.x, t.rect.bottom - 3, w, 3))

    def draw_pointer(self):
        p = self.ptr_inp.pointer()
        if not p.tracked:
            return
        g = self.g
        k = g.scale
        x, y = round(p.x * k), round(p.y * k)
        pygame.draw.circle(g.hd, pal.balsam, (x, y), 3 * k)
        pygame.draw.circle(g.hd, pal.amber, (x, y), 2 * k)
        pygame.draw.circle(g.hd, pal.plaster, (x - k // 2, y - k // 2), max(1, k // 2))

    def backdrop(self, title=None):
        g = self.g
        g.lo.fill(pal.daugava)
        for i in range(0, LO_W, 16):                      # a far skyline of plain blocks
            h = 18 + (i * 37 % 29)
            pygame.draw.rect(g.lo, pal.dark(pal.daugava, 0.35), (i, LO_H - 34 - h, 15, h + 34))
        pygame.draw.rect(g.lo, pal.balsam, (0, LO_H - 14, LO_W, 14))
        if title:
            g.text(title, LO_W / 2, 6, pal.amber, scale=2, align="center", shadow=pal.balsam)
        if self.player and self.state not in ("attract", "wait"):
            g.text(self.player.name, LO_W - 4, LO_H - 12, pal.concrete, align="right")

    def board_lines(self, spec, x, y, limit=5, mark=None):
        g = self.g
        rows = self.store.board(spec.id, spec.rules, "1p", limit)
        if not rows:
            g.text(T["no_scores"], x, y, pal.concrete)
            return
        for i, r in enumerate(rows):
            c = pal.amber if mark is not None and r["id"] == mark else pal.plaster
            g.text(f"{i + 1}. {r['name']}", x, y + i * 12, c)
            g.text(spec.format_score(r["score"]), x + 150, y + i * 12, c, align="right")

    # ---- attract and joining ---------------------------------------------
    def do_attract(self, dt):
        g = self.g
        self.backdrop(T["arcade"])
        if not self.specs:
            g.text(T["no_games"], LO_W / 2, 80, pal.carmine, align="center")
        else:
            spec = self.specs[int(self.state_t / 5) % len(self.specs)]
            self.draw_cover(spec, pygame.Rect(22, 34, 72, 96))
            g.text(spec.title, 106, 36, pal.plaster)
            g.text(T["records"], 106, 50, pal.amber)
            self.board_lines(spec, 106, 64)
        if self.lock.state == ENROLLING:
            self.draw_bar(T["hold"], self.lock.progress)
        elif int(self.state_t * 2) % 3:
            g.text(T["join1"], LO_W / 2, 140, pal.plaster, align="center", shadow=pal.balsam)
            g.text(T["join2"], LO_W / 2, 152, pal.plaster, align="center", shadow=pal.balsam)

    def draw_bar(self, label, frac):
        g = self.g
        g.text(label, LO_W / 2, 138, pal.amber, align="center", shadow=pal.balsam)
        pygame.draw.rect(g.lo, pal.balsam, (80, 153, 160, 10))
        pygame.draw.rect(g.lo, pal.amber, (82, 155, int(156 * max(0.0, min(1.0, frac))), 6))

    def do_wait(self, dt):
        self.backdrop(self.direct.title)
        self.g.text(T["wait"], LO_W / 2, 84, pal.plaster, align="center")

    def enter_hello(self):
        if self.sv.get("name"):
            self.dwell = Dwell([Tile("no", (100, 120, 120, 20), T["not_me"])])

    def do_hello(self, dt):
        g = self.g
        self.backdrop()
        name = self.sv.get("name")
        if not name:
            g.text(T["hello_guest"], LO_W / 2, 70, pal.plaster, scale=2, align="center", shadow=pal.balsam)
            if self.state_t > 1.4:
                self.go("menu")
            return
        g.text(T["hello"].format(name=name), LO_W / 2, 60, pal.plaster, scale=2,
               align="center", shadow=pal.balsam)
        left = max(0.0, 1.0 - self.state_t / 3.5)
        pygame.draw.rect(g.lo, pal.amber, (100, 104, int(120 * left), 3))
        pick = self.dwell.update(dt, self.ptr_inp.pointer())
        self.draw_tiles()
        if pick == "no":
            others = self.sv.get("others") or []
            if others:
                self.go("who", rows=others)
            else:
                self.player = Player(T["guest"], 0, None, True, None)
                self.go("menu")
        elif self.state_t > 3.5 or self.enter:
            self.accept_profile(self.sv["pid"], name)
            self.go("menu")

    def enter_who(self):
        rows = self.sv["rows"]
        tiles = [Tile(("p", r["id"], r["name"]), (90, 44 + i * 26, 140, 22), r["name"])
                 for i, r in enumerate(rows)]
        tiles.append(Tile("new", (90, 44 + len(rows) * 26, 140, 22), T["new_player"]))
        self.dwell = Dwell(tiles)

    def do_who(self, dt):
        self.backdrop(T["who"])
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), self.enter)
        self.draw_tiles()
        if pick == "new":
            self.player = Player(T["guest"], 0, None, True, None)
            self.go("menu")
        elif pick:
            self.accept_profile(pick[1], pick[2])
            self.go("menu")

    # ---- menu --------------------------------------------------------------
    def enter_menu(self):
        n = max(1, len(self.specs))
        w, h, gap = 48, 64, 5
        if n > 6:
            w, h, gap = 36, 48, 4
        total = n * w + (n - 1) * gap
        x0 = (LO_W - total) // 2
        tiles = [Tile(("game", i), (x0 + i * (w + gap), 34, w, h), kind="cover")
                 for i in range(len(self.specs))]
        if self.player and not self.player.guest:
            tiles.append(Tile("forget", (40, 146, 110, 18), T["forget"]))
        tiles.append(Tile("quit", (210, 146, 70, 18), T["quit"]))
        self.dwell = Dwell(tiles)

    def do_menu(self, dt):
        g = self.g
        self.backdrop(T["choose"])
        if self.player is None:
            self.go("attract")
            return
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), self.enter)
        for t in self.dwell.tiles:
            if t.kind == "cover":
                self.draw_cover(self.specs[t.id[1]], t.rect, lit=self.dwell.hover == t.id)
        self.draw_tiles()
        hov = self.dwell.hover
        if isinstance(hov, tuple):
            spec = self.specs[hov[1]]
            g.text(spec.title, LO_W / 2, 106, pal.plaster, align="center", shadow=pal.balsam)
            rec = self.store.record(spec.id, spec.rules)
            line = T["record"].format(s=spec.format_score(rec)) if rec is not None else T["no_scores"]
            g.text(line, LO_W / 2, 118, pal.amber, align="center")
            pb = self.store.personal_best(self.player.profile_id, spec.id, spec.rules)
            if pb is not None:
                g.text(T["best"].format(s=spec.format_score(pb)), LO_W / 2, 130, pal.verdigris,
                       align="center")
        else:
            g.text(T["point"], LO_W / 2, 112, pal.concrete, align="center")
        if not self.specs:
            g.text(T["no_games"], LO_W / 2, 60, pal.carmine, align="center")
        if pick == "quit":
            self.lock.release()
        elif pick == "forget":
            self.go("forget")
        elif pick:
            self.sound.play("blip")
            self.start_game(self.specs[pick[1]], practice=True)

    def enter_forget(self):
        self.dwell = Dwell([Tile("yes", (70, 90, 70, 22), T["yes"]),
                            Tile("no", (180, 90, 70, 22), T["no"])])

    def do_forget(self, dt):
        self.backdrop(T["forget"])
        self.g.text(T["forget_q"], LO_W / 2, 60, pal.plaster, align="center")
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), False)
        self.draw_tiles()
        if pick == "yes":
            self.store.forget(self.player.profile_id)
            self.player = Player(T["guest"], 0, None, True, None)
            self.go("menu")
        elif pick == "no":
            self.go("menu")

    # ---- practice and play -------------------------------------------------
    def start_game(self, spec, practice=False):
        self.spec = spec
        try:
            self.inp = PlayerInput(spec.actions())
        except GameError as e:
            self.fail(str(e))
            return
        if practice and spec.practice and spec.id not in self.practiced:
            self.go("practice", i=0, done_t=None)
        else:
            self.begin_round()

    def begin_round(self):
        spec = self.spec
        self.practiced.add(spec.id)
        seed = self.args.seed if self.args.seed is not None else random.randrange(1 << 30)
        self.player.best = self.store.personal_best(self.player.profile_id, spec.id, spec.rules)
        m = self.lock.measures
        self.player.height = m["height"] if m else None
        flow = Flow(start_level(self.store.skill(self.player.profile_id, spec.id, spec.rules),
                                self.player.height))
        ctx = Context(spec, [self.player], self.store.record(spec.id, spec.rules),
                      seed, random.Random(seed), self.sound, flow=flow)
        self.flow = flow
        self.inp.reset()
        self.inp.crowd = self.crowd
        self.mark("round", game=spec.id, seed=seed, flow=round(flow.level, 3))
        self.round_seed = seed
        self.round_t = 0.0
        try:
            self.game = spec.load()()
            self.game.start(ctx)
        except Exception as e:
            self.fail(f"{type(e).__name__}: {e}")
            return
        self.fx = ctx.fx
        self.held_frames = []
        self.go("play")
        self.sound.music(spec.music, spec.id)

    def fail(self, msg):
        traceback.print_exc()
        print("game error:", msg, file=sys.stderr)
        self.game = None
        self.go("error", msg=msg)

    def do_error(self, dt):
        self.backdrop(T["error"])
        if self.dwell is None:
            self.dwell = Dwell([Tile("back", (120, 130, 80, 20), T["back"])])
        self.g.text(self.spec.title if self.spec else "", LO_W / 2, 50, pal.plaster, align="center")
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), self.enter)
        self.draw_tiles()
        if pick:
            if self.direct:
                self.running = False
            else:
                self.go("menu")

    def do_practice(self, dt):
        g, spec = self.g, self.spec
        self.inp.tick(dt, self.frames)
        self.backdrop(T["try"])
        i = self.sv["i"]
        name = spec.practice[i]
        prompt = spec.strings.get("practice." + name, name)
        g.text(spec.title, LO_W / 2, 34, pal.concrete, align="center")
        g.text(prompt, LO_W / 2, 70, pal.plaster, scale=2 if font.text_width(prompt, 2) < 300 else 1,
               align="center", shadow=pal.balsam)
        for k in range(len(spec.practice)):
            c = pal.verdigris if k < i else pal.amber if k == i else pal.concrete
            pygame.draw.rect(g.lo, c, (LO_W / 2 - len(spec.practice) * 7 + k * 14, 112, 10, 6))
        a = self.inp.actions[name]
        if self.sv["done_t"] is None:
            if a.fired or a.down or self.enter:
                self.sv["done_t"] = self.state_t
                self.sound.play("hit")
            elif self.state_t > 8.0:
                self.sv["done_t"] = self.state_t
        else:
            g.text(T["good"], LO_W / 2, 126, pal.verdigris, scale=2, align="center")
            if self.state_t - self.sv["done_t"] > 0.6:
                if i + 1 < len(spec.practice):
                    self.go("practice", i=i + 1, done_t=None)
                else:
                    self.begin_round()
                return
        self.draw_puppet(LO_W - 44, 150, 0.55)

    def do_play(self, dt):
        g = self.g
        paused = self.lock.state != ACTIVE and self.spec.on_lost == "pause"
        res = None
        fx = self.fx
        try:
            if not paused:
                self.round_t += dt
                fx.update(dt)
                if fx.frozen:                # hit-stop: the game holds still for a beat,
                    self.held_frames += self.frames      # and no move made meanwhile is lost
                else:
                    self.inp.tick(dt, self.held_frames + self.frames)
                    self.held_frames = []
                    res = self.game.update(dt, self.inp)
            self.game.draw(g)
            fx.draw(g)
        except Exception as e:
            self.fail(f"{type(e).__name__}: {e}")
            return
        self.sound.music_volume(0.3 if paused else 1.0)
        if paused:
            left = max(0, int(RELEASE - self.lock.away + 0.99))
            pygame.draw.rect(g.hd, (20, 14, 22, 190), g.hd.get_rect())
            g.text(T["pause"], LO_W / 2, 56, pal.amber, scale=3, align="center", layer="hd")
            g.text(T["return"], LO_W / 2, 100, pal.plaster, align="center", layer="hd")
            g.text(str(left), LO_W / 2, 118, pal.plaster, scale=2, align="center", layer="hd")
        if res is not None:
            if not isinstance(res, Result):
                self.fail("update must return None or rbg.Result")
                return
            self.finish(res)

    def save_round(self, res):
        spec, p = self.spec, self.player
        flow = getattr(self, "flow", None)
        if flow is not None and flow.used:
            self.store.set_skill(p.profile_id, spec.id, spec.rules, flow.level)
        self.mark("result", game=spec.id, score=int(res.score), t_round=round(self.round_t, 2),
                  **({"flow": round(flow.level, 3)} if flow is not None and flow.used else {}))
        return self.store.add_round(
            spec.id, spec.rules, "1p", int(res.score), p.profile_id,
            None if p.guest else p.name, res.detail, res.title, self.round_t, self.round_seed)

    def finish(self, res):
        spec = self.spec
        old = self.store.record(spec.id, spec.rules)
        rid = self.save_round(res)
        self.game = None
        new_record = old is None or int(res.score) > old
        self.sound.play("fanfare" if new_record else "coin")
        self.go("result", res=res, rid=rid, new_record=new_record)

    # ---- result and name entry ---------------------------------------------
    def enter_result(self):
        tiles = [Tile("again", (14, 150, 70, 20), T["again"])]
        if not self.direct:
            tiles.append(Tile("other", (90, 150, 84, 20), T["other"]))
        tiles.append(Tile("quit", (180, 150, 50, 20), T["quit"]))
        if self.player.guest and not self.direct:
            tiles.append(Tile("name", (14, 124, 150, 20), T["enter_name"]))
        self.dwell = Dwell(tiles, delay=1.2)

    def do_result(self, dt):
        g, spec, res = self.g, self.spec, self.sv["res"]
        self.backdrop(T["result"])
        g.text(spec.title, 14, 30, pal.concrete)
        g.text(spec.format_score(int(res.score)), 14, 44, pal.plaster, scale=3, shadow=pal.balsam)
        y = 84
        if res.title:
            g.text(res.title, 14, y, pal.amber)
            y += 12
        place = self.store.place(self.sv["rid"])
        if not self.player.guest or place <= 10:
            if self.sv["new_record"] and int(self.state_t * 3) % 2:
                g.text(T["new_record"], 14, y, pal.carmine, shadow=pal.plaster)
            elif not self.sv["new_record"]:
                g.text(T["place"].format(n=place), 14, y, pal.verdigris)
        if self.player.guest and not self.direct:
            g.text(T["name_hint"], 170, 130, pal.concrete)
        g.text(T["records"], 196, 30, pal.amber)
        rows = self.store.board(spec.id, spec.rules, "1p", 6)
        for i, r in enumerate(rows):
            c = pal.amber if r["id"] == self.sv["rid"] else pal.plaster
            g.text(f"{i + 1}.{r['name']}", 196, 44 + i * 12, c)
            g.text(spec.format_score(r["score"]), 314, 44 + i * 12, c, align="right")
        if not rows:
            g.text(T["no_scores"], 196, 44, pal.concrete)
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), False)
        self.draw_tiles()
        if pick == "again":
            self.start_game(spec)
        elif pick == "other":
            self.go("menu")
        elif pick == "name":
            self.go("name", res=res, rid=self.sv["rid"], new_record=self.sv["new_record"], name="")
        elif pick == "quit":
            if self.direct:
                self.running = False
            else:
                self.lock.release()

    def enter_name(self):
        tiles = []
        letters = font.LATVIAN_ALPHABET
        cols, w, h = 11, 26, 22
        x0 = (LO_W - cols * w) // 2
        for i, ch in enumerate(letters):
            tiles.append(Tile(("ch", ch), (x0 + (i % cols) * w, 62 + (i // cols) * h, w - 2, h - 2), ch))
        tiles.append(Tile("erase", (30, 134, 70, 20), T["erase"]))
        tiles.append(Tile("done", (125, 134, 70, 20), T["done"]))
        tiles.append(Tile("cancel", (220, 134, 70, 20), T["cancel"]))
        self.dwell = Dwell(tiles, hold=LETTER_DWELL)

    def do_name(self, dt):
        g = self.g
        self.backdrop(T["enter_name"])
        name = self.sv["name"]
        for e in self.typed:
            if e.key == pygame.K_BACKSPACE:
                name = name[:-1]
            elif e.unicode and e.unicode.upper() in font.LATVIAN_ALPHABET and len(name) < NAME_MAX:
                name += e.unicode.upper()
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), False)
        if isinstance(pick, tuple) and len(name) < NAME_MAX:
            name += pick[1]
            self.sound.play("blip")
        elif pick == "erase":
            name = name[:-1]
        self.sv["name"] = name
        cursor = "_" if int(self.state_t * 2) % 2 and len(name) < NAME_MAX else ""
        g.text(name + cursor, LO_W / 2, 30, pal.plaster, scale=2, align="center", shadow=pal.balsam)
        self.draw_tiles()
        back = dict(res=self.sv["res"], rid=self.sv["rid"], new_record=self.sv["new_record"])
        if pick == "cancel":
            self.go("result", **back)
        elif (pick == "done" or self.enter) and name:
            row = self.store.profile_by_name(name)
            if row is not None:
                pid = row["id"]
                self.store.seen(pid, self.lock.measures, self.lock.color)
            else:
                pid = self.store.create_profile(name, self.lock.measures, self.lock.color)
            self.store.claim_round(self.sv["rid"], pid, name)
            self.player = Player(name, 0, None, False, pid)
            self.sound.play("coin")
            self.go("result", **back)

    # ---- tuning overlay ------------------------------------------------------
    BONES = [("l_shoulder", "r_shoulder"), ("l_hip", "r_hip"), ("l_shoulder", "l_hip"),
             ("r_shoulder", "r_hip"), ("l_shoulder", "l_elbow"), ("l_elbow", "l_wrist"),
             ("r_shoulder", "r_elbow"), ("r_elbow", "r_wrist"), ("l_hip", "l_knee"),
             ("l_knee", "l_ankle"), ("r_hip", "r_knee"), ("r_knee", "r_ankle")]

    def draw_puppet(self, cx, floor_y, zoom=0.5):
        """The tracked skeleton, small, feet at (cx, floor_y) in lo units."""
        b, base = self.last_body, self.lock.base
        if b is None or base is None or self.lock.state != ACTIVE:
            return
        g, k = self.g, self.g.scale
        s = zoom * 100 / max(0.5, base.height)             # lo units per metre

        def pt(n):
            x, y, _ = b.joints[n]
            return (round((cx + (x - base.spot_x) * s) * k), round((floor_y - (y - base.ankle_y) * s) * k))

        for a, c in self.BONES:
            if a in b.joints and c in b.joints:
                pygame.draw.line(g.hd, pal.plaster, pt(a), pt(c), max(1, k // 2))
        if "nose" in b.joints:
            pygame.draw.circle(g.hd, pal.plaster, pt("nose"), 2 * k)
        for n, c in (("l_wrist", pal.verdigris), ("r_wrist", pal.amber)):
            if n in b.joints:
                pygame.draw.circle(g.hd, c, pt(n), k)

    # ---- see-through people ---------------------------------------------------
    GHOST_FLOOR = LO_H - 8          # where feet stand, lo units
    GHOST_M = 46                    # lo units per metre for someone 2.5 m from the camera
    GHOST_SPREAD = 1.5              # sideways steps are drawn wider than life, to fill the screen
    GHOST_ALPHA = 96

    def ghost_points(self, b):
        """Screen points (lo units) for one body, as in a mirror: your right
        hand is on the right. Nearer people are drawn bigger and lower."""
        z = b.hip[2] if b.has("l_hip", "r_hip") else 2.5
        s = self.GHOST_M * max(0.75, min(1.35, 2.5 / max(0.5, z)))
        base = self.lock.base
        if base is not None and b.track_id == self.lock.track_id and self.lock.state == ACTIVE:
            floor = base.ankle_y                       # so a jump leaves the ground
        else:
            ys = [b.joints[n][1] for n in ("l_ankle", "r_ankle") if n in b.joints]
            floor = min(ys) if ys else min(v[1] for v in b.joints.values())
        return s, {n: (LO_W / 2 + x * s * self.GHOST_SPREAD, self.GHOST_FLOOR - (y - floor) * s)
                   for n, (x, y, _) in b.joints.items()}

    def _ease_ghost(self, tid, p):
        """The camera gives 25 to 30 pictures a second, the screen 60. Ease each point
        toward its newest place so a figure glides instead of stepping and trembling."""
        store = self.__dict__.setdefault("_ghost_ease", {})
        now = self.now
        last_t, prev = store.get(tid, (None, {}))
        if last_t is None or now - last_t > 0.3:
            out = dict(p)
        else:
            k = 1.0 - math.exp(-(now - last_t) * 22.0)
            out = {n: (prev[n][0] + (x - prev[n][0]) * k, prev[n][1] + (y - prev[n][1]) * k)
                   if n in prev else (x, y) for n, (x, y) in p.items()}
        store[tid] = (now, out)
        if len(store) > 20:
            for k2 in [k2 for k2, v in store.items() if now - v[0] > 1.0]:
                del store[k2]
        return out

    def draw_ghosts(self):
        """Everyone the camera sees, as flat see-through figures over the screen.
        The registered player is amber, someone joining is green, the rest grey."""
        bodies = self.last_bodies.bodies if self.last_bodies else []
        if not bodies:
            return
        g, k = self.g, self.g.scale
        if self._ghost is None:
            self._ghost = pygame.Surface((LO_W, LO_H), pygame.SRCALPHA, 32)
        locked = self.lock.track_id if self.lock.state in (ACTIVE, LOST, ENROLLING) else None

        def depth(b):
            return -(b.hip[2] if b.has("l_hip", "r_hip") else 9.0)

        for b in sorted(bodies, key=lambda b: (b.track_id == locked, depth(b))):    # player on top
            if len(b.joints) < 4:
                continue
            if b.track_id == locked:
                col = pal.verdigris if self.lock.state == ENROLLING else pal.amber
            else:
                col = pal.concrete
            s, p = self.ghost_points(b)
            p = self._ease_ghost(b.track_id, p)
            surf = self._ghost
            surf.fill((0, 0, 0, 0))
            limb = max(3, round(0.11 * s))
            for a, c in self.BONES:
                if a in p and c in p:
                    pygame.draw.line(surf, col, p[a], p[c], limb)
                    pygame.draw.circle(surf, col, p[c], limb // 2)
            if all(n in p for n in ("l_shoulder", "r_shoulder", "r_hip", "l_hip")):
                pygame.draw.polygon(surf, col, [p["l_shoulder"], p["r_shoulder"], p["r_hip"], p["l_hip"]])
            if "nose" in p:
                pygame.draw.circle(surf, col, p["nose"], max(3, round(0.12 * s)))
            for n in ("l_wrist", "r_wrist"):
                if n in p:
                    pygame.draw.circle(surf, col, p[n], max(2, round(0.06 * s)))
            big = pygame.transform.scale(surf, (LO_W * k, LO_H * k))
            big.set_alpha(self.GHOST_ALPHA)
            g.hd.blit(big, (0, 0))

    def draw_overlay(self):
        g = self.g
        pygame.draw.rect(g.hd, (20, 14, 22, 170), (0, 0, 104 * g.scale, LO_H * g.scale))
        g.text(self.lock.state, 3, 2, pal.amber, layer="hd")
        self.draw_puppet(52, 172, 0.7)
        inp = self.inp if self.state in ("play", "practice") and self.inp else None
        if inp:
            for i, (name, a) in enumerate(inp.actions.items()):
                y = 16 + i * 13
                c = pal.carmine if a.fired else pal.amber if a.is_on else pal.plaster
                g.text(name[:10], 3, y, c, layer="hd")
                pygame.draw.rect(g.hd, pal.concrete, (66 * g.scale, (y + 4) * g.scale, 34 * g.scale, 4 * g.scale), 1)
                pygame.draw.rect(g.hd, c, (66 * g.scale, (y + 4) * g.scale,
                                           int(34 * g.scale * max(0.0, min(1.0, a.level))), 4 * g.scale))

    # ---- camera debugging view (F2) ------------------------------------------
    CAM_T = {"title": "KAMERAS SKATS", "colour": "KRĀSA", "depth": "DZIĻUMS",
             "no_picture": "NAV ATTĒLA", "no_depth": "NAV DZIĻUMA", "keyboard": "TASTATŪRA",
             "failed": "KAMERA NAV ATVĒRTA", "see_terminal": "PILNS TEKSTS IR TERMINĀLĪ",
             "bodies": "ĶERMEŅI", "none": "NEVIENA", "in_zone": "LAUKUMĀ", "out": "ĀRPUS",
             "hands": "ROKAS AUGŠĀ", "player": "SPĒLĒTĀJS", "close": "F2 AIZVER"}

    def _cam_picture(self, key, data, rect):
        """Blit raw RGB bytes into a panel on the hd layer."""
        g, k = self.g, self.g.scale
        raw, size = data
        img = pygame.image.frombuffer(raw, size, "RGB")
        img = pygame.transform.scale(img, (rect.w * k, rect.h * k))
        img = pygame.transform.flip(img, True, False)          # mirrored, like the games
        g.hd.blit(img, (rect.x * k, rect.y * k))

    def draw_camview(self):
        g, k, C = self.g, self.g.scale, self.CAM_T
        info = self.source.debug_info() or {}
        hd = g.hd
        pygame.draw.rect(hd, (*pal.balsam, 255), hd.get_rect())

        def text(s, x, y, c=pal.plaster, **kw):
            g.text(s, x, y, c, layer="hd", **kw)

        text(C["title"], 6, 3, pal.amber)
        text(C["close"], LO_W - 6, 3, pal.concrete, align="right")
        left, right = pygame.Rect(6, 17, 152, 114), pygame.Rect(162, 17, 152, 114)
        for rect, key, label, missing in ((left, "image", C["colour"], C["no_picture"]),
                                          (right, "depth", C["depth"], C["no_depth"])):
            pygame.draw.rect(hd, pal.dark(pal.daugava, 0.5),
                             (rect.x * k, rect.y * k, rect.w * k, rect.h * k))
            if info.get(key):
                self._cam_picture(key, info[key], rect)
            else:
                text(missing, rect.centerx, rect.centery - 6, pal.concrete, align="center")
            text(label, rect.x + 2, rect.y + 1, pal.amber, shadow=pal.balsam)
            pygame.draw.rect(hd, pal.concrete, (rect.x * k, rect.y * k, rect.w * k, rect.h * k), 1)
        # what the pose model found, drawn on both pictures; the locked player in amber
        locked = self.lock.track_id if self.lock.state in (ACTIVE, LOST, ENROLLING) else None
        for pid, pts in info.get("dets") or []:
            c = pal.amber if pid == locked else pal.plaster
            for rect in (left, right):
                def at(n, rect=rect):
                    x, y = pts[n]
                    return (round((rect.x + (1.0 - x) * rect.w) * k), round((rect.y + y * rect.h) * k))
                for a, b in self.BONES:
                    if a in pts and b in pts:
                        pygame.draw.line(hd, c, at(a), at(b), max(1, k // 2))
                for n in pts:
                    pygame.draw.circle(hd, c, at(n), max(1, k // 2))
                if "nose" in pts:
                    p = at("nose")
                    g.text(str(pid), p[0] / k + 3, p[1] / k - 12, c, layer="hd", shadow=pal.balsam)
        # status lines
        y = 134
        kind = info.get("kind") or (C["keyboard"] if self.source.name == "keyboard" else self.source.name)
        line = str(kind)
        if info.get("stream"):
            line += "  " + info["stream"]
        if info.get("device"):
            line += "  " + str(info["device"])
        if info.get("fps"):
            line += f"  {info['fps']:.0f}/S"
        text(line, 6, y, pal.verdigris)
        text(f"{self.lock.state}", LO_W - 6, y, pal.amber, align="right")
        y += 11
        if info.get("timing"):
            text(str(info["timing"]), 6, y, pal.concrete)
            y += 11
        if info.get("error"):
            text(C["failed"], 6, y, pal.carmine)
            y += 11
            words, row, rows = str(info["error"]).split(), "", []
            for w in words:
                if len(row) + len(w) + 1 > 51:
                    rows.append(row)
                    row = w
                else:
                    row = (row + " " + w).strip()
            rows.append(row)
            for r in rows[:2]:
                text(r, 6, y, pal.plaster)
                y += 11
            return
        bodies = self.last_bodies.bodies if self.last_bodies else []
        if not bodies:
            text(f"{C['bodies']}: {C['none']}", 6, y, pal.concrete)
            return
        for b in bodies[:3]:
            if not b.has("l_hip", "r_hip"):
                continue
            hx, _, hz = b.hip
            parts = [f"ID {b.track_id}", f"X {hx:+.2f}", f"Z {hz:.2f}"]
            if b.complete:
                parts.append(C["in_zone"] if in_zone(b) else C["out"])
                if join_pose(b):
                    parts.append(C["hands"])
            if b.track_id == locked:
                parts.append(C["player"])
            text(" ".join(parts), 6, y, pal.amber if b.track_id == locked else pal.plaster)
            y += 11
