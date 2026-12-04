"""The shell: window, main loop and every screen between games."""
import math
import os
import random
import sys
import time
import traceback
import pygame

from . import font, ui
from .contract import Context, Player, Result
from .crowd import Crowd
from .demo import DemoReel, Tape
from .journal import Journal
from .flow import Flow, start_level
from .frames import LO_W, LO_H
from .inputs import PlayerInput
from .juice import FX
from .loader import discover, GameError
from .moments import Moments, pick as pick_moment
from .lock import PlayerLock, IDLE, ENROLLING, ACTIVE, LOST, RELEASE, ZONE, ZONE2_HALF_WIDTH, in_zone, join_pose, place, with_hands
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
    "join": "NOSTĀJIES LAUKUMĀ UN PACEL ABAS ROKAS!",
    "raise": "PACEL ROKAS!",
    "closer": "NĀC TUVĀK!",
    "back_up": "PAKĀP ATPAKAĻ!",
    "middle": "NĀC UZ VIDU!",
    "hold_on": "TURI!",
    "do_this": "DARI TĀ!",
    "you": "TU",
    "skip_in": "IZLAIŽU...",
    "now_you": "TAGAD TU!",
}
# Names offered on the name screen: Riga creatures and things, at most 8 letters
NICKNAMES = ["ZAĶIS", "BALODIS", "PĪLĪTE", "SĒNĪTE", "KAIJA", "LĀCIS", "VĀVERE", "EZĪTIS",
             "BITE", "DZENIS", "STĀRĶIS", "LAPSA", "KAĶIS", "ŠPROTE", "BRĒTLIŅA", "KĻAVA",
             "OZOLS", "MAIZĪTE", "GAILIS", "RUPUCIS", "SPĀRE", "GULBIS", "ALNIS", "BEBRS"]
T["suggest"] = "IETEIKT"
T["today"] = "ŠODIEN: {s}"
T["leave"] = "LAI BEIGTU, AIZEJ PROM"
T["to_record"] = "LĪDZ REKORDAM: {s}"
T["new_best"] = "TAVS LABĀKAIS!"
T["to_best"] = "LĪDZ TAVAM LABĀKAJAM: {s}"
T["visit"] = "{n}. APMEKLĒJUMS"
T["join2p"] = "PACEL ROKAS: SPĒLĒ LĪDZI!"
T["for_two"] = "DIVATĀ"
T["make_room"] = "CITI GAIDA RINDĀ!"
T["once_more"] = "VĒLREIZ!"
T["hit"] = "HITS!"
T["new"] = "JAUNA!"
T["see_feet"] = "ATKĀP, LAI KAMERA REDZ TAVUS CEĻUS!"
T["too_near"] = "ATKĀP TĀLĀK NO KAMERAS!"
T["too_far"] = "NĀC TUVĀK KAMERAI!"
T["to_middle"] = "NOSTĀJIES PA VIDU!"
T["over"] = "SPĒLES BEIGAS"
T["go"] = "AIZIET!"
for _k, _v in T.items():
    assert not font.unsupported(_v.replace("{name}", "").replace("{s}", "").replace("{n}", "")), _k


def wrap_prompt(text, width=LO_W - 8, scale=2):
    """A move prompt stays big enough to read from 3 m: when it is too wide for one
    line it breaks in two (after a colon if there is one, else at the space nearest
    the middle) rather than shrinking."""
    if font.text_width(text, scale) <= width or " " not in text:
        return [text]
    if ": " in text:
        a, b = text.split(": ", 1)
        if font.text_width(a + ":", scale) <= width and font.text_width(b, scale) <= width:
            return [a + ":", b]
    spaces = [k for k, ch in enumerate(text) if ch == " "]
    k = min(spaces, key=lambda k: abs(k - len(text) / 2))
    return [text[:k], text[k + 1:]]


class Tile:
    def __init__(self, tid, rect, label="", scale=1, kind="button"):
        self.id, self.rect, self.label, self.scale, self.kind = tid, pygame.Rect(rect), label, scale, kind


class Dwell:
    """Point-and-hold picking, used by every shell screen.

    A hand seen by a camera trembles. So the tile being held keeps the hand a
    little past its edge (STICK lo units), and a hand that slips off for less
    than GRACE seconds pauses the fill instead of starting it again."""

    STICK = 6
    GRACE = 0.3

    def __init__(self, tiles, hold=DWELL, delay=0.6):
        self.tiles, self.hold, self.delay = tiles, hold, delay
        self.hover, self.progress, self.age = None, 0.0, 0.0
        self.off = 0.0                       # seconds the hand has been off the held tile

    def tile(self, tid):
        return next((t for t in self.tiles if t.id == tid), None)

    def update(self, dt, ptr, enter=False):
        self.age += dt
        hit = None
        if ptr is not None:
            held = self.tile(self.hover) if self.hover is not None else None
            if held is not None and held.rect.inflate(self.STICK * 2, self.STICK * 2).collidepoint(ptr.x, ptr.y):
                hit = held.id
            else:
                for t in self.tiles:
                    if t.rect.collidepoint(ptr.x, ptr.y):
                        hit = t.id
                        break
        if hit is None and self.hover is not None and self.off + dt < self.GRACE:
            self.off += dt                    # slipped off for a moment: hold the fill
            return None
        self.off = 0.0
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
        pygame.init()
        pygame.display.set_caption("Rīgas spēļu zāle")
        self.window = None
        if args.fullscreen:
            # full screen on the chosen display (the biggest one unless --display says);
            # on a big display draw at a size the processor fills 60 times a second
            # and let the graphics card enlarge it to the whole screen
            from .render import pick_render_scale, pick_display
            try:
                sizes = pygame.display.get_desktop_sizes()
                d = pick_display(sizes, getattr(args, "display", None))
                scale, gpu = pick_render_scale(sizes[d], getattr(args, "render_scale", None) or 4)
                if gpu:
                    self.window = pygame.display.set_mode((LO_W * scale, LO_H * scale),
                                                          pygame.FULLSCREEN | pygame.SCALED, display=d)
                else:
                    self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN, display=d)
                print(f"full screen on display {d} of {len(sizes)} ({sizes[d][0]}x{sizes[d][1]}): "
                      f"drawing at {LO_W * scale}x{LO_H * scale}" + (", enlarged by the graphics card" if gpu else ""))
            except (pygame.error, IndexError, AttributeError, TypeError) as e:
                print("full screen on the chosen display not available:", e, file=sys.stderr)
                self.window = None
            if self.window is None:
                self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(args.window)
        ww, wh = self.window.get_size()
        self.g = G(max(1, min(ww // LO_W, wh // LO_H)))
        self.g.crt = getattr(args, "crt", "soft")
        self.sound = Sound(enabled=not args.mute, music=not getattr(args, "no_music", False),
                           cache_dir=os.path.join(args.data, "cache", "sound"))
        self.store = Store(args.data)
        every, self.errors = discover(args.games)
        for e in self.errors:
            print("game not loaded:", e, file=sys.stderr)
        self.specs = [s for s in every if not s.hidden]      # the menu
        # write every game's music loop now, while the attract screen idles,
        # so a round never waits for (or stutters while making) its loop
        self.sound.warm([(s.music, s.id) for s in every if s.music != "off"])
        self.direct = None
        if args.game:
            self.direct = next((s for s in every if s.id == args.game), None)
            if self.direct is None:
                raise SystemExit(f"game {args.game!r} not found or failed to load "
                                 f"(loaded: {[s.id for s in every]})")
        self.lock = PlayerLock(0, auto=bool(self.direct))
        # the second player: joins with the same pose once the first is in, between rounds
        self.want_two = bool(self.direct) and getattr(args, "players", 1) == 2
        self.two_players = not getattr(args, "one_player", False) or getattr(args, "players", 1) == 2
        self.lock2 = PlayerLock(1, auto=self.want_two, x_min=-ZONE2_HALF_WIDTH, x_max=ZONE2_HALF_WIDTH)
        self.locks = [self.lock, self.lock2]
        self.player2 = None
        self.mode = "1p"                 # "2p" while a two-player round is on (and on its result)
        # installation: tapes of the best rounds, a journal, and a watchdog for --kiosk
        self.tape = None
        self.reel = DemoReel(self.specs, args.data, scale=min(2, self.g.scale))
        self.journal = Journal(args.data, enabled=not getattr(args, "no_journal", False))
        self.kiosk = bool(getattr(args, "kiosk", False))
        self.turn_rounds = getattr(args, "turn_rounds", 3)
        self.rounds_this_visit = 0
        self.idle_t = 0.0
        self._idle = (None, 0.0, 0.0)
        if self.kiosk:
            pygame.mouse.set_visible(False)
        self.journal.write("start", input=source.name, kiosk=self.kiosk,
                           games=[s.id for s in self.specs])
        self.inp2 = None
        self.frames2 = []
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
        self.moments = []
        self.replays = not getattr(args, "no_replay", False)
        self.perf = dict(n=0, t=0.0, step=0.0, flip=0.0, worst=0.0, cam=0, show=None, mins=[])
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
        self.ufx = FX(random.Random())          # bursts and confetti on the shell screens
        self.spec = None
        self.inp = None
        self.dwell = None
        self.go("wait" if self.direct else "attract")

    # ------------------------------------------------------------------
    def go(self, state, **kw):
        if getattr(self, "state", None) == "play" and state != "play":
            self.sound.music_stop()
            self.sound.music_volume(1.0, now=False)     # a round left while paused: not low ever after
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
            t1 = time.perf_counter()
            pygame.display.flip()
            t2 = time.perf_counter()
            self.meter(dt, t1 - now, t2 - t1)
            clock.tick(60)
        self.close()

    def meter(self, dt, step_s, flip_s):
        """Where the time goes, for the F1 overlay and the journal: frames a second on
        the screen and from the camera, and the engine's own share of a frame."""
        m = self.perf
        m["n"] += 1
        m["t"] += dt
        m["step"] += step_s
        m["flip"] += flip_s
        m["worst"] = max(m["worst"], step_s + flip_s)
        if m["t"] >= 1.0:
            n, t = m["n"], m["t"]
            m["show"] = dict(fps=n / t, cam=m["cam"] / t, step=1000 * m["step"] / n,
                             flip=1000 * m["flip"] / n, worst=1000 * m["worst"])
            m["mins"].append(m["show"])
            m.update(n=0, t=0.0, step=0.0, flip=0.0, worst=0.0, cam=0)
            if len(m["mins"]) >= 60:            # once a minute, one line in the journal
                rows, m["mins"] = m["mins"], []
                self.journal.write("perf", state=self.state,
                                   fps=round(sum(r["fps"] for r in rows) / len(rows), 1),
                                   cam=round(sum(r["cam"] for r in rows) / len(rows), 1),
                                   step_ms=round(sum(r["step"] for r in rows) / len(rows), 2),
                                   flip_ms=round(sum(r["flip"] for r in rows) / len(rows), 2),
                                   worst_ms=round(max(r["worst"] for r in rows), 1))

    def close(self):
        if self.recorder:
            self.recorder.close()
        self.journal.write("stop")
        self.journal.close()
        self.store.close()          # scores first: closing a camera library can crash
        self.sound.close()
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
                if e.key == pygame.K_q and e.mod & pygame.KMOD_CTRL:
                    self.running = False          # the way out of --kiosk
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
        frames, frames2 = [], []
        self.source.hint(self.lock.state)
        for bf in self.source.poll(self.now):
            self.last_bodies = bf
            self.perf["cam"] += 1
            if self.recorder:
                self.recorder.write(bf)
            l1, l2 = self.lock, self.lock2
            pf = l1.update(bf, taken=() if l2.state == IDLE else (l2.track_id,))
            if pf is not None:
                frames.append(pf)
                self.last_body = pf.body
            pf2 = l2.update(bf, taken=() if l1.state == IDLE else (l1.track_id,), open=self.p2_open)
            if pf2 is not None:
                frames2.append(pf2)
            self.crowd.feed(bf, [l.track_id for l in self.round_locks() if l.state in (ACTIVE, LOST)])
        self.crowd.tick(dt)
        lock_events, self.lock.events = self.lock.events, []
        for ev in lock_events:
            self.mark(ev)
            if ev == "registered":
                self.on_registered()
            elif ev == "released":
                self.on_released()
        lock_events, self.lock2.events = self.lock2.events, []
        for ev in lock_events:
            self.mark(ev, slot=1)
            if ev == "registered":
                self.on_registered2()
            elif ev == "released":
                self.on_released2()
        self.ptr_inp.tick(dt, frames)
        self.frames, self.frames2 = frames, frames2
        if self.kiosk:
            self.watchdog(dt)
        self.g.begin()
        getattr(self, "do_" + self.state)(dt)
        if self.state not in ("play",):
            self.ufx.update(dt)
            self.ufx.draw(self.g)
        if self.ghosts == "always" or (self.ghosts == "menu" and self.state not in ("play", "practice")
                                       and not self.opening):
            self.draw_ghosts()
        if self.state not in ("play", "practice", "attract", "wait") and not self.opening:
            self.draw_pointer()
        if self.overlay:
            self.draw_overlay()
        self.source.want_preview = self.camview
        if self.camview:
            self.draw_camview()
        self.g.present(self.window)

    def mark(self, kind, **data):
        """Something happened: a line in the journal, and in the --record file."""
        self.journal.write(kind, **data)
        if self.recorder:
            self.recorder.mark(kind, **data)

    # ---- installation ---------------------------------------------------------
    IDLE_OUT = 75.0          # seconds a registered player may do nothing in the menus
    ERROR_OUT = 8.0          # seconds an error screen stays up
    ROUND_MAX = 1800.0       # seconds: no round is this long, so the game is stuck
                             # (rounds end only when the player fails, so this is generous)

    def watchdog(self, dt):
        """--kiosk: nothing may leave the cabinet stuck with nobody there to press a key."""
        if self.state == "error" and self.state_t > self.ERROR_OUT and not self.direct:
            self.go("menu")
        if self.state == "play" and self.round_t > self.ROUND_MAX:
            self.mark("stuck", game=self.spec.id)
            self.game = None
            self.go("menu")
        p = self.ptr_inp.pointer()
        state, x, y = self._idle
        busy = self.state in ("attract", "wait", "play", "practice") or self.state != state \
            or (p.tracked and abs(p.x - x) + abs(p.y - y) > 12)
        if busy:
            self._idle, self.idle_t = (self.state, p.x, p.y), 0.0
            return
        self.idle_t += dt
        if self.idle_t > self.IDLE_OUT:
            self.idle_t = 0.0
            self.mark("idle_out", state=self.state)
            self.lock.release()

    @property
    def turn_over(self):
        """True when this player has had their rounds and somebody else is waiting.
        The result screen may then ask them to make room."""
        return self.rounds_this_visit >= self.turn_rounds and self.crowd.count > 0

    def on_escape(self):
        if self.kiosk and (self.direct or self.state == "attract"):
            return                          # Ctrl+Q leaves a kiosk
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
        self.rounds_this_visit = 0
        if self.direct:
            self.player = Player(T["guest"], 0, None, True, None)
            if not self.want_two or self.two:
                self.start_game(self.direct, practice=self.args.practice)
            return
        m = self.lock.measures
        matches = self.store.match(m, self.lock.color)
        self.sound.play("coin")
        self.ufx.burst(LO_W / 2, 80, pal.amber, 24, 110)
        self.ufx.ring(LO_W / 2, 80, 6, 70, pal.amber, 0.5, 2)
        if not matches:
            self.player = Player(T["guest"], 0, None, True, None)
            self.go("hello", name=None)
        elif len(matches) == 1 or (matches[0][1] < 0.6 and matches[1][1] > matches[0][1] * 1.6):
            self.go("hello", name=matches[0][0]["name"], pid=matches[0][0]["id"],
                    others=[r for r, _ in matches[1:]])
        else:
            self.go("who", rows=[r for r, _ in matches])

    # ---- the second player ---------------------------------------------------
    @property
    def p2_open(self):
        """True while a second person may join: the first is in and no round is on.
        Never when the program was started with --one-player: a second body is
        then a bystander like any other."""
        if not self.two_players:
            return False
        if self.direct:
            return self.want_two and self.lock.state == ACTIVE and self.state == "wait"
        return self.lock.state == ACTIVE and self.state not in ("play", "practice", "attract", "name")

    @property
    def two(self):
        """True when two registered players stand ready."""
        return self.player2 is not None and self.lock2.state in (ACTIVE, LOST)

    def can_two(self, spec):
        """Would this game start as a two-player round right now?"""
        return self.two and 2 in spec.players

    def round_locks(self):
        """The locks of the players in the current round (both between rounds)."""
        if self.state in ("play", "practice") and self.mode == "1p":
            return [self.lock]
        return self.locks

    def lost_lock(self):
        """The lock of a player the round is waiting for, or None."""
        return next((l for l in self.round_locks() if l.state == LOST), None)

    def player_color(self, slot):
        return pal.amber if slot == 0 else pal.lite(pal.tram, 0.35)

    def on_registered2(self):
        m, col = self.lock2.measures, self.lock2.color
        taken = self.player.profile_id if self.player else None
        matches = [(r, d) for r, d in self.store.match(m, col) if r["id"] != taken]
        sure = matches and (len(matches) == 1 or (matches[0][1] < 0.6 and matches[1][1] > matches[0][1] * 1.6))
        if sure and not self.direct:
            row = matches[0][0]
            self.store.seen(row["id"], m, col)
            self.player2 = Player(row["name"], 1, None, False, row["id"])
        else:
            self.player2 = Player(T["guest"], 1, None, True, None)
        self.player2.height = self.lock2.height
        self.sound.play("coin")
        self.ufx.ring(LO_W * 0.75, 80, 6, 50, self.player_color(1), 0.5, 2)
        if self.direct and self.state == "wait" and self.player is not None:
            self.start_game(self.direct, practice=self.args.practice)

    def on_released2(self):
        self.player2 = None
        if self.state == "play" and self.mode == "2p":
            # the round was for two: end it, keeping what the game wants kept
            res = None
            if self.game is not None:
                try:
                    res = self.game.abort()
                except Exception:
                    traceback.print_exc()
            self.game = None
            self.tape = None
            if isinstance(res, Result):
                self.finish(res, early=True)
            elif self.direct:
                self.lock.release()
            else:
                self.go("menu")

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
                self.save_round(res, early=True)
            else:
                self.mark("dropped", game=self.spec.id, t_round=round(self.round_t, 2))
        self.game = None
        self.tape = None
        self.player = None
        self.lock2.release()             # the second player cannot stay without the first
        self.lock2.events.clear()
        self.player2 = None
        self.mode = "1p"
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
                r = t.rect.inflate(4, 2) if lit else t.rect
                pygame.draw.rect(g.lo, pal.dark(pal.tram, 0.45), r.move(0, 2))       # its depth
                pygame.draw.rect(g.lo, pal.lite(pal.tram, 0.2) if lit else pal.tram, r)
                if lit:                                   # fills with amber as the hand rests
                    w = int(r.w * min(1.0, d.progress))
                    pygame.draw.rect(g.lo, pal.amber, (r.x, r.y, w, r.h))
                pygame.draw.line(g.lo, pal.lite(pal.tram, 0.35), r.topleft, (r.right - 1, r.top))
                pygame.draw.rect(g.lo, pal.amber if lit else pal.balsam, r.inflate(2, 2), 1)
                g.text(t.label, r.centerx, r.centery - 6 * t.scale + 1,
                       pal.balsam if lit and d.progress > 0.5 else pal.plaster, scale=t.scale,
                       align="center")

    def draw_pointer(self):
        p = self.ptr_inp.pointer()
        if not p.tracked:
            return
        d = self.dwell
        prog = d.progress if d is not None and d.hover is not None else 0.0
        x, y = p.x, p.y
        t = d.tile(d.hover) if d is not None and d.hover is not None else None
        if t is not None:                    # drawn pulled a little toward what it holds
            x += (t.rect.centerx - x) * 0.3
            y += (t.rect.centery - y) * 0.3
        ui.cursor(self.g, x, y, prog, self.now)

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
            # top right: the bottom corner is where the BEIGT tile sits
            g.text(self.player.name, LO_W - 4, 4, pal.concrete, align="right", shadow=pal.balsam)
            if self.player2 is not None and self.lock2.state in (ACTIVE, LOST):
                g.text(self.player2.name, 4, 4, self.player_color(1), shadow=pal.balsam)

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
    CAROUSEL_STEP = 4.0             # seconds each game stays in front on the attract screen

    def cached(self, what, *a, **kw):
        """A store lookup made once per screen visit: screens draw 60 times a
        second, the scores they show only change between screens."""
        memo = self.sv.setdefault("_q", {})
        key = (what, a, tuple(sorted(kw.items())))
        if key not in memo:
            memo[key] = getattr(self.store, what)(*a, **kw)
        return memo[key]

    def demo(self, kind, slot=0, phase=0.0):
        """A looping move demonstration, kept between frames and stepped once a frame."""
        store = self.__dict__.setdefault("_demos", {})
        key = (kind, slot)
        d = store.get(key)
        if d is None:
            d = store[key] = ui.Demo(kind, phase)
            d.stepped = self.now
        if d.stepped != self.now:
            d.step(max(0.0, min(0.1, self.now - d.stepped)))
            d.stepped = self.now
        return d

    def move_kind(self, spec, action):
        a = (spec.controls.get("actions") or {}).get(action) or {}
        return a.get("move")

    def draw_carousel(self):
        """The games slide past one by one, the one in front big, with its record."""
        g, n = self.g, len(self.specs)
        f = (self.state_t - self.sv.get("t0", 0.0)) / self.CAROUSEL_STEP
        whole, frac = int(f), f - int(f)
        slide = 0.75                                   # last part of each step is the slide
        ease = 0.0 if frac < slide else (frac - slide) / (1 - slide)
        ease = ease * ease * (3 - 2 * ease)
        pos = whole + ease
        front = self.specs[round(pos) % n]
        items = []
        for i, spec in enumerate(self.specs):
            o = (i - pos + n / 2) % n - n / 2
            if abs(o) > 1.3:
                continue
            k = max(0.62, 1.0 - 0.38 * min(1.0, abs(o)))
            w, h = round(60 * k), round(80 * k)
            x = LO_W / 2 + o * 62
            items.append((abs(o), spec, pygame.Rect(round(x - w / 2), 30 + (80 - h) // 2, w, h)))
        for _, spec, rect in sorted(items, key=lambda it: -it[0]):
            self.draw_cover(spec, rect, lit=spec is front)
        g.text(front.title, LO_W / 2, 114, pal.plaster, align="center", shadow=pal.balsam)
        rows = self.cached("board", front.id, front.rules, "1p", 1)
        if rows:
            line = T["record"].format(s=f"{rows[0]['name']} {front.format_score(rows[0]['score'])}")
            g.text(line, LO_W / 2, 126, pal.amber, align="center", shadow=pal.balsam)
            # today's best: a target a visitor can still beat
            today = self.cached("board", front.id, front.rules, "1p", 1, since=self.midnight())
            if today and today[0]["id"] != rows[0]["id"]:
                line = T["today"].format(s=f"{today[0]['name']} {front.format_score(today[0]['score'])}")
                g.text(line, LO_W / 2, 138, pal.verdigris, align="center", shadow=pal.balsam)
        return front

    def enter_attract(self):
        self.sound.music("menu")

    @staticmethod
    def midnight():
        t = time.localtime()
        return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))

    def do_attract(self, dt):
        g = self.g
        self.backdrop(T["arcade"])
        front = None
        reel = self.sv.get("reel", False)
        if not self.specs:
            g.text(T["no_games"], LO_W / 2, 80, pal.carmine, align="center")
        elif reel:
            reel = self.draw_reel(dt)
        else:
            front = self.draw_carousel()
            # after a full turn of the carousel, show a recorded round if there is one
            lap = len(self.specs) * self.CAROUSEL_STEP
            if self.state_t - self.sv.get("t0", 0.0) >= lap and self.reel.available():
                self.sv["reel"] = True
        # how to join, shown by a figure doing it; and the front game's first move
        ui.draw_figure(g.lo, self.demo("hands_up").body(), 34, 160, 62, pal.verdigris,
                       outline=pal.balsam, hands=pal.plaster)
        if int(self.state_t * 1.5) % 4:
            ui.callout(g, 34, 94, T["raise"])
        if reel:
            b, base = self.reel.body(), self.reel.base()
            if b is not None and base is not None:      # the taped player, moving as they did
                ui.draw_figure(g.lo, b, LO_W - 34, 160, 62, pal.amber, ref_x=base.spot_x,
                               ref_floor=base.ankle_y, ref_height=base.height, outline=pal.balsam,
                               hands=pal.plaster)
        elif front is not None and front.practice:
            kind = self.move_kind(front, front.practice[0])
            if kind in ui.SCRIPTS:
                ui.draw_figure(g.lo, self.demo(kind, slot=1).body(), LO_W - 34, 160, 62, pal.amber,
                               outline=pal.balsam, hands=pal.plaster)
        pygame.draw.rect(g.lo, pal.balsam, (0, LO_H - 14, LO_W, 14))
        if self.lock.state == ENROLLING:
            self.draw_bar(T["hold"], self.lock.progress)
        elif self.framing_hint():
            g.text(self.framing_hint(), LO_W / 2, LO_H - 12, pal.carmine, align="center")
        elif int(self.state_t * 2) % 3:
            g.text(T["join"], LO_W / 2, LO_H - 12, pal.amber, align="center")
        self.draw_callouts()

    def draw_reel(self, dt):
        """A recorded round playing in a frame, with who played it. False when it ends."""
        g, reel = self.g, self.reel
        started = reel.play is not None
        reel.update(dt)
        if reel.play is None:
            if started or self.state_t - self.sv.get("reel_t", self.state_t) > 3.0:
                self.sv.update(reel=False, t0=self.state_t)        # back to the carousel
                self.sv.pop("reel_t", None)
                return False
            self.sv.setdefault("reel_t", self.state_t)
            return True
        rect = pygame.Rect(75, 33, 170, 96)
        pygame.draw.rect(g.lo, pal.balsam, rect.inflate(6, 6))
        pygame.draw.rect(g.lo, pal.amber, rect.inflate(4, 4), 1)
        img = reel.frame()
        if img is not None:                 # scaled into the same surface every frame
            size = (rect.w * g.scale, rect.h * g.scale)
            box = self.__dict__.get("_reel_box")
            if box is None or box.get_size() != size or box.get_bitsize() != img.get_bitsize():
                box = self._reel_box = pygame.Surface(size, 0, img)
            pygame.transform.scale(img, size, box)
            g.hd.blit(box, (rect.x * g.scale, rect.y * g.scale))
        pygame.draw.rect(g.lo, pal.amber, (rect.x, rect.bottom + 3, round(rect.w * reel.progress), 2))
        who = reel.name or T["guest"]
        g.text(reel.spec.title, LO_W / 2, 136, pal.plaster, align="center", shadow=pal.balsam)
        g.text(f"{who}: {reel.score_text}", LO_W / 2, 148, pal.amber, align="center", shadow=pal.balsam)
        return True

    def draw_bar(self, label, frac):
        g = self.g
        g.text(label, LO_W / 2 - 40, LO_H - 12, pal.amber, align="center")
        pygame.draw.rect(g.lo, pal.dark(pal.daugava, 0.3), (LO_W / 2 + 28, LO_H - 11, 84, 8))
        pygame.draw.rect(g.lo, pal.amber, (LO_W / 2 + 30, LO_H - 9, int(80 * max(0.0, min(1.0, frac))), 4))

    def draw_callouts(self):
        """A word over each person in view on how to join: come closer, to the
        middle, raise your hands, hold on. Follows their see-through figure."""
        bodies = self.last_bodies.bodies if self.last_bodies else []
        second = self.lock.state in (ACTIVE, LOST)       # the first is in: invite a second
        if not bodies or (second and not self.p2_open):
            return
        lock = self.lock2 if second else self.lock
        col = self.player_color(1) if second else pal.verdigris
        half = ZONE2_HALF_WIDTH if second else None
        g, k = self.g, self.g.scale
        eased = self.__dict__.get("_ghost_ease", {})
        from .lock import ZONE
        for b in bodies[:4]:
            if second and b.track_id == self.lock.track_id:
                continue
            if len(b.joints) < 4 or "nose" not in b.joints:
                continue
            s, p = self.ghost_points(b)
            if b.track_id in eased and self.now - eased[b.track_id][0] < 0.2:
                p = eased[b.track_id][1]
            if "nose" not in p:
                continue
            hx, hy = p["nose"][0], p["nose"][1] - 0.16 * s
            if lock.state == ENROLLING and b.track_id == lock.track_id:
                ui.ring(g.hd, (round(hx * k), round((hy + 0.1 * s) * k)), round(0.3 * s * k),
                        lock.progress, col, max(2, k), back=(*pal.balsam, 160))
                ui.callout(g, hx, hy - 0.2 * s, T["hold_on"], back=col)
                continue
            if second and lock.state in (ACTIVE, LOST):
                continue
            if not b.has("l_hip", "r_hip"):
                continue
            x, z = place(b)          # real metres: a webcam puts a child too far away
            if not with_hands(b).complete and z >= ZONE["z_min"]:     # knees out of view: can't join
                word = T["see_feet"]
            elif z > ZONE["z_max"]:
                word = T["closer"]
            elif z < ZONE["z_min"]:
                word = T["back_up"]
            elif abs(x) > (half or ZONE["half_width"]):
                word = T["middle"]
            else:
                word = T["join2p"] if second else T["raise"]
            if second and int(self.now * 0.5) % 2:           # quieter: someone is choosing
                continue
            if int((self.now + b.track_id * 0.37) * 1.5) % 5:
                ui.callout(g, hx, hy, word, back=pal.lite(col, 0.5) if second else None)

    def do_wait(self, dt):
        self.backdrop(self.direct.title)
        self.g.text(T["wait"], LO_W / 2, 76, pal.plaster, scale=2, align="center", shadow=pal.balsam)
        if self.framing_hint():
            self.g.text(self.framing_hint(), LO_W / 2, 104, pal.carmine, align="center", shadow=pal.balsam)

    def framing_hint(self):
        """Why someone the camera sees cannot join: the knees are out of the picture (feet
        may be; the camera fills them in), too near, too far, or off to the side. None while nobody is seen or the person stands right."""
        if self.lock.state not in (IDLE, ENROLLING) or self.source.name in ("keyboard", "replay"):
            return None
        bodies = self.last_bodies.bodies if self.last_bodies else []
        bodies = [b for b in bodies if b.has("l_hip", "r_hip")]
        hint = None
        if bodies:
            b = min(bodies, key=lambda b: b.hip[2])
            x, z = place(b)
            if z < ZONE["z_min"]:
                hint = T["too_near"]
            elif not with_hands(b).complete:
                hint = T["see_feet"]
            elif z > ZONE["z_max"]:
                hint = T["too_far"]
            elif abs(x) > ZONE["half_width"]:
                hint = T["to_middle"]
        # show a hint once it has held for a moment, and keep it a moment after
        now = self.now
        if hint:
            if getattr(self, "_hint_since", None) is None:
                self._hint_since = now
            if now - self._hint_since >= 0.7:
                self._hint, self._hint_t = hint, now
        else:
            self._hint_since = None
        if getattr(self, "_hint", None) and now - self._hint_t < 0.7:
            return self._hint
        return None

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
        row = self.cached("profile_by_name", name)
        if row is not None:
            g.text(T["visit"].format(n=(row["visits"] or 1) + 1), LO_W / 2, 86, pal.amber,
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
        self.sound.music("menu")
        n = max(1, len(self.specs))
        rows = 1 if n <= 6 else 2                 # more than six: two rows of bigger covers
        self.menu_rows = rows
        cols = -(-n // rows)
        gap = 5 if cols <= 6 else 4
        w = min(48 if rows == 1 else 40, (LO_W - 8 - (cols - 1) * gap) // cols)
        h = round(w * 4 / 3)
        y0 = 30 if rows == 1 else 29
        tiles = []
        for i in range(len(self.specs)):
            r, c = divmod(i, cols)
            in_row = min(cols, n - r * cols)
            x0 = (LO_W - (in_row * w + (in_row - 1) * gap)) // 2
            tiles.append(Tile(("game", i), (x0 + c * (w + gap), y0 + r * (h + 5), w, h), kind="cover"))
        self.menu_bottom = y0 + rows * (h + 5)
        if self.player and not self.player.guest:
            tiles.append(Tile("forget", (4, 150, 92, 18), T["forget"]))
        tiles.append(Tile("quit", (254, 150, 62, 18), T["quit"]))
        self.dwell = Dwell(tiles)
        # a word on a cover or two: today's favourite, and games nobody has tried yet
        counts = self.store.play_counts()
        today = self.store.play_counts(since=self.midnight())
        self.cover_tags = {}
        if today:
            top, n = max(today.items(), key=lambda kv: kv[1])
            if n >= 3:
                self.cover_tags[top] = (T["hit"], pal.carmine)
        if counts:                          # "new" only means something once others are played
            for spec in self.specs:
                if not counts.get(spec.id):
                    self.cover_tags[spec.id] = (T["new"], pal.verdigris)

    def draw_cover_tag(self, spec, rect):
        tag = getattr(self, "cover_tags", {}).get(spec.id)
        if tag is None:
            return
        g, k = self.g, self.g.scale
        word, col = tag
        w = g.text_width(word) + 4
        r = pygame.Rect(round((rect.centerx - w / 2) * k), (rect.bottom - 6) * k, round(w * k), 11 * k)
        pygame.draw.rect(g.hd, pal.balsam, r.inflate(2 * k, 2 * k), border_radius=2 * k)
        pygame.draw.rect(g.hd, col, r, border_radius=2 * k)
        g.text(word, rect.centerx, rect.bottom - 5, pal.plaster, align="center", layer="hd")

    def draw_two_badge(self, spec, rect):
        """A tag on covers of games two can play; lit when two players stand ready."""
        if 2 not in spec.players or not self.two:     # only worth a tag when two stand ready
            return
        g, k = self.g, self.g.scale
        tag = pygame.Rect((rect.right - 15) * k, (rect.y - 3) * k, 17 * k, 11 * k)
        on = self.two
        pygame.draw.rect(g.hd, pal.balsam, tag.inflate(2 * k, 2 * k), border_radius=2 * k)
        pygame.draw.rect(g.hd, self.player_color(1) if on else pal.concrete, tag, border_radius=2 * k)
        g.text("x2", rect.right - 6.5, rect.y - 1, pal.balsam, align="center", layer="hd")

    def do_menu(self, dt):
        g = self.g
        self.backdrop(T["choose"])
        if self.player is None:
            self.go("attract")
            return
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), self.enter)
        hov = self.dwell.hover
        lifted = None
        for t in self.dwell.tiles:
            if t.kind == "cover":
                if self.dwell.hover == t.id:
                    lifted = t
                else:
                    self.draw_cover(self.specs[t.id[1]], t.rect)
                    self.draw_two_badge(self.specs[t.id[1]], t.rect)
                    self.draw_cover_tag(self.specs[t.id[1]], t.rect)
        if lifted is not None:                       # the one pointed at comes forward
            grow = 0.25 if getattr(self, "menu_rows", 1) == 1 else 0.12
            r = lifted.rect.inflate(round(lifted.rect.w * grow), round(lifted.rect.h * grow))
            r.top = max(24, lifted.rect.top - 4) if grow > 0.2 else r.top
            r.left = max(2, min(LO_W - 2 - r.w, r.left))
            self.draw_cover(self.specs[lifted.id[1]], r, lit=True)
            self.draw_two_badge(self.specs[lifted.id[1]], r)
            self.draw_cover_tag(self.specs[lifted.id[1]], r)
            if self.dwell.progress > 0:
                w = int((r.w + 4) * min(1.0, self.dwell.progress))
                pygame.draw.rect(g.lo, pal.amber, (r.x - 2, r.bottom + 3, w, 3))
        self.draw_tiles()
        if isinstance(hov, tuple):
            spec = self.specs[hov[1]]
            two_rows = getattr(self, "menu_rows", 1) == 2
            if two_rows:                     # little room below two rows: title and record only
                y = self.menu_bottom + 2
                g.text(spec.title, LO_W / 2, y, pal.plaster, align="center", shadow=pal.balsam)
                rec = self.cached("record", spec.id, spec.rules)
                line = T["record"].format(s=spec.format_score(rec)) if rec is not None else T["no_scores"]
                g.text(line, LO_W / 2, y + 12, pal.amber, align="center")
                spec = None
        if isinstance(hov, tuple) and spec is not None:
            sc = 2 if font.text_width(spec.title, 2) < LO_W - 8 else 1
            g.text(spec.title, LO_W / 2, 100, pal.plaster, scale=sc, align="center", shadow=pal.balsam)
            rec = self.cached("record", spec.id, spec.rules)
            line = T["record"].format(s=spec.format_score(rec)) if rec is not None else T["no_scores"]
            g.text(line, LO_W / 2, 124, pal.amber, align="center")
            pb = self.cached("personal_best", self.player.profile_id, spec.id, spec.rules)
            if pb is not None:
                g.text(T["best"].format(s=spec.format_score(pb)), LO_W / 2, 134, pal.verdigris,
                       align="center")
            # the moves this game asks for, done by small figures
            kinds = []
            for a in spec.practice:
                kd = self.move_kind(spec, a)
                if kd in ui.SCRIPTS and kd not in kinds:
                    kinds.append(kd)
            kinds = kinds[:4]
            for i, kd in enumerate(kinds):
                x = LO_W / 2 + (i - (len(kinds) - 1) / 2) * 34
                ui.draw_figure(g.lo, self.demo(kd, slot=10 + i).body(), x, 171, 28, pal.verdigris,
                               outline=pal.balsam, hands=pal.plaster)
        elif not isinstance(hov, tuple):
            # nothing pointed at yet: a figure shows how to point, and how to stop
            if getattr(self, "menu_rows", 1) == 1:
                ui.draw_figure(g.lo, self.demo("point", slot=30).body(), 56, 140, 40, pal.verdigris,
                               outline=pal.balsam, hands=pal.plaster)
                g.text(T["point"], LO_W / 2, 108, pal.plaster, align="center", shadow=pal.balsam)
            else:
                g.text(T["point"], LO_W / 2, self.menu_bottom + 2, pal.plaster, align="center",
                       shadow=pal.balsam)
            g.text(T["leave"], LO_W / 2, 154 if getattr(self, "menu_rows", 1) == 1 else LO_H - 12,
                   pal.concrete, align="center")
        self.draw_callouts()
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
        self.mode = "2p" if self.can_two(spec) else "1p"
        try:
            self.inp = PlayerInput(spec.actions())
            self.inp2 = PlayerInput(spec.actions(), slot=1) if self.mode == "2p" else None
        except GameError as e:
            self.fail(str(e))
            return
        if self.inp2 is not None:
            self.inp.players = self.inp2.players = [self.inp, self.inp2]
        if practice and spec.practice and spec.id not in self.practiced:
            self.go("practice", i=0, done_t=None)
        else:
            self.begin_round()

    def begin_round(self):
        spec = self.spec
        self.practiced.add(spec.id)
        seed = self.args.seed if self.args.seed is not None else random.randrange(1 << 30)
        if self.mode == "2p" and not self.can_two(spec):       # the second player left meanwhile
            self.mode, self.inp2 = "1p", None
            self.inp.players = [self.inp]
        mode = self.mode
        players = [self.player] + ([self.player2] if mode == "2p" else [])
        for p, lock in zip(players, self.locks):
            p.best = self.store.personal_best(p.profile_id, spec.id, spec.rules, mode)
            p.height = lock.height
            p.flow = Flow(start_level(self.store.skill(p.profile_id, spec.id, spec.rules), p.height))
        # one player: their own dial. Two: a shared one that starts with the gentler of the two
        flow = players[0].flow if mode == "1p" else Flow(min(p.flow.level for p in players))
        ctx = Context(spec, players, self.store.record(spec.id, spec.rules, mode),
                      seed, random.Random(seed), self.sound, mode=mode, flow=flow)
        self.flow = flow
        self.round_players = players
        self.tape = Tape(spec, seed, mode, players, [l.base for l in self.locks], flow, ctx.record)
        for inp in self.inp.players:
            inp.reset()
            inp.crowd = self.crowd
        self.held_frames2 = []
        self.mark("round", game=spec.id, seed=seed, flow=round(flow.level, 3), mode=mode)
        self.round_seed = seed
        self.round_t = 0.0
        self.moments = [Moments(l.base, i, (l.height or 0) / l.measures["height"] if l.measures else 1.0)
                        for i, l in enumerate(self.round_locks())]
        ctx._note = self.note_moment
        try:
            self.game = spec.load()()
            self.game.start(ctx)
        except Exception as e:
            self.fail(f"{type(e).__name__}: {e}")
            return
        self.fx = ctx.fx
        if self.fx._flash is None:          # the scene fades up from dark, not a hard cut
            self.fx.flash(pal.balsam, 0.3, 200)
        self.held_frames = []
        self.go("play")
        self.sound.sting(spec.music, "start")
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
        self.backdrop()
        i = self.sv["i"]
        name = spec.practice[i]
        prompt = spec.strings.get("practice." + name, name)
        kind = self.move_kind(spec, name)
        a = self.inp.actions[name]
        done = self.sv["done_t"] is not None
        g.text(spec.title + " - " + T["try"], LO_W / 2, 4, pal.concrete, align="center")
        lines = wrap_prompt(prompt)
        for n, line in enumerate(lines):
            g.text(line, LO_W / 2, (18 if len(lines) == 1 else 12) + 24 * n,
                   pal.amber if not done else pal.verdigris, scale=2, align="center", shadow=pal.balsam)
        dots_y = 47 if len(lines) == 1 else 63
        for k in range(len(spec.practice)):
            c = pal.verdigris if k < i or (k == i and done) else pal.amber if k == i else pal.concrete
            pygame.draw.rect(g.lo, c, (LO_W / 2 - len(spec.practice) * 7 + k * 14, dots_y, 10, 5))
        # left: a figure showing the move; right: the player, as in a mirror
        floor, tall = 154, 88
        if kind in ui.SCRIPTS:
            ui.draw_figure(g.lo, self.demo(kind, slot=20 + i).body(), 96, floor, tall, pal.verdigris,
                           outline=pal.balsam, hands=pal.plaster)
            g.text(T["do_this"], 96, floor + 4, pal.verdigris, align="center")
        base = self.lock.base
        me_x = 224 if kind in ui.SCRIPTS else LO_W / 2
        if self.last_body is not None and base is not None and self.lock.state == ACTIVE:
            col = pal.verdigris if done else pal.amber
            ui.draw_figure(g.lo, self.last_body, me_x, floor, tall, col, ref_x=base.spot_x,
                           ref_floor=base.ankle_y, ref_height=base.height, outline=pal.balsam,
                           hands=pal.plaster)
        g.text(T["you"], me_x, floor + 4, pal.amber, align="center")
        if kind not in ("flap", "kick", "stand", "swing"):        # moves with a level worth showing
            ui.meter(g, me_x + 44, 64, 6, 80, a.level, a.on_at)
        reps = self.sv.get("reps", 0)
        for r in range(self.PRACTICE_REPS):            # one box per go, ticked as it lands
            bx = round(me_x + 12 + r * 13)                    # beside the "TU" label
            pygame.draw.rect(g.lo, pal.balsam, (bx - 1, floor + 3, 11, 11))
            pygame.draw.rect(g.lo, pal.verdigris if r < reps or done else pal.dark(pal.daugava, 0.3),
                             (bx, floor + 4, 9, 9))
        if not done and self.state_t - self.sv.get("rep_t", -9) < 0.6:
            g.text(T["once_more"], me_x, 52, pal.plaster, align="center", shadow=pal.balsam)
        if not done:
            landed = (a.fired or a.down) and self.state_t - self.sv.get("rep_t", -9) > 0.35
            if landed and reps + 1 < self.PRACTICE_REPS and not self.enter:
                self.sv["reps"], self.sv["rep_t"] = reps + 1, self.state_t     # good, once more
                self.sound.play("blip")
                self.ufx.ring(me_x, 100, 4, 36, pal.verdigris, 0.3, 1)
            elif landed or self.enter:
                self.sv["done_t"] = self.state_t
                self.sound.play("hit")
                self.ufx.good(me_x, 100, text=None)
                self.ufx.ring(me_x, 100, 4, 50, pal.verdigris, 0.4, 2)
            elif self.state_t > 12.0:
                self.sv["done_t"] = self.state_t
            elif self.state_t > 7.0:                       # not getting it: we move on soon
                left = (12.0 - self.state_t) / 5.0
                g.text(T["skip_in"], LO_W - 6, LO_H - 12, pal.concrete, align="right")
                pygame.draw.rect(g.lo, pal.concrete, (LO_W - 62, LO_H - 3, round(56 * left), 2))
        else:
            since = self.state_t - self.sv["done_t"]
            pop = 2 if since > 0.08 else 3
            g.text(T["good"], me_x, 52, pal.verdigris, scale=pop, align="center", shadow=pal.balsam)
            if since > 0.9:
                if i + 1 < len(spec.practice):
                    self.go("practice", i=i + 1, done_t=None)
                else:
                    self.begin_round()
                return

    PRACTICE_REPS = 2        # each move done twice: once can be luck, twice is learnt

    def do_play(self, dt):
        g = self.g
        paused = self.spec.on_lost == "pause" and any(l.state != ACTIVE for l in self.round_locks())
        res = None
        fx = self.fx
        try:
            if not paused:
                self.round_t += dt
                for m, got in zip(self.moments, (self.frames, self.frames2)):
                    for i, pf in enumerate(got):
                        m.feed(self.round_t + i * 1e-3, pf)
                if self.tape is not None:
                    self.tape.tick(dt, [self.frames, self.frames2] if self.inp2 else [self.frames],
                                   self.crowd)
                fx.update(dt)
                if self.crowd.cheered:       # the people behind the player get a voice
                    self.sound.play("cheer", 0.7)
                    fx.confetti(n=14)
                if fx.frozen:                # hit-stop: the game holds still for a beat,
                    self.held_frames += self.frames      # and no move made meanwhile is lost
                    self.held_frames2 += self.frames2
                else:
                    self.inp.tick(dt, self.held_frames + self.frames)
                    if self.inp2 is not None:
                        self.inp2.tick(dt, self.held_frames2 + self.frames2)
                    self.held_frames, self.held_frames2 = [], []
                    res = self.game.update(dt, self.inp)
            self.game.draw(g)
            fx.draw(g)
            if not paused:
                self.draw_coach(dt)
        except Exception as e:
            self.fail(f"{type(e).__name__}: {e}")
            return
        was = self.sv.get("paused", False)
        if paused != was:                   # a cue each way, so the change is heard from 3 m
            self.sv["paused"] = paused
            self.sound.music_volume(0.3 if paused else 1.0)
            if paused:
                self.sound.play("count", pitch=-7)
            else:
                self.sound.play("go", 0.8)
                self.sv["resumed_t"] = self.state_t
                self.sv["pause_left"] = None
        if not paused:                      # the scene's own far-off sounds: birds, dogs, gulls
            self.sound.ambient(dt, self.spec.id, getattr(self.spec, "ambience", None))
        if paused:
            self.draw_pause()
        elif self.state_t - self.sv.get("resumed_t", -9.0) < 0.7:
            self.draw_resumed(self.state_t - self.sv["resumed_t"])
        if res is not None:
            if not isinstance(res, Result):
                self.fail("update must return None or rbg.Result")
                return
            self.finish(res)

    COACH_AFTER = 3          # misses in a row before the move is shown again
    COACH_TIME = 4.5

    def draw_coach(self, dt):
        """After several misses in a row, a small figure in the corner shows the
        game's moves again for a few seconds, then gets out of the way."""
        flow = getattr(self, "flow", None)
        if flow is None or not self.spec.practice:
            return
        miss = -flow.streak if flow.streak < 0 else 0
        due = self.sv.setdefault("coach_at", self.COACH_AFTER)
        if miss < self.COACH_AFTER:
            self.sv["coach_at"] = self.COACH_AFTER
        elif miss >= due:
            self.sv["coach_at"] = due + self.COACH_AFTER       # again after as many more
            self.sv["coach_t"] = self.COACH_TIME
        left = self.sv.get("coach_t", 0.0)
        if left <= 0:
            return
        self.sv["coach_t"] = left - dt
        kinds = [k for k in (self.move_kind(self.spec, a) for a in self.spec.practice) if k in ui.SCRIPTS]
        if not kinds:
            return
        i = int((self.COACH_TIME - left) / (self.COACH_TIME / len(kinds))) % len(kinds)
        g, k = self.g, self.g.scale
        box = self.__dict__.get("_coach_box")
        if box is None:
            box = self._coach_box = pygame.Surface((56, 66), pygame.SRCALPHA, 32)
        box.fill((*pal.balsam, 200))
        pygame.draw.rect(box, pal.verdigris, box.get_rect(), 1)
        ui.draw_figure(box, self.demo(kinds[i], slot=40 + i).body(), 28, 60, 48, pal.verdigris,
                       outline=pal.balsam, hands=pal.plaster)
        fade = min(1.0, left / 0.4, (self.COACH_TIME - left) / 0.25 + 0.01)
        big = self.__dict__.get("_coach_big")
        if big is None or big.get_size() != (56 * k, 66 * k):
            big = self._coach_big = pygame.Surface((56 * k, 66 * k), pygame.SRCALPHA, 32)
        pygame.transform.scale(box, big.get_size(), big)          # into the same surface each frame
        big.set_alpha(round(255 * max(0.0, min(1.0, fade))))
        g.hd.blit(big, (4 * k, (LO_H - 70) * k))

    def draw_resumed(self, t):
        """Back in view: a short go-word over the round as it starts moving again."""
        from .juice import ease_out_back
        sc = 3 * ease_out_back(min(1.0, t / 0.18))
        if sc > 0.2 and not (t > 0.5 and int(t * 30) % 2):
            self.g.text(T["go"], LO_W / 2, 66 - 6 * sc, pal.verdigris, scale=sc, align="center",
                        outline=pal.balsam, layer="hd")

    def draw_pause(self):
        """The player is out of view: freeze, show where to stand and how long is left."""
        g, k = self.g, self.g.scale
        away = max(l.away for l in self.round_locks())
        left = max(0, int(RELEASE - away + 0.99))
        if left != self.sv.get("pause_left") and self.sv.get("pause_left") is not None:
            self.sound.play("tick", 0.8)          # each second of the wait is heard
        self.sv["pause_left"] = left
        pygame.draw.rect(g.hd, (20, 14, 22, 190), g.hd.get_rect())
        g.text(T["pause"], LO_W / 2, 14, pal.amber, scale=3, align="center", layer="hd", outline=pal.balsam)
        # an empty place on the floor, with a figure outline blinking where they stood
        cx, floor = LO_W / 2, 150
        pygame.draw.ellipse(g.hd, (*pal.amber, 120), (round((cx - 34) * k), round((floor - 5) * k),
                                                      68 * k, 10 * k), max(1, k // 2))
        if int(self.now * 2) % 2:
            if getattr(self, "_standing", None) is None:
                self._standing = ui.Demo("jump").body()          # a puppet at rest
            pts = ui.figure_points(self._standing, cx, floor, 70)[1]
            for a, c in ui.BONES:
                if a in pts and c in pts:
                    pygame.draw.line(g.hd, (*pal.plaster, 140), (round(pts[a][0] * k), round(pts[a][1] * k)),
                                     (round(pts[c][0] * k), round(pts[c][1] * k)), max(1, k // 2))
            if "nose" in pts:
                pygame.draw.circle(g.hd, (*pal.plaster, 140), (round(pts["nose"][0] * k),
                                   round(pts["nose"][1] * k)), 4 * k, max(1, k // 2))
        g.text(T["return"], LO_W / 2, 52, pal.plaster, scale=2, align="center", layer="hd", outline=pal.balsam)
        c = (round((LO_W - 40) * k), round(110 * k))
        ui.ring(g.hd, c, 16 * k, max(0.0, 1.0 - away / RELEASE), pal.amber, max(2, k), back=(*pal.balsam, 220))
        g.text(str(left), LO_W - 40, 99, pal.plaster, scale=2, align="center", layer="hd")

    def save_round(self, res, early=False):
        spec, p = self.spec, self.player
        flow = getattr(self, "flow", None)
        players = getattr(self, "round_players", None) or [p]
        for q in players:                    # a player's own dial if the game used it, else the round's
            own = q.flow if q.flow is not None and q.flow.used else flow
            if own is not None and own.used:
                self.store.set_skill(q.profile_id, spec.id, spec.rules, own.level)
        self.mark("result", game=spec.id, score=int(res.score), t_round=round(self.round_t, 2),
                  mode=self.mode, guest=p.guest, child=p.child, crowd=self.crowd.count,
                  early=early,
                  **({"flow": round(flow.level, 3)} if flow is not None and flow.used else {}))
        name, detail = None if p.guest else p.name, res.detail
        if self.mode == "2p":
            # a pair is on the two-player board if at least one of them has a name
            if any(not q.guest for q in players):
                name = "+".join(q.name for q in players)
            detail = dict(res.detail or {}, players=[q.name for q in players],
                          **({"scores": [int(s) for s in res.scores]} if res.scores else {}))
        return self.store.add_round(
            spec.id, spec.rules, self.mode, int(res.score), p.profile_id,
            name, detail, res.title, self.round_t, self.round_seed)

    def note_moment(self, label, strength, player):
        if 0 <= player < len(self.moments):
            self.moments[player].note(self.round_t, label, strength)

    def finish(self, res, early=False):
        spec = self.spec
        old = self.store.record(spec.id, spec.rules, self.mode)
        rid = self.save_round(res, early)
        self.rounds_this_visit += 1
        if self.tape is not None:
            try:
                self.tape.save(self.args.data, res)
            except OSError as e:
                print("demo tape not saved:", e, file=sys.stderr)
            self.tape = None
        self.game = None
        new_record = old is None or int(res.score) > old
        self.sound.sting(spec.music, "win" if new_record else "end")
        if new_record:
            self.ufx.confetti()
        then = dict(res=res, rid=rid, new_record=new_record, old_record=old,
                    old_best=self.player.best if self.player else None)
        clip = None if early or not self.replays else pick_moment(self.moments)
        self.moments = []
        if clip is not None:
            self.mark("moment", what=clip.kind, score=round(clip.score, 2))
        # the last frame of the round stays up a moment, dimming under the word,
        # instead of the result cutting in on the very frame the player failed
        outro = None if early else self.snapshot()
        # the outro and the replay open the result screen, not states of their own
        self.go("result", clip=clip, outro=outro, **then)

    OUTRO = 0.8              # seconds the round's last frame stays up under the word

    def snapshot(self):
        """This frame as one opaque full-resolution picture (both layers), once."""
        g = self.g
        try:
            shot = pygame.transform.scale(g.lo, g.hd.get_size())
            shot.blit(g.hd, (0, 0))
            return shot
        except pygame.error:
            return None

    def draw_outro(self):
        from .juice import ease_out_back
        g, t = self.g, self.state_t
        g.hd.blit(self.sv["outro"], (0, 0))
        veil = self.__dict__.get("_outro_veil")
        if veil is None or veil.get_size() != g.hd.get_size():
            veil = self._outro_veil = pygame.Surface(g.hd.get_size())
            veil.fill(pal.balsam)
        veil.set_alpha(round(170 * min(1.0, t / 0.35)))
        g.hd.blit(veil, (0, 0))
        sc = 3 * ease_out_back(min(1.0, t / 0.22))
        if sc > 0.2:
            g.text(T["over"], LO_W / 2, 74 - 6 * sc, pal.amber, scale=sc, align="center",
                   outline=pal.balsam, layer="hd")
        if t >= self.OUTRO or self.enter:
            self.sv["outro"] = None
            self.state_t = 0.0
            self.ufx.flash(pal.balsam, 0.25, 200)     # the next picture fades up from the dark

    # ---- the round's best moment, once more and slowly ---------------------
    MOMENT_T = {"jump": "LĒCIENS", "kick": "SPĒRIENS", "hand": "ĀTRĀ ROKA", "squat": "PIETUPIENS",
                "game": "TAVS MIRKLIS", "title": "ATKĀRTOJUMS", "cm": "{n} CM", "kmh": "{n} KM/H"}

    @property
    def replaying(self):
        """True while the result screen is still showing the round's best moment."""
        return self.state == "result" and self.sv.get("clip") is not None

    @property
    def opening(self):
        """True while the result screen still opens: the round's last frame under the
        word, then the best moment. Nothing can be picked yet, so no pointer is drawn."""
        return self.state == "result" and (self.sv.get("clip") is not None
                                           or self.sv.get("outro") is not None)

    def draw_moment(self):
        g, clip, M = self.g, self.sv["clip"], self.MOMENT_T
        t = self.state_t
        g.lo.fill(pal.dark(pal.daugava, 0.55))
        pygame.draw.rect(g.lo, pal.balsam, (0, LO_H - 30, LO_W, 30))
        g.text(M["title"], LO_W / 2, 6, pal.amber, scale=2, align="center", shadow=pal.balsam)
        col = self.player_color(clip.slot)
        base = clip.base
        cx, floor, tall = LO_W / 2, LO_H - 30, 92
        for i, body in enumerate(clip.trail(t)):                   # where the body just was
            ui.draw_figure(g.lo, body, cx, floor, tall, pal.dark(col, 0.75 - 0.12 * i), ref_x=clip.mid_x,
                           ref_floor=base.ankle_y, ref_height=base.height, depth_cue=False, shadow=False)
        ui.draw_figure(g.lo, clip.body(t), cx, floor, tall, col, ref_x=clip.mid_x,
                       ref_floor=base.ankle_y, ref_height=base.height, outline=pal.balsam)
        words = clip.label or M[clip.kind]
        if clip.stat is not None:
            words += "  " + M["cm" if clip.kind in ("jump", "kick") else "kmh"].format(n=int(round(clip.stat)))
        if t * 2.5 % 1.0 < 0.8 or t > 1.0:
            big = font.text_width(words, 2) < 300
            g.text(words, LO_W / 2, LO_H - (24 if big else 18), pal.amber, scale=2 if big else 1,
                   align="center")
        players = [self.player, self.player2]
        who = players[clip.slot] if clip.slot < len(players) else None
        if who is not None and self.mode == "2p":
            g.text(who.name, LO_W / 2, 28, col, align="center")
        if t >= min(4.0, clip.length + 0.6) or self.enter:
            self.sv["clip"] = None
            self.state_t = 0.0
            self.ufx.flash(pal.balsam, 0.25, 200)

    # ---- result and name entry ---------------------------------------------
    def enter_result(self):
        tiles = [Tile("again", (8, 146, 92, 24), T["again"])]
        if not self.direct:
            tiles.append(Tile("other", (108, 146, 92, 24), T["other"]))
        tiles.append(Tile("quit", (250, 146, 64, 24), T["quit"]))
        if self.player.guest and not self.direct:
            tiles.append(Tile("name", (8, 118, 150, 20), T["enter_name"]))
        self.dwell = Dwell(tiles, delay=1.2)

    def do_result(self, dt):
        if self.sv.get("outro") is not None:
            self.draw_outro()
            return
        if self.sv.get("clip") is not None:
            self.draw_moment()
            return
        g, spec, res = self.g, self.spec, self.sv["res"]
        self.backdrop(T["result"])
        g.text(spec.title, 10, 30, pal.concrete)
        shown = spec.format_score(int(res.score))
        sc = 3 if font.text_width(shown, 3) <= 172 else 2
        g.text(shown, 10, 44 if sc == 3 else 48, pal.plaster, scale=sc, shadow=pal.balsam)
        y = 82
        if res.title:
            g.text(res.title, 10, y, pal.amber)
            y += 12
        place = self.cached("place", self.sv["rid"])
        if not self.player.guest or place <= 10:
            if self.sv["new_record"]:            # big and steady, with a short blink as it lands
                room = 106 if self.player.guest and not self.direct else 144
                big = 2 if y + 24 <= room else 1
                if self.state_t > 1.0 or int(self.state_t * 6) % 2 == 0:
                    g.text(T["new_record"], 10, y, pal.amber, scale=big, outline=pal.balsam)
                y += 12 * big
            else:
                g.text(T["place"].format(n=place), 10, y, pal.verdigris)
                y += 12
        if self.mode == "2p" and res.scores and self.player2 is not None:     # each one's share
            for slot, (pl, sc_) in enumerate(zip((self.player, self.player2), res.scores)):
                g.text(f"{pl.name}: {spec.format_score(int(sc_))}", 10, y, self.player_color(slot))
                y += 12
        if self.turn_over:
            g.text(T["make_room"], 10, y, pal.brick)
            y += 12
        # how close it was: the next thing to aim for on the next go
        score, rec, best = int(res.score), self.sv.get("old_record"), self.sv.get("old_best")
        limit = 106 if self.player.guest and not self.direct else 144     # room above the tiles
        lines = []
        if not self.sv["new_record"]:
            if best is not None and score > best:
                lines.append((T["new_best"], pal.amber))
            elif best is not None and score < best:
                lines.append((T["to_best"].format(s=spec.format_score(best - score)), pal.concrete))
            if rec is not None and score < rec:
                lines.append((T["to_record"].format(s=spec.format_score(rec - score)), pal.concrete))
        for line, c in lines:
            if y + 12 > limit or font.text_width(line) > 176:
                continue
            g.text(line, 10, y, c)
            y += 12
        if self.player.guest and not self.direct:
            g.text(T["name_hint"], 10, max(106, y), pal.concrete)
        pygame.draw.rect(g.lo, pal.dark(pal.daugava, 0.3), (186, 28, 132, 112))
        g.text(T["records"], 252, 31, pal.amber, align="center")
        pair = self.mode == "2p"            # "A+B" names are long: name and score on two lines
        rows = self.cached("board", spec.id, spec.rules, self.mode, 4 if pair else 8)
        for i, r in enumerate(rows):
            c = pal.amber if r["id"] == self.sv["rid"] else pal.plaster
            yy = 44 + i * (24 if pair else 12)
            g.text(f"{i + 1}.{r['name']}", 190, yy, c)
            g.text(spec.format_score(r["score"]), 314, yy + (11 if pair else 0), c, align="right")
        if not rows:
            g.text(T["no_scores"], 252, 70, pal.concrete, align="center")
        pick = self.dwell.update(dt, self.ptr_inp.pointer(), False)
        self.draw_tiles()
        if self.dwell.hover is None:
            self.sv["idle"] = self.sv.get("idle", 0.0) + dt
        else:
            self.sv["idle"] = 0.0
        if self.sv["idle"] > 30.0 and not self.direct:   # nobody choosing: back to the games
            self.go("menu")
            return
        if pick == "again":
            self.start_game(spec)
        elif pick == "other":
            self.go("menu")
        elif pick == "name":
            self.go("name", res=res, rid=self.sv["rid"], new_record=self.sv["new_record"], name="",
                    old_record=self.sv.get("old_record"), old_best=self.sv.get("old_best"))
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
        tiles.append(Tile("erase", (8, 134, 70, 20), T["erase"]))
        tiles.append(Tile("suggest", (86, 134, 70, 20), T["suggest"]))
        tiles.append(Tile("done", (164, 134, 70, 20), T["done"]))
        tiles.append(Tile("cancel", (242, 134, 70, 20), T["cancel"]))
        self.dwell = Dwell(tiles, hold=LETTER_DWELL)

    def suggest_name(self):
        n = self.sv.get("suggested", -1) + 1
        self.sv["suggested"] = n
        start = self.__dict__.setdefault("_suggest_at", random.randrange(len(NICKNAMES)))
        for i in range(len(NICKNAMES)):
            nick = NICKNAMES[(start + n + i) % len(NICKNAMES)]
            if self.store.profile_by_name(nick) is None:
                self.sv["suggested"] = n + i
                return nick
        nick = NICKNAMES[(start + n) % len(NICKNAMES)][:NAME_MAX - 2]
        return nick + str(random.randrange(10, 99))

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
        elif pick == "suggest":                  # spelling with a hand is slow: offer a name
            name = self.suggest_name()
            self.sound.play("blip")
        self.sv["name"] = name
        cursor = "_" if int(self.state_t * 2) % 2 and len(name) < NAME_MAX else ""
        g.text(name + cursor, LO_W / 2, 30, pal.plaster, scale=2, align="center", shadow=pal.balsam)
        self.draw_tiles()
        back = dict(res=self.sv["res"], rid=self.sv["rid"], new_record=self.sv["new_record"],
                    old_record=self.sv.get("old_record"), old_best=self.sv.get("old_best"))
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
            l2 = self.lock2
            if b.track_id == locked:
                col = pal.verdigris if self.lock.state == ENROLLING else pal.amber
            elif l2.state != IDLE and b.track_id == l2.track_id:
                col = pal.verdigris if l2.state == ENROLLING else self.player_color(1)
            else:
                col = pal.concrete
            s, p = self.ghost_points(b)
            p = self._ease_ghost(b.track_id, p)
            surf = self._ghost
            limb = max(3, round(0.11 * s))
            # only the part of the screen the figure covers is cleared, scaled and blended
            pad = limb + max(3, round(0.12 * s)) + 2
            xs, ys = [q[0] for q in p.values()], [q[1] for q in p.values()]
            box = pygame.Rect(int(min(xs)) - pad, int(min(ys)) - pad,
                              int(max(xs) - min(xs)) + 2 * pad + 1, int(max(ys) - min(ys)) + 2 * pad + 1)
            box = box.clip(surf.get_rect())
            if box.w <= 0 or box.h <= 0:
                continue
            surf.set_clip(box)
            surf.fill((0, 0, 0, 0))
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
            surf.set_clip(None)
            big = pygame.transform.scale(surf.subsurface(box), (box.w * k, box.h * k))
            big.set_alpha(self.GHOST_ALPHA)
            g.hd.blit(big, (box.x * k, box.y * k))

    def draw_overlay(self):
        g = self.g
        pygame.draw.rect(g.hd, (20, 14, 22, 170), (0, 0, 104 * g.scale, LO_H * g.scale))
        g.text(self.lock.state, 3, 2, pal.amber, layer="hd")
        self.draw_puppet(52, 172, 0.7)
        m = self.perf["show"]
        if m:                       # screen and camera frames a second, engine ms a frame
            slow = m["fps"] < 50 or m["cam"] < 20
            g.text(f"{m['fps']:.0f} FPS  CAM {m['cam']:.0f}", 3, 104, pal.carmine if slow else pal.plaster,
                   layer="hd")
            g.text(f"{m['step']:.1f}+{m['flip']:.1f} MS  MAX {m['worst']:.0f}", 3, 114, pal.plaster, layer="hd")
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
             "realsense": "DZIĻUMA KAMERA", "webcam": "KAMERA",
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
        kind = info.get("kind") or self.source.name
        line = C.get(kind, str(kind))              # no camera brand names on screen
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
