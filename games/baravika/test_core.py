"""Rule checks for Baravika. Run from the games folder:  python3 -m baravika.test_core"""
from .core import (Rules, format_score, PICK_FAR, SQUAT_PICK, BASKET_CAP, ROUND_S, POINTS,
                   HAUL_HOLD_S, TRIP_S)

DT = 1 / 60


def fresh(**kw):
    r = Rules(seed=1, **kw)
    r.next_row = 999          # no random spawns, the tests place things themselves
    r.moose_times = []
    r.giant_time = 999
    r.good_until_omite = 999
    return r


def put(r, kind, lane=0, z=0.1):
    it = r._item(kind, lane)
    it["z"] = z
    it["omite"] = True
    r.items.append(it)
    return it


def step(r, n=1, lane=0, squat=0.0, hands=0.0):
    for _ in range(n):
        r.update(DT, {"lane": lane, "squat": squat, "hands_low": hands})


def squat(r, lane=0, depth=1.0, hands=0.0):
    step(r, 1, lane, 0.0)
    step(r, 2, lane, depth, hands)
    step(r, 2, lane, 0.0)


def test_scores():
    assert format_score(0) == "0 burkas"
    assert format_score(10) == "1 burka"
    assert format_score(45) == "4,5 burkas"
    assert format_score(110) == "11 burkas"
    assert format_score(210) == "21 burka"


def test_pick_good():
    r = fresh()
    put(r, "baravika")
    squat(r)
    assert r.score == POINTS["baravika"] and r.basket == 1
    put(r, "gailenes", lane=1)
    squat(r, lane=1)
    assert r.score == POINTS["baravika"] + POINTS["gailenes"] and r.basket == 4


def test_wrong_lane_and_lazy_squat():
    r = fresh()
    put(r, "baravika", lane=1)
    squat(r, lane=0)
    assert r.score == 0
    squat(r, lane=1, depth=SQUAT_PICK - 0.1)
    assert r.score == 0 and any("zemak" == m["text"] for m in r.msgs)


def test_too_far():
    r = fresh()
    put(r, "baravika", z=PICK_FAR + 0.2)
    squat(r)
    assert r.score == 0


def test_fly_agaric_empties_basket_and_swaps_sides():
    r = fresh()
    put(r, "baravika")
    squat(r)
    put(r, "musmire")
    squat(r)
    assert r.score == 0 and r.basket == 0 and 0 < r.trip <= TRIP_S
    put(r, "baravika", lane=1)
    squat(r, lane=-1)                     # left is right for a while
    assert r.score == POINTS["baravika"]


def test_jars_in_the_cellar_are_safe_from_a_fly_agaric():
    r = fresh()
    for _ in range(3):                    # 3 jars picked: 2 go to the cellar, 1 stays in the basket
        put(r, "baravika")
        squat(r)
    assert r.sealed == 20 and r.basket_points == 10 and r.score == 30
    put(r, "musmire")
    squat(r)
    assert r.score == 20 and r.basket == 0


def test_wormy_and_junk_score_nothing():
    r = fresh()
    put(r, "tarpaina")
    squat(r)
    put(r, "zabaks")
    squat(r)
    assert r.score == 0 and r.found == ["zabaks"] and r.counts["tarpaina"] == 1


def test_moose_blocks_lane():
    r = fresh()
    r.moose = {"lane": 0, "state": "stand", "t": 1.0, "stay": 99}
    put(r, "baravika")
    squat(r)
    assert r.score == 0


def test_omite_takes_and_can_be_beaten():
    r = fresh()
    r.good_until_omite = 1
    it = put(r, "baravika", z=PICK_FAR - 0.01)
    it["omite"] = False
    step(r, 90)
    assert it["state"] == "gone" and r.omite_taken == 1 and r.score == 0
    r = fresh()
    r.good_until_omite = 1
    it = put(r, "baravika", z=PICK_FAR - 0.01)
    it["omite"] = False
    step(r, 20)
    assert r.omite is not None
    squat(r)
    assert r.score == POINTS["baravika"] and r.omite_taken == 0


def test_giant_needs_both_hands_and_patience():
    r = fresh()
    put(r, "milzis", z=0.05)
    squat(r)                              # one squat, no hands: nothing
    assert not r.has_giant and r.haul is None
    step(r, 5, squat=1.0, hands=1.0)      # grab, then stand too early
    assert r.haul is not None
    step(r, 3, squat=0.0)
    assert r.haul is None and not r.has_giant
    step(r, int(HAUL_HOLD_S * 60) + 10, squat=1.0, hands=1.0)
    step(r, 3, squat=0.0)
    assert r.has_giant and r.score == POINTS["milzis"]
    put(r, "musmire")                     # the giant survives a fly agaric
    squat(r)
    assert r.score == POINTS["milzis"]


def test_a_day_without_the_norm_ends_the_trip_and_a_full_basket_goes_to_the_cellar():
    r = fresh()
    step(r, int(ROUND_S * 60) + 2)                        # nobody picked anything
    assert r.phase == "end"
    step(r, 6 * 60)
    assert r.finished and r.result()["details"]["omite"] == r.score + 10
    r = fresh()
    r.basket = BASKET_CAP - 1
    put(r, "baravika")
    squat(r)
    assert r.phase == "play" and r.score == POINTS["baravika"] + 20 and r.basket == 0


def test_the_norm_met_brings_another_day_faster_and_with_more_to_pick():
    from . import core
    r = fresh()
    r.day_picked = r.need
    r.t = ROUND_S - 0.01
    step(r, 2)
    assert r.phase == "play" and r.day == 1 and r.day_picked == 0
    assert r.need == core.NEED + core.NEED_STEP and r.pace > 1.0
    assert r.score == core.DAY_BONUS and ROUND_S - 1 < r.day_left <= ROUND_S
    r.day_picked = r.need - 1                             # one short on the second evening
    r.t = r.day_start + ROUND_S - 0.01
    step(r, 2)
    assert r.phase == "end" and r.result()["details"]["dienas"] == 1


def test_full_round_runs_and_draws():
    for seed in range(20):
        r = Rules(seed=seed)
        n = 0
        while not r.finished and n < 60 * 600:
            r.update(DT, {"lane": (n // 90) % 3 - 1, "squat": 1.0 if n % 120 < 20 else 0.0,
                          "hands_low": 1.0 if n % 240 < 100 else 0.0})
            if n % 30 == 0:
                assert r.draw()
            n += 1
        assert r.finished and isinstance(r.result()["score"], int) and r.result()["score"] >= 0


def test_a_cheering_crowd_calls_a_mushroom_rain():
    r = fresh()
    assert not r.cheer()                      # not in the first seconds
    step(r, int(6 / DT))
    assert r.cheer() and not r.cheer()        # once, then a wait
    r.spawn_row()
    assert sorted(i["lane"] for i in r.items) == [-1, 0, 1]
    assert all(i["kind"] in ("baravika", "gailenes") for i in r.items)
    r.watchers = 1
    assert r.draw()

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
