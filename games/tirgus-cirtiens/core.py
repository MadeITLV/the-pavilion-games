"""Tirgus cirtiens: the rules, with no engine and no pygame in sight.

Everything is in the engine's 320x180 screen units. game.py feeds this module
pointers and swings, and reads the lists below to draw the frame.
"""
import math
import random

W, H = 320, 180
COUNTER_Y = 118          # top edge of the counter: goods rise from behind it and drop back behind it
FLOOR_Y = 150            # where low goods roll: low, but where a hand held down by the thigh still reaches.
                         # Nothing in this game asks for feet: the camera may see no lower than the knees

TUNING = dict(
    round_seconds=60.0,   # one market day. There is no last day: the round ends when the crates run out
    max_difficulty=3.0,   # how many days the pace keeps climbing
    lives=5,
    gentle_seconds=20.0,  # at the start a drop costs nothing: time to find the move
    gravity=225.0,
    cut_speed=2.0,        # hand speed (arm lengths per second) that cuts; keep equal to swing min_speed
    stroke_min=0.25,      # slower than this the hand is just resting
    stroke_time=0.18,     # seconds of slow hand on an item before it purrs
    combo_window=0.4,     # seconds between cuts that still count as one chop
    low_speed=92.0,       # rolling speed of floor goods
    first_bumba=8.0,      # no kettlebell before this many seconds
    order_bias=0.45,      # chance that a thrown good is one the order still needs
    order_pause=1.4,      # seconds between a finished order and the next one
    sale_seconds=8.0,     # the closing sale: the last seconds of a full round
    two_gap=0.7,          # two players: the gap between throws shrinks to this share
    sale_gap=0.55,        # seconds between throws during the sale
    sale_factor=2,        # prices are multiplied by this during the sale
    cheer_gap=12.0,       # seconds between two bananas thrown for a cheering crowd
)

# price in santīmi, radius in screen units, whether a drop costs a crate
GOODS = dict(
    silke=dict(price=35, r=12),
    maize=dict(price=40, r=13),
    kaposts=dict(price=30, r=14),
    biete=dict(price=15, r=11),
    gurkis=dict(price=10, r=11),
    dilles=dict(price=5, r=12),
    arbuzs=dict(price=90, r=15, low=True),
    kartupelis=dict(price=20, r=11, low=True),
    banans=dict(price=200, r=12, bonus=True),
    bumba=dict(price=0, r=13, forbidden=True),
)
HIGH = ["silke", "maize", "kaposts", "biete", "gurkis", "dilles"]
HIGH_WEIGHTS = [5, 4, 4, 4, 4, 3]

# dish: (ingredients, bonus in santīmi). One of them at a time is the customer's
# order, shown on a card. Cutting what the card asks for fills it.
RECIPES = [
    ("silke_kazoka", {"silke": 1, "biete": 1, "kartupelis": 1}, 150),
    ("skabeti_kaposti", {"kaposts": 2}, 80),
    ("mazsaliti_gurki", {"gurkis": 1, "dilles": 1}, 60),
    ("maizes_zupa", {"maize": 2}, 70),
    ("arbuza_skeles", {"arbuzs": 1}, 50),
]
MAX_DISHES = 5
RANKS = [(0, "rank.0"), (700, "rank.1"), (2500, "rank.2"), (5000, "rank.3")]


def money(n):
    """1235 -> '12,35'"""
    return f"{n // 100},{n % 100:02d}"


def _form(n, one, few, many):
    """Latvian noun form after a number: 1 lats, 2 lati, 10 latu, 21 lats."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if n % 10 == 0 or 10 <= n % 100 <= 20:
        return many
    return few


def money_words(n):
    """1235 -> '12 LATI 35 SANTĪMI', the way the tante shouts it."""
    ls, s = n // 100, n % 100
    parts = []
    if ls:
        parts.append(f"{ls} {_form(ls, 'LATS', 'LATI', 'LATU')}")
    if s or not ls:
        parts.append(f"{s} {_form(s, 'SANTĪMS', 'SANTĪMI', 'SANTĪMU')}")
    return " ".join(parts)


def seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    d2 = dx * dx + dy * dy
    t = 0.0 if d2 == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / d2))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


class Item:
    def __init__(self, kind, x, y, vx, vy, rng, low=False):
        self.kind, self.x, self.y, self.vx, self.vy = kind, x, y, vx, vy
        self.r = GOODS[kind]["r"]
        self.low = low
        self.rot = rng.uniform(0, 360)
        self.vrot = rng.uniform(-220, 220)
        self.stroke = 0.0     # seconds a slow hand has rested on it
        self.purr = 0.0       # > 0 while it is enjoying being stroked
        self.age = 0.0
        self.hop = rng.uniform(0, 3)


class Piece:
    """Half of a cut good, a struck kettlebell, a dill sprig, a heart or a spark."""
    def __init__(self, image, x, y, vx, vy, rot, vrot, life, h=None, gravity=1.0):
        self.image, self.x, self.y, self.vx, self.vy = image, x, y, vx, vy
        self.rot, self.vrot, self.life, self.life0 = rot, vrot, life, life
        self.h, self.gravity = h, gravity


class Popup:
    def __init__(self, text, x, y, color, life=0.9, scale=1):
        self.text, self.x, self.y, self.color, self.life, self.scale = text, x, y, color, life, scale


class Rules:
    def __init__(self, t, rng=None, record=None, tuning=None, players=1):
        """t(key, **fields) returns a string from the text table."""
        self.t = t
        self.pace = 1.0                 # gap between throws, times this: the adapter sets it from the dial
        self.players = players          # 2: four hands at one counter, and the tante throws faster
        self.rng = rng or random.Random(0)
        self.record = record
        self.k = dict(TUNING, **(tuning or {}))
        self.state = "intro"            # intro, play, end, done
        self.state_t = 0.0
        self.time_left = self.k["round_seconds"]
        self.elapsed = 0.0
        self.lives = self.k["lives"]
        self.score = 0
        self.items, self.pieces, self.popups = [], [], []
        self.dishes = []                # names, oldest first
        self.dish_pop = 0.0             # > 0 while the newest dish is popping in
        self.order = None               # dict(name, need, have, bonus) or None between orders
        self.order_wait = 0.0           # seconds until the next order is called
        self.last_order = ""
        self.sale = False               # the closing sale is on
        self.day = 1                    # market days so far: each ends in a sale and the next is busier
        self.crate_back = 0.0           # > 0 while a returned crate is popping in
        self.cheer_cd = 3.0             # seconds until the crowd can earn the next banana
        self.sounds = []                # names to play; game.py drains this every tick
        self.events = []                # (what, x, y, info) for game feel; game.py drains this too
        self.banner, self.banner_t = "", 0.0
        self.bubble, self.bubble_t = "", 0.0
        self.throw_t = 0.0              # > 0 while the tante's arm is up
        self.shake_t = 0.0
        self.flash_t = 0.0
        self.streak, self.since_cut = 0, 9.0
        self.next_spawn = 0.6
        self.scold_cd = 0.0
        self.next_bill = 15.0
        self.end_reason = ""
        self.trail = []                 # recent fast hand positions: (x, y, age)
        self.banana_times = sorted([self.rng.uniform(16, 26), self.rng.uniform(38, 50)])
        self.stats = dict(cut=0, dishes=0, bumbas=0, best_combo=0, strokes=0, dropped=0, sale_cut=0)
        self.say("tante.start", 2.2)

    # ------------------------------------------------------------ small helpers
    def say(self, key, secs=1.8, **f):
        self.bubble, self.bubble_t = self.t(key, **f), secs

    def show(self, key, secs=1.2, **f):
        self.banner, self.banner_t = self.t(key, **f), secs

    def sfx(self, name):
        self.sounds.append(name)

    def event(self, what, x=160.0, y=90.0, **info):
        """Note something that happened, and where, so game.py can make it feel good.
        Nothing in the rules reads this list."""
        self.events.append((what, x, y, info))

    def difficulty(self):
        """0 at the start, 1 after the first day, and on up: every day is harder than the last."""
        return min(self.k["max_difficulty"], self.elapsed / self.k["round_seconds"])

    # ------------------------------------------------------------ the people watching
    @property
    def cheer_ready(self):
        return self.state == "play" and self.cheer_cd <= 0 and not self.sale

    def cheer(self):
        """The crowd behind the player cheered: the tante throws them a banana."""
        if not self.cheer_ready:
            return False
        self.cheer_cd = self.k["cheer_gap"]
        self.throw("banans")
        self.items[-1].vy *= 1.08
        self.say("tante.crowd", 1.8)
        self.event("banana", self.items[-1].x, self.items[-1].y)
        self.stats["cheers"] = self.stats.get("cheers", 0) + 1
        return True

    # ------------------------------------------------------------ orders
    def take_order(self, name=None):
        """The next customer wants a dish. name picks it, else any but the last one."""
        if name is None:
            name = self.rng.choice([n for n, _, _ in RECIPES if n != self.last_order])
        need, bonus = next((dict(nd), b) for n, nd, b in RECIPES if n == name)
        self.order = dict(name=name, need=need, have={k: 0 for k in need}, bonus=bonus)
        self.last_order = name
        self.say("tante.order", 2.2, dish=self.t("dish." + name).rstrip("!"))
        self.sfx("blip")

    def wanted(self):
        """Kinds the order still lacks, each once per missing piece."""
        if not self.order:
            return []
        o = self.order
        return [k for k, n in o["need"].items() for _ in range(n - o["have"][k])]

    # ------------------------------------------------------------ throwing
    def throw(self, kind):
        x = self.rng.uniform(84, 236)
        vy = -self.rng.uniform(176, 214)
        vx = self.rng.uniform(-28, 28) + (160 - x) * 0.12
        self.items.append(Item(kind, x, COUNTER_Y + 4, vx, vy, self.rng))
        self.throw_t = 0.35

    def roll(self, kind):
        left = self.rng.random() < 0.5
        v = self.k["low_speed"] * (1.0 + 0.25 * self.difficulty())
        it = Item(kind, -18 if left else W + 18, FLOOR_Y, v if left else -v, 0.0, self.rng, low=True)
        it.vrot = 360 if left else -360
        self.items.append(it)

    def spawn_wave(self):
        d = self.difficulty()
        n = 1
        if d > 0.15 and self.rng.random() < 0.45 + 0.4 * d:
            n = 2
        if d > 0.55 and self.rng.random() < min(0.8, 0.35 * max(1.0, d)):
            n = 3
        bumba_done = False
        if self.sale:
            n = self.rng.choice((2, 2, 3))
        flying = [i.kind for i in self.items]
        want_high = [k for k in self.wanted() if not GOODS[k].get("low") and k not in flying]
        want_low = [k for k in self.wanted() if GOODS[k].get("low")]
        for _ in range(n):
            p_bumba = 0.0 if self.elapsed < self.k["first_bumba"] or self.sale else min(0.4, 0.10 + 0.14 * d)
            if not bumba_done and self.rng.random() < p_bumba:
                self.throw("bumba")
                bumba_done = True
            elif want_high and self.rng.random() < self.k["order_bias"]:
                self.throw(want_high.pop(self.rng.randrange(len(want_high))))
            else:
                self.throw(self.rng.choices(HIGH, HIGH_WEIGHTS)[0])
        soon = self.elapsed > (4 if want_low else 10)
        if soon and not any(i.low for i in self.items) and self.rng.random() < (0.55 if want_low else 0.3):
            self.roll(want_low[0] if want_low else self.rng.choice(["arbuzs", "kartupelis", "kartupelis"]))
        if self.rng.random() < 0.12 and self.bubble_t <= 0:
            self.say(self.rng.choice(["tante.fresh", "tante.dill", "tante.take"]))
        self.sfx("blip")
        self.event("throw", 60, 80)
        lo, hi = 1.7, 1.0
        self.next_spawn = max(0.5, lo + (hi - lo) * d) * self.rng.uniform(0.85, 1.15)
        if self.players == 2:
            self.next_spawn *= self.k["two_gap"]
        self.next_spawn *= self.pace
        if self.sale:
            self.next_spawn = self.k["sale_gap"] * self.rng.uniform(0.85, 1.15)

    # ------------------------------------------------------------ player moves
    def swing(self, x0, y0, x1, y1):
        """A fast hand travelled from (x0, y0) to (x1, y1). Cuts everything on the way."""
        if self.state != "play":
            return 0
        hit = [i for i in self.items if seg_dist(i.x, i.y, x0, y0, x1, y1) <= i.r + 3]     # rolling goods too
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        for it in hit:
            if GOODS[it.kind].get("forbidden"):
                self.hit_bumba(it)
            else:
                self.cut(it, ang)
        return len(hit)

    def hand(self, x, y, speed, dt):
        """Called every tick for each tracked hand. A slow hand strokes instead of cutting."""
        if self.state != "play":
            return
        if speed >= self.k["cut_speed"]:
            self.trail.append([x, y, 0.0])
            return
        if speed < self.k["stroke_min"]:
            return
        for it in self.items:
            if it.low or math.hypot(it.x - x, it.y - y) > it.r + 2:
                continue
            it.stroke += dt
            if it.stroke >= self.k["stroke_time"] and it.purr <= 0:
                it.purr, it.stroke = 1.2, 0.0
                it.vy = min(it.vy, -40)          # a stroked herring floats a little, out of pure bliss
                self.stats["strokes"] += 1
                self.popups.append(Popup(self.t("pop.purr"), it.x, it.y - it.r - 6, "carmine"))
                for k in range(3):
                    self.pieces.append(Piece("sirds", it.x + self.rng.uniform(-8, 8), it.y - 6,
                                             self.rng.uniform(-14, 14), -self.rng.uniform(30, 50), 0, 0, 0.9, h=8, gravity=0.0))
                self.sfx("blip")
                self.event("stroke", it.x, it.y, kind=it.kind)
                if self.scold_cd <= 0:
                    self.say("tante.stroke", 1.8)
                    self.scold_cd = 3.0

    # ------------------------------------------------------------ outcomes
    def cut(self, it, ang):
        self.items.remove(it)
        g = GOODS[it.kind]
        self.stats["cut"] += 1
        self.streak = self.streak + 1 if self.since_cut <= self.k["combo_window"] else 1
        self.since_cut = 0.0
        self.stats["best_combo"] = max(self.stats["best_combo"], self.streak)
        gain = g["price"] * (self.k["sale_factor"] if self.sale else 1)
        if self.sale:
            self.stats["sale_cut"] += 1
        self.popups.append(Popup("+" + money(gain), it.x, it.y - it.r, "amber" if g.get("bonus") else "plaster"))
        if self.streak == 2:
            gain += 20
            self.show("combo.2")
        elif self.streak >= 3:
            gain += 25 * self.streak
            self.show("combo.n", n=self.streak)
        self.score += gain
        self.event("cut", it.x, it.y, kind=it.kind, low=it.low, ang=ang, gain=gain,
                   streak=self.streak, bonus=bool(g.get("bonus")))
        # the two halves fly apart across the cut, which runs along the swing
        rot = -ang + 90
        nx, ny = math.cos(math.radians(ang + 90)), math.sin(math.radians(ang + 90))
        for side, sgn in (("_a", 1), ("_b", -1)):
            self.pieces.append(Piece(it.kind + side, it.x, it.y, it.vx * 0.4 + sgn * nx * 46, min(it.vy, 0) * 0.3 + sgn * ny * 46 - 30,
                                     rot, sgn * self.rng.uniform(120, 300), 1.3))
        for _ in range(6):                           # everything bleeds dill
            a = self.rng.uniform(0, 6.28)
            v = self.rng.uniform(30, 90)
            self.pieces.append(Piece("dilles_zars", it.x, it.y, math.cos(a) * v, math.sin(a) * v - 40,
                                     self.rng.uniform(0, 360), self.rng.uniform(-400, 400), self.rng.uniform(0.6, 1.1), h=9, gravity=0.6))
        self.pieces.append(Piece("zvaigzne", it.x, it.y, 0, 0, self.rng.uniform(0, 90), 200, 0.22, h=22, gravity=0.0))
        self.sfx("coin" if g.get("bonus") else "hit")
        o = self.order
        if o and it.kind in o["need"] and o["have"][it.kind] < o["need"][it.kind]:
            o["have"][it.kind] += 1
            if o["have"] == o["need"]:
                self.cook()

    def cook(self):
        """The order is complete: the dish lands on the counter and pays its bonus."""
        o, self.order = self.order, None
        self.order_wait = self.k["order_pause"]
        self.dishes.append(o["name"])
        if len(self.dishes) > MAX_DISHES:
            self.dishes.pop(0)
        self.dish_pop = 0.4
        self.score += o["bonus"]
        self.stats["dishes"] += 1
        self.show("dish." + o["name"], 1.6)
        self.popups.append(Popup("+" + money(o["bonus"]), 160, COUNTER_Y - 30, "amber", 1.2))
        self.sfx("fanfare")
        self.event("dish", 160, COUNTER_Y - 30, name=o["name"], bonus=o["bonus"])
        if self.lives < self.k["lives"]:              # a served customer brings a crate back
            self.lives += 1
            self.crate_back = 0.8

    def start_sale(self):
        """Closing time: everything flies at once, pays double and nothing dropped counts."""
        self.sale = True
        self.items = [i for i in self.items if not GOODS[i.kind].get("forbidden")]
        self.show("sale", 2.0)
        self.say("tante.sale", 2.4)
        self.sfx("fanfare")
        self.event("sale", 160, 60)
        self.next_spawn = 0.3

    def next_day(self):
        """The sale is over and the stall opens again, busier than yesterday."""
        self.day += 1
        self.stats["days"] = self.day
        self.time_left = self.k["round_seconds"]
        self.sale = False
        self.show("day", 1.6)
        self.say("tante.day", 2.4)
        self.event("day", 160, 60)
        self.next_spawn = 1.2

    def hit_bumba(self, it):
        self.items.remove(it)
        self.stats["bumbas"] += 1
        self.pieces.append(Piece("bumba", it.x, it.y, it.vx, 60, it.rot, 500, 1.5))
        self.shake_t, self.flash_t = 0.5, 0.25
        self.show("bumba.ouch", 1.2)
        self.say("tante.bumba", 2.0)
        self.sfx("lose")
        self.event("bumba", it.x, it.y)
        self.lose_life()

    def lose_life(self):
        self.lives -= 1
        if self.lives <= 0 and self.state == "play":
            self.finish("lives")

    def finish(self, reason):
        self.state, self.state_t, self.end_reason = "end", 0.0, reason
        self.banner_t = 0
        self.say("tante.end_" + reason, 3.0)
        self.sfx("lose" if reason == "lives" else "fanfare")
        self.event("finish", reason=reason)

    # ------------------------------------------------------------ the tick
    def update(self, dt):
        self.state_t += dt
        for name in ("banner_t", "bubble_t", "throw_t", "shake_t", "flash_t", "scold_cd", "dish_pop", "order_wait", "crate_back", "cheer_cd"):
            setattr(self, name, max(0.0, getattr(self, name) - dt))
        for p in self.popups:
            p.life -= dt
            p.y -= 22 * dt
        self.popups = [p for p in self.popups if p.life > 0]
        for tr in self.trail:
            tr[2] += dt
        self.trail = [tr for tr in self.trail if tr[2] < 0.18]

        if self.state == "intro":
            if self.state_t >= 2.4:
                self.state, self.state_t = "play", 0.0
                self.show("go", 0.8)
                self.order_wait = 1.5
                self.event("go")
            return
        if self.state == "end":
            self._move_pieces(dt)                    # cut halves finish falling, whole goods hang frozen
            if self.state_t >= 2.6:
                self.state = "done"
            return
        if self.state == "done":
            return

        self.elapsed += dt
        self.time_left -= dt
        self.since_cut += dt
        if self.time_left <= 0:
            self.next_day()

        if not self.sale and self.time_left <= self.k["sale_seconds"]:
            self.start_sale()
        if self.order is None and self.order_wait <= 0 and self.time_left > 12:
            self.take_order()
        self.next_spawn -= dt
        if self.next_spawn <= 0:
            self.spawn_wave()
        if self.banana_times and self.elapsed >= self.banana_times[0]:
            self.banana_times.pop(0)
            self.throw("banans")
            self.items[-1].vy *= 1.08
            self.say("tante.banana", 1.6)
            self.event("banana", self.items[-1].x, self.items[-1].y)
        if self.elapsed >= self.next_bill:
            self.next_bill += 15.0
            if self.score > 0 and not self.sale:
                self.say("tante.bill", 2.2, sum=money_words(self.score))

        g = self.k["gravity"]
        for it in list(self.items):
            it.age += dt
            it.purr = max(0.0, it.purr - dt)
            if it.low:
                it.x += it.vx * dt
                it.rot += it.vrot * dt
                if it.kind == "kartupelis":          # potatoes hop
                    it.y = FLOOR_Y - abs(math.sin(it.age * 7 + it.hop)) * 12
                if it.x < -24 or it.x > W + 24:
                    self.drop(it)
                continue
            it.vy += g * dt * (0.35 if it.purr > 0 else 1.0)
            it.x += it.vx * dt
            it.y += it.vy * dt
            it.rot += it.vrot * dt * (0.2 if it.purr > 0 else 1.0)
            if it.x < it.r or it.x > W - it.r:
                it.vx = -it.vx
                it.x = max(it.r, min(W - it.r, it.x))
            if it.vy > 0 and it.y > COUNTER_Y + 6:
                self.drop(it)
        self._move_pieces(dt)

    def _move_pieces(self, dt):
        g = self.k["gravity"]
        for p in self.pieces:
            p.life -= dt
            p.vy += g * p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.rot += p.vrot * dt
        self.pieces = [p for p in self.pieces if p.life > 0 and p.y < H + 40]

    def drop(self, it):
        self.items.remove(it)
        g = GOODS[it.kind]
        if g.get("forbidden"):
            self.sfx("blip")                          # the kettlebell lands with a clang, no harm done
            self.popups.append(Popup(self.t("pop.clang"), it.x, COUNTER_Y - 10, "concrete"))
            self.event("clang", it.x, COUNTER_Y)
            return
        if g.get("bonus"):
            return
        if self.sale:
            return                                    # closing time: she is not counting any more
        if self.elapsed < self.k["gentle_seconds"]:
            self.popups.append(Popup(self.t("pop.oops"), max(20, min(W - 20, it.x)),
                                     (FLOOR_Y if it.low else COUNTER_Y) - 12, "concrete", 1.0))
            self.sfx("miss")
            return
        self.stats["dropped"] += 1
        x = max(20, min(W - 20, it.x))
        self.popups.append(Popup(self.t("pop.dropped"), x, (FLOOR_Y if it.low else COUNTER_Y) - 12, "carmine", 1.0))
        self.sfx("miss")
        self.event("drop", x, FLOOR_Y if it.low else COUNTER_Y, kind=it.kind, low=it.low)
        self.lose_life()

    # ------------------------------------------------------------ result
    def rank_key(self):
        key = RANKS[0][1]
        for limit, k in RANKS:
            if self.score >= limit:
                key = k
        return key

    def detail(self):
        return dict(self.stats, reason=self.end_reason)
