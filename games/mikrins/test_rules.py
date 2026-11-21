"""Run from games/: uv run pytest mikrins"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rules
from rules import Round, Thing

DT = 1 / 30
KERB = 0.7 / (rules.EDGE * rules.REACH)      # the wheel held so the minibus runs along the kerb


def driving(seed=1):
    r = Round(seed)
    while r.phase == "READY":
        r.update(DT)
    r.next_in = r.next_stop = 999.0
    r.drive = rules.WARM_UP + 13.0          # past the warm-up and the free first crash
    return r


def run(r, seconds, steer=0.0, hands=True):
    ev = []
    for _ in range(round(seconds / DT)):
        r.update(DT, steer, hands)
        ev += r.events
    return ev


def put(r, kind, x, z=1.0, n=1):
    th = Thing(kind, x, z, n)
    r.things.append(th)
    return th


def test_the_minibus_goes_where_the_wheel_points_and_no_hands_means_the_middle():
    r = driving()
    run(r, 0.2, 1.0)
    assert 0.2 < r.x < 0.4                                # it takes a moment to get across
    run(r, 2.0, 1.0)
    assert abs(r.x - rules.EDGE) < 0.01
    run(r, 2.0, 0.5)                                      # half a turn holds it short of the kerb lane's edge
    assert abs(r.x - 0.5 * rules.REACH * rules.EDGE) < 0.01
    run(r, 2.0, 0.0, hands=False)
    assert abs(r.x) < 0.01
    run(r, 3.0, -1.0)
    assert abs(r.x + rules.EDGE) < 0.01


def test_people_at_the_kerb_get_in_only_if_you_pass_close():
    r = driving(); r.x = 0.7
    put(r, "LAUDIS", 1.0, n=2)
    ev = run(r, 2.0, KERB)
    assert ev[0][0] == "pickup" and r.aboard == 2 and r.score == rules.FARE * 2
    put(r, "LAUDIS", 1.0, n=3)
    ev = run(r, 2.0)
    assert ev[0][0] == "left_behind" and r.aboard == 2 and r.missed == 3 and r.streak == 0


def test_people_across_the_street_pay_more_and_want_the_far_kerb():
    r = driving(); r.x = 0.7
    put(r, "LAUDIS", -1.0, n=2)
    ev = run(r, 2.0, KERB)                                # still at the right kerb: they stay
    assert ev[0][0] == "left_behind" and ev[0][1] < 0 and r.missed == 2
    put(r, "LAUDIS", -1.0, n=2)
    ev = run(r, 2.0, -1.0)
    assert ev[0][0] == "pickup" and r.far == 2 and r.score == (rules.FARE + rules.FAR_FARE) * 2


def test_the_far_kerb_is_only_for_a_driver_doing_well_and_never_twice_running():
    far = 0
    for seed in range(6):
        r, sides, streak_then = Round(seed), [], []
        while not r.done and r.drive < rules.SHIFT - 1:
            r.update(DT, rules.driver(r))
            for th in r.things:
                if th.kind == "LAUDIS" and not getattr(th, "seen", False):
                    th.seen = True
                    sides.append(th.side)
                    streak_then.append((th.side, r.streak, r.drive))
        assert all(not (a < 0 and b < 0) for a, b in zip(sides, sides[1:]))
        assert all(streak >= 2 and drive >= rules.FAR_FROM for side, streak, drive in streak_then if side < 0)
        far += sum(s < 0 for s in sides)
    assert far >= 6
    idle = Round(3)                                       # someone who picks nobody up never sees them
    while not idle.done and idle.drive < rules.SHIFT - 1:
        idle.update(DT, -0.3)
        assert all(th.side > 0 for th in idle.things if th.kind == "LAUDIS")


def test_a_sensible_driver_reaches_most_of_the_far_kerb_without_a_scratch():
    got = lost = crashes = 0
    for seed in range(20):
        r = Round(seed)
        while not r.done and r.drive < rules.SHIFT - 1:
            r.update(DT, rules.driver(r))
            lost += sum(i["n"] for k, x, i in r.events if k == "left_behind" and x < 0)
        got, crashes = got + r.far, crashes + r.crashes
    assert got >= 4 * lost and crashes <= 2, (got, lost, crashes)


def test_pickups_in_a_row_pay_more():
    r = driving(); r.x = 0.7
    for _ in range(3):
        put(r, "LAUDIS", 1.0)
        run(r, 2.0, KERB)
    assert r.score == rules.FARE * 3 + rules.FARE_STEP * 3 and r.streak == 3


def test_a_pothole_shakes_a_passenger_out_and_costs_no_hubcap():
    r = driving(); r.aboard = 4
    put(r, "BEDRE", 0.0)
    ev = run(r, 2.0)
    assert ev[0][0] == "bump" and r.aboard == 3 and r.hubcaps == 3
    put(r, "BEDRE", 0.6)                       # one well to the side is nothing
    assert run(r, 2.0) == []


def test_a_car_costs_a_hubcap_and_the_fourth_crash_ends_the_shift():
    r = driving(); r.crashes = 1
    for left in (2, 1, 0):
        r.x = 0.0
        put(r, "ZIGULIS", 0.0, z=0.6)
        ev = run(r, 2.5)
        assert ev[0][0] == "crash" and r.hubcaps == left, (ev, r.hubcaps)
    r.x = 0.0
    put(r, "ZIGULIS", 0.0, z=0.6)
    ev = run(r, 2.5)
    assert ev[0][0] == "wreck" and r.phase == "END" and not r.won


def test_the_first_crash_early_on_is_only_a_warning():
    r = driving(); r.drive = 9.0
    put(r, "ZIGULIS", 0.0, z=0.6)
    ev = run(r, 2.5)
    assert ev[0][2]["free"] and r.hubcaps == 3


def test_squeezing_past_a_car_pays_a_little():
    r = driving()
    off = rules.BUS_HIT + rules.THINGS["ZIGULIS"][0] + 0.03
    r.x = 0.0
    put(r, "ZIGULIS", -off, z=0.6)
    ev = run(r, 3.0)
    assert [e[0] for e in ev] == ["near"] and r.score == rules.NEAR


def test_a_tram_is_long():
    r = driving(); r.crashes = 1
    tram = put(r, "TRAMVAJS", rules.RAILS, z=0.3)
    run(r, 0.6)                                # alongside it now
    assert tram.z < 0.1 and tram.tail > 0 and not tram.hit
    ev = run(r, 0.6, -1.0)                     # turning into its side
    assert ev and ev[0][0] == "crash"


def test_a_cheer_clears_the_traffic_for_a_while():
    r = driving()
    car = put(r, "ZIGULIS", 0.0, z=1.5)
    people = put(r, "LAUDIS", 1.0, z=2.0)
    assert r.cheer() and car.done and not people.done and not r.cheer()
    r.next_in = 0.0
    run(r, rules.GREEN_S - 0.5)
    assert all(t.kind == "LAUDIS" or t.done for t in r.things)


def test_the_last_stop_pays_for_passengers_and_hubcaps():
    r = driving(); r.aboard, r.hubcaps = 6, 2
    r.drive = rules.SHIFT - 0.1
    run(r, 0.3)
    assert r.won and r.score == 6 * rules.DELIVER + 2 * rules.HUBCAP_POINTS
    assert r.phase == "DRIVE" and r.aboard == 0 and r.runs == 1          # and straight on to the next run
    assert rules.SHIFT - 1 < r.left <= rules.SHIFT
    assert r.result()["details"]["delivered"] == 6


def test_the_shift_has_no_end_of_its_own_and_every_run_is_faster():
    r = driving()
    v0 = r.speed()
    for _ in range(3):
        r.drive = rules.SHIFT * (r.runs + 1) - 0.1
        r.things.clear(); r.next_in = r.next_stop = 999.0
        run(r, 0.3)
    assert r.runs == 3 and r.phase == "DRIVE" and not r.done
    assert r.speed() > v0 * 1.5
    r.hubcaps, r.crashes = 0, 1                                          # only a wreck ends it
    put(r, "ZIGULIS", r.x, z=0.3)
    run(r, 1.0)
    assert r.phase == "END"


def test_a_whole_shift_is_the_same_twice_and_a_sensible_driver_finishes():
    def shift(seed):
        r = Round(seed)
        log = []
        while not r.done and r.drive < 100:
            r.update(DT, rules.driver(r))
            log += [e[0] for e in r.events]
        return r, log
    a, la = shift(4)
    b, lb = shift(4)
    assert la == lb and a.score == b.score
    assert a.won and a.carried >= 8 and a.crashes <= 2, (a.won, a.carried, a.crashes, a.score)


def test_a_driver_who_does_nothing_still_gets_half_a_minute():
    times = []
    for seed in range(12):
        r = Round(seed)
        while not r.done and r.drive < rules.SHIFT - 1:
            r.update(DT, 0.0, hands=False)
        times.append(r.drive)
    assert sorted(times)[len(times) // 2] >= 30.0, times
