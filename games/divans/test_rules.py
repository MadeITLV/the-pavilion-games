"""Run from games/: uv run pytest divans"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import random

import rules
from rules import Round, Thing

DT = 1 / 30


def playing(players=1, seed=1):
    r = Round(seed, players=players)
    while r.phase == "READY":
        r.update(DT, (96, 96))
    r.things.clear()
    r.next_x = 9999.0
    return r


def run(r, seconds, ends=(96, 96)):
    ev = []
    for _ in range(round(seconds / DT)):
        r.update(DT, ends)
        ev += r.events
    return ev


def put(r, kind, x, top=None, bottom=None):
    th = Thing(kind, x, top, bottom)
    r.things.append(th)
    r.seen += 1
    return th


def test_ends_follow_the_hands_and_stay_in_reach():
    r = playing()
    run(r, 1.0, (50, 120))
    assert abs(r.ends[0] - 50) < 1 and abs(r.ends[1] - 120) < 1
    run(r, 1.0, (0, 400))
    assert r.ends == [rules.TOP, rules.LOW] or (abs(r.ends[0] - rules.TOP) < 1 and abs(r.ends[1] - rules.LOW) < 1)
    before = list(r.ends)
    run(r, 0.5, (None, None))                     # hands not seen: the sofa stays where it was
    assert r.ends == before


def test_a_lamp_is_cleared_low_and_bumped_high():
    r = playing(); r.seen = 9
    put(r, "LAMPA", r.rx + 5, top=85)
    ev = run(r, 6.0, (110, 110))
    assert [e[0] for e in ev] == ["clear"] and r.score == rules.CLEAR and r.cushions == 3
    put(r, "LAMPA", r.rx + 5, top=85)
    ev = run(r, 6.0, (70, 70))
    assert [e[0] for e in ev] == ["bump"] and r.cushions == 2 and r.streak == 0 and r.score == rules.CLEAR


def test_the_right_end_meets_a_box_first_then_the_left():
    r = playing(); r.seen = 9
    box = put(r, "KASTES", r.rx + 2, bottom=96)
    run(r, 0.3, (110, 70))                        # only the right end is up: fine while the box is under it
    assert not box.hit
    ev = run(r, 6.0, (110, 70))                   # the left end never followed
    assert [e[0] for e in ev if e[0] != "cat_off"] == ["bump"]
    box = put(r, "KASTES", r.rx + 2, bottom=96)
    ev = run(r, 6.0, (70, 70))
    assert [e[0] for e in ev if e[0] != "cat_back"] == ["clear"]


def test_a_pass_by_a_whisker_pays_more_and_streaks_multiply():
    r = playing(); r.seen = 9
    put(r, "CAURULE", r.rx + 2, top=85)
    ev = run(r, 5.0, (94, 94))                    # 94 - 6 - 85 = 3 units of air
    assert ev[0][3]["near"] and r.score == rules.CLEAR + rules.NEAR
    r.streak = rules.STREAK_N
    put(r, "CAURULE", r.rx + 2, top=70)
    run(r, 5.0, (110, 110))
    assert r.score == rules.CLEAR + rules.NEAR + rules.CLEAR * 2


def test_first_bumps_are_free_and_the_last_one_wedges_the_sofa():
    r = playing(); r.seen = 1
    put(r, "LAMPA", r.rx + 2, top=85); r.seen = 1
    ev = run(r, 4.0, (70, 70))
    assert ev[0][3]["free"] and r.cushions == 3
    r.seen, r.cushions, r.play = 9, 0, 20.0
    put(r, "LAMPA", r.rx + 2, top=85)
    ev = run(r, 4.0, (70, 70))
    assert ev[0][0] == "stuck" and r.phase == "END" and not r.won
    run(r, rules.END_CARD + 0.1)
    assert r.done and not r.result()["details"]["home"]


def test_the_cat_slides_off_a_tilted_sofa_and_comes_back_at_the_landing():
    r = playing()
    run(r, 2.0, (100, 92))                        # a gentle slope: the cat stays
    assert r.cat_on and abs(r.cat) < 0.05
    ev = run(r, 4.0, (120, 60))                   # right end high: the cat goes left
    assert not r.cat_on and ("cat_off" in [e[0] for e in ev]) and [e for e in ev if e[0] == "cat_off"][0][3]["side"] == -1
    score = r.score
    r.climb = rules.FLOOR_S - 0.05
    run(r, 0.2)
    assert r.floor == 2 and r.cat_on and r.score == score + rules.FLOOR_POINTS      # no cat bonus for that floor
    r.climb = 2 * rules.FLOOR_S - 0.05
    run(r, 0.2)
    assert r.floor == 3 and r.score == score + 2 * rules.FLOOR_POINTS + rules.CAT_POINTS


def test_five_floors_bring_the_sofa_home():
    r = playing()
    run(r, rules.FLOORS * rules.FLOOR_S + 0.2)
    assert r.won and r.houses == 1
    assert r.phase == "PLAY" and r.floor == 1 and r.left > rules.FLOORS * rules.FLOOR_S - 1     # the next house
    want = rules.FLOORS * (rules.FLOOR_POINTS + rules.CAT_POINTS) + rules.HOME_POINTS + 3 * rules.CUSHION_POINTS
    assert r.score == want, (r.score, want)
    res = r.result()
    assert sum(res["by"]) == res["score"] and res["details"]["cat_floors"] == rules.FLOORS
    v = r.speed()
    run(r, rules.FLOORS * rules.FLOOR_S)
    assert r.houses == 2 and r.speed() > v and not r.done      # and so on, faster every time


def test_a_cheer_brings_a_cushion_back_then_waits():
    r = playing(); r.cushions = 1
    assert r.cheer() and r.cushions == 2 and not r.cheer()
    run(r, rules.CHEER_GAP + 0.1)
    r.cushions = 3
    score = r.score
    assert r.cheer() and r.score == score + rules.CHEER_POINTS


def test_two_players_carry_a_longer_sofa():
    r = playing(players=2)
    assert (r.lx, r.rx) == rules.SPAN[2] and r.rx - r.lx > rules.SPAN[1][1] - rules.SPAN[1][0]
    r.seen = 9
    put(r, "RATI", r.rx + 2, bottom=96)
    ev = run(r, 8.0, (70, 70))
    assert [e[0] for e in ev] == ["clear"]


class Dial:
    level = 0.4
    def hit(self): pass
    def miss(self): pass


def test_a_whole_round_is_the_same_twice_and_a_careful_carrier_gets_home():
    def carrier(seed):
        r = Round(seed, flow=Dial())
        log = []
        while not r.done and r.houses < 1:
            want = rules.carry(r)
            r.update(DT, want)
            log += [e[0] for e in r.events]
        return r, log
    a, la = carrier(5)
    b, lb = carrier(5)
    assert la == lb and a.score == b.score
    assert a.won and a.clears >= 8, (a.won, a.clears, a.bumps, a.floor)
