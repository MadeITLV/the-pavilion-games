"""Rule checks for Tirgus cirtiens. Run: python test_core.py  (or pytest test_core.py)"""
import importlib.util
import os
import random
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tc_core", os.path.join(HERE, "core.py"))
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
STRINGS = tomllib.load(open(os.path.join(HERE, "strings.toml"), "rb"))


def t(key, **f):
    node = STRINGS
    for part in key.split("."):
        node = node[part]
    return node.format(**f)


def playing(seed=1):
    r = core.Rules(t, rng=random.Random(seed))
    while r.state == "intro":
        r.update(1 / 60)
    r.next_spawn = 999          # tests place their own goods
    r.elapsed = 30.0            # past the gentle start, where drops are free
    r.banana_times = []
    return r


def low_chop(r, x=160):
    """A fast hand low across the floor line, where goods roll."""
    return r.swing(x - 30, core.FLOOR_Y - 4, x + 30, core.FLOOR_Y + 2)


def put(r, kind, x=160, y=60, low=False):
    it = core.Item(kind, x, y, 0, 0, r.rng, low=low)
    r.items.append(it)
    return it


def test_money():
    assert core.money(1235) == "12,35" and core.money(5) == "0,05"
    assert core.money_words(1235) == "12 LATU 35 SANTĪMI" and core.money_words(335) == "3 LATI 35 SANTĪMI"
    assert core.money_words(2101) == "21 LATS 1 SANTĪMS"
    assert core.money_words(1011) == "10 LATU 11 SANTĪMU"
    assert core.money_words(200) == "2 LATI"
    assert core.money_words(0) == "0 SANTĪMU"


def test_fast_swing_cuts_and_pays():
    r = playing()
    put(r, "silke")
    assert r.swing(120, 60, 200, 60) == 1
    assert r.score == 35 and not r.items and r.stats["cut"] == 1
    assert any(p.image == "silke_a" for p in r.pieces) and any(p.image == "dilles_zars" for p in r.pieces)


def test_swing_that_misses_cuts_nothing():
    r = playing()
    put(r, "silke", y=60)
    assert r.swing(120, 100, 200, 100) == 0 and r.score == 0


def test_slow_hand_strokes_instead_of_cutting():
    r = playing()
    it = put(r, "silke")
    for _ in range(20):
        r.hand(it.x, it.y, 1.0, 1 / 60)
    assert it in r.items and it.purr > 0 and r.stats["strokes"] == 1 and r.score == 0
    assert r.bubble == "NEGLĀSTI, CĒRT!"


def test_kettlebell_costs_a_crate():
    r = playing()
    put(r, "bumba")
    r.swing(120, 60, 200, 60)
    assert r.lives == 4 and r.score == 0 and r.stats["bumbas"] == 1 and r.shake_t > 0


def test_kettlebell_left_alone_is_free():
    r = playing()
    it = put(r, "bumba", y=core.COUNTER_Y + 10)
    it.vy = 50
    r.update(1 / 60)
    assert r.lives == 5 and not r.items


def test_dropped_good_costs_a_crate_and_three_end_the_round():
    r = playing()
    for _ in range(5):
        it = put(r, "maize", y=core.COUNTER_Y + 10)
        it.vy = 50
        r.update(1 / 60)
    assert r.lives == 0 and r.state == "end" and r.end_reason == "lives"


def test_drops_are_free_at_the_start_and_an_order_brings_a_crate_back():
    r = playing()
    r.elapsed = 3.0
    it = put(r, "maize", y=core.COUNTER_Y + 10)
    it.vy = 50
    r.update(1 / 60)
    assert r.lives == 5 and r.stats["dropped"] == 0 and r.popups[-1].text == "NEKAS, VĒLREIZ!"
    r.elapsed = 30.0
    r.lives = 2
    r.take_order("arbuza_skeles")
    put(r, "arbuzs", x=160, y=core.FLOOR_Y, low=True)
    low_chop(r)
    assert r.lives == 3 and r.crate_back > 0


def test_two_in_one_swing_is_a_combo():
    r = playing()
    put(r, "biete", x=140)
    put(r, "gurkis", x=180)
    r.swing(100, 60, 220, 60)
    assert r.streak == 2 and r.score == 15 + 10 + 20 and r.banner == "DUBULTCIRTIENS!"


def test_recipe_makes_a_dish():
    r = playing()
    r.take_order("silke_kazoka")
    assert sorted(r.wanted()) == ["biete", "kartupelis", "silke"] and "SIĻĶE KAŽOKĀ" in r.bubble
    for kind in ("silke", "biete"):
        put(r, kind)
        r.swing(120, 60, 200, 60)
        r.since_cut = 9
    put(r, "kartupelis", x=160, y=core.FLOOR_Y, low=True)
    assert low_chop(r) == 1
    assert r.dishes == ["silke_kazoka"] and r.score == 35 + 15 + 20 + 150 and r.stats["dishes"] == 1
    assert r.order is None and r.order_wait > 0


def test_only_the_order_cooks_and_a_new_one_follows():
    r = playing()
    r.take_order("maizes_zupa")
    put(r, "arbuzs", x=160, y=core.FLOOR_Y, low=True)
    low_chop(r)
    assert not r.dishes and r.wanted() == ["maize", "maize"]
    for _ in range(2):
        put(r, "maize")
        r.swing(120, 60, 200, 60)
        r.since_cut = 9
    assert r.dishes == ["maizes_zupa"]
    for _ in range(120):
        r.update(1 / 60)
    assert r.order and r.order["name"] != "maizes_zupa"


def test_the_order_is_thrown_often_enough_to_finish():
    done = 0
    for seed in range(20):
        r = core.Rules(t, rng=random.Random(seed), tuning=dict(lives=999))
        while r.day == 1:                              # one market day
            r.update(1 / 60)
            for it in list(r.items):                   # a perfect customer cuts everything
                if it.low and 100 < it.x < 220:
                    r.cut(it, 0)
                elif not it.low and it.kind != "bumba" and it.vy > 0:
                    r.cut(it, 0)
        done += r.stats["dishes"]
    assert done / 20 >= 5, done / 20


def test_closing_sale_pays_double_and_forgives_drops():
    r = playing()
    r.time_left = r.k["sale_seconds"] + 0.01
    put(r, "bumba")
    r.update(1 / 30)
    assert r.sale and r.banner == "IZPĀRDOŠANA!" and not r.items
    put(r, "silke")
    r.swing(120, 60, 200, 60)
    assert r.score == 70 and r.stats["sale_cut"] == 1
    it = put(r, "maize", y=core.COUNTER_Y + 10)
    it.vy = 50
    r.update(1 / 60)
    assert r.lives == 5 and it not in r.items
    for _ in range(60 * 3):
        r.update(1 / 60)
    assert len(r.items) >= 4 and not any(i.kind == "bumba" for i in r.items)


def test_rolling_goods_are_chopped_low_and_nothing_needs_a_foot():
    r = playing()
    put(r, "arbuzs", x=160, y=core.FLOOR_Y, low=True)
    r.take_order("arbuza_skeles")
    assert r.swing(120, 60, 200, 60) == 0                 # a chop over the counter goes over it
    assert low_chop(r) == 1 and r.dishes == ["arbuza_skeles"]
    assert not hasattr(r, "kick")
    assert core.FLOOR_Y <= 152                            # a hand hanging by the thigh is at about 160: in reach


def test_no_last_day_the_same_score_for_the_same_seed_and_only_the_crates_end_it():
    def run(seed, lives):
        r = core.Rules(t, rng=random.Random(seed), tuning=dict(lives=lives))
        n = 0
        while r.state != "done" and n < 60 * 150:
            r.update(1 / 60)
            if n % 20 == 0:
                r.swing(40, 50, 280, 60)
            n += 1
        return r
    a, b = run(5, 999), run(5, 999)
    assert a.state == "play" and a.day == 3 and not a.sale        # two sales behind it, still open
    assert a.difficulty() > 2.0                                   # and harder than on the first day
    c = run(5, 3)
    assert c.state == "done" and c.end_reason == "lives"
    assert a.score == b.score > 0 and a.detail() == b.detail()
    assert t(a.rank_key())


def test_every_string_the_rules_can_ask_for_exists():
    keys = ["go", "sign", "pop.purr", "pop.clang", "pop.dropped", "combo.2", "bumba.ouch",
            "tante.start", "tante.fresh", "tante.dill", "tante.take", "tante.banana", "tante.stroke",
            "tante.bumba", "tante.end_time", "tante.end_lives", "sale", "tante.sale", "day", "tante.day",
            "hud.order", "hud.double", "pop.oops"]
    keys += ["dish." + name for name, _, _ in core.RECIPES] + [k for _, k in core.RANKS]
    for k in keys:
        assert t(k)
    assert t("tante.order", dish="X") and t("combo.n", n=3) and t("tante.bill", sum="1 LATS")
    for name, _, _ in core.RECIPES:
        assert os.path.exists(os.path.join(HERE, "assets", "hd", name + ".png"))
    for kind in core.GOODS:
        assert os.path.exists(os.path.join(HERE, "assets", "hd", kind + ".png"))


def test_a_cheering_crowd_gets_a_banana():
    r = playing()
    r.cheer_cd = 0
    n = len(r.items)
    assert r.cheer() and len(r.items) == n + 1 and r.items[-1].kind == "banans"
    assert not r.cheer()                       # then a wait
    r.cheer_cd = 0
    r.start_sale()
    assert not r.cheer()                       # the closing sale is busy enough

def test_two_players_get_more_thrown_at_them():
    def thrown(players):
        r = core.Rules(t, rng=random.Random(4), players=players)
        while r.state == "intro":
            r.update(1 / 60)
        n = 0
        for _ in range(13 * 60):                   # the gentle start: nothing dropped ends the round
            before = len(r.items)
            r.update(1 / 60)
            n += max(0, len(r.items) - before)
        return n
    assert thrown(2) > thrown(1) * 1.2

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
