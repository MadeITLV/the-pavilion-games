"""Desk tests for the rules. Run from the games folder: uv run pytest goda-sardze"""
import importlib.util
import os
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("gs_rules", os.path.join(HERE, "rules.py"))
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)
Round = rules.Round
DT = 1 / 60

BODY = {  # what the detectors read in each pose
    "MIERA": {}, "ROKAS_AUGSA": {"hands_up": 1.0}, "ROKAS_SANOS": {"arms_out": 1.0},
    "TUPIENS": {"squat": 0.8}, "SVERIES_L": {"lean": -0.7}, "SVERIES_R": {"lean": 0.7},
    "SALUTS": {"salute": 0.9}, "STARKIS": {"one_leg": 1.0},
}


def run(r, seconds, pose=None, motion=0.0, cheer=False, until=None, watches=1):
    said = []
    for _ in range(int(seconds / DT)):
        r.update(DT, BODY[r.pose] if pose is None else pose, motion, cheer)
        said += [k for k, _ in r.messages]
        if r.done or r.watch >= watches or (until and r.phase == until):
            break
    return said


def test_every_pose_is_told_apart():
    for name, body in BODY.items():
        for other in rules.POSES:
            assert rules.in_pose(other, body) == (other == name), (name, other)


def test_the_order_starts_easy_never_repeats_and_squats_once_late():
    for seed in range(200):
        o = Round(seed).order
        assert len(o) == rules.POSTS and o[0] == "MIERA" and o[1] in ("ROKAS_AUGSA", "ROKAS_SANOS")
        assert all(a != b for a, b in zip(o, o[1:]))
        assert o.count("TUPIENS") == 1 and o.index("TUPIENS") >= rules.POSTS // 2
        assert o.count("STARKIS") == 1 and o.index("STARKIS") >= rules.POSTS // 2


def test_a_guard_like_stone_changes_the_guard_with_all_stars():
    r = Round(1)
    said = run(r, 120)
    assert r.won and r.watch == 1 and r.stars == rules.STARS
    assert r.phase == "REST" and not r.done                # and the next watch is about to begin
    assert r.held == r.stone == rules.POSTS and said.count("stone") == rules.POSTS
    assert "change" in said and "bonus" in said
    assert r.score > 2500 and r.result()["rank"] == "r4"
    assert 40 < r.clock < 75, r.clock


def test_moving_during_a_hold_costs_a_star():
    r = Round(1)
    run(r, 20, until="HOLD")
    run(r, rules.SETTLE + 0.1)
    said = run(r, 1.0, motion=rules.MOVE_LIMIT + 0.5, until="REST")
    assert "moved" in said and r.stars == rules.STARS - 1 and r.held == 0 and r.laugh > 0


def test_swaying_while_settling_is_forgiven_and_a_wobble_is_not_stone():
    r = Round(1)
    run(r, 20, until="HOLD")
    run(r, rules.SETTLE - 0.1, motion=3.0)                 # still arriving in the pose
    said = run(r, 20, motion=rules.MOVE_LIMIT * 0.8, until="REST")
    assert r.stars == rules.STARS and r.held == 1 and r.stone == 0 and "held" in said


def test_leaving_the_pose_costs_a_star_but_a_flicker_does_not():
    r = Round(1)
    run(r, 20, until="HOLD")
    run(r, 0.2, pose={"squat": 1.0})                       # the detector blinks
    assert r.phase == "HOLD" and r.stars == rules.STARS
    said = run(r, 1.0, pose={"squat": 1.0}, until="REST")
    assert "broke" in said and r.stars == rules.STARS - 1


def test_too_slow_to_take_the_pose_costs_a_star_and_three_end_the_round():
    r = Round(1)
    said = run(r, 60, pose={"squat": 1.0, "hands_up": 1.0})   # never the pose asked for
    assert said.count("late") == rules.STARS and "out" in said
    assert r.done and not r.won and r.stars == 0 and r.clock < 25


def test_a_quick_guard_scores_more_than_a_slow_one():
    quick, slow = Round(1), Round(1)
    run(quick, 20, until="HOLD")
    run(slow, rules.READY + 2.0, pose={"squat": 1.0})
    run(slow, 20, until="HOLD")
    assert quick.score > slow.score >= rules.REACH_POINTS


def test_a_cheering_crowd_pays_if_the_guard_holds():
    r = Round(1)
    run(r, 20, until="HOLD")
    r.update(DT, BODY[r.pose], 0.0, True)
    assert r.heckled
    said = run(r, 20, until="REST")
    assert "crowd" in said and r.crowd_wins == 1
    quiet = Round(1)
    run(quiet, 20, until="REST")
    assert r.score == quiet.score + rules.CROWD_POINTS


def test_the_dial_makes_holds_longer_and_is_told_how_it_went():
    class Flow:
        level, hits, misses = 1.0, 0, 0
        def hit(self): self.hits += 1
        def miss(self): self.misses += 1
    easy, hard = Round(1), Round(1, flow=Flow())
    run(easy, 20, until="HOLD"); run(hard, 20, until="HOLD")
    assert hard.hold_len > easy.hold_len
    run(hard, 20, until="REST")
    assert hard.flow.hits == 1
    run(hard, 20, until="HOLD"); run(hard, 2, motion=9.0, until="REST")
    assert hard.flow.misses == 1


def test_tourists_come_during_holds_and_more_of_them_later():
    r = Round(2)
    seen = []
    while not r.done and r.watch < 1:
        r.update(DT, BODY[r.pose], 0.0)
        if r.phase == "HOLD" and r.hold_left < 0.1:
            seen.append(sum(c["on"] for c in r.crowd))
    assert seen[0] >= 1 and max(seen) == 3 and seen[-1] >= seen[0]


def test_every_string_the_game_can_ask_for_exists():
    s = tomllib.load(open(os.path.join(HERE, "strings.toml"), "rb"))
    for p in rules.POSES:
        assert s["cmd"][p]
    for k in ("reached", "stone", "held", "moved", "broke", "late", "change", "bonus", "out", "crowd", "heckle"):
        assert s["say"][k]
    for k in rules.TOURIST_LINES:
        assert s["tourist"][k]
    for _, k in rules.RANKS:
        assert s["rank"][k]


def test_the_stork_forgives_a_wobble_that_other_poses_do_not():
    for pose, survives in (("STARKIS", True), ("ROKAS_AUGSA", False)):
        r = Round(1)
        r.order = ["MIERA", pose] + r.order[2:]
        run(r, 60, until="HOLD")
        run(r, 60, pose=BODY["MIERA"], until="CALL")
        run(r, 60, until="HOLD")
        assert r.pose == pose
        stars = r.stars
        run(r, 1.5, pose=BODY[pose], motion=rules.MOVE_LIMIT * 1.3)
        assert (r.stars == stars) == survives, pose


def pair_run(p, seconds, motion=(0.0, 0.0), poses=(None, None)):
    for _ in range(int(seconds / DT)):
        bodies = [(BODY[r.pose] if poses[i] is None else poses[i], motion[i]) for i, r in enumerate(p.rounds)]
        p.update(DT, bodies)
        if all(r.done or r.watch >= 1 for r in p.rounds):      # one watch is enough for these checks
            break


def test_two_guards_get_the_same_commands_at_the_same_moment():
    p = rules.Pair(3)
    a, b = p.rounds
    assert a.order == b.order
    for _ in range(int(40 / DT)):
        # the second guard is always slow to take the pose
        slow = b.phase == "CALL" and b.t < 1.0
        p.update(DT, [(BODY[a.pose], 0.0), ({} if slow and b.pose != "MIERA" else BODY[b.pose], 0.0)])
        if a.phase in ("CALL", "HOLD") and b.phase in ("CALL", "HOLD"):
            assert a.post == b.post and a.pose == b.pose


def test_two_guards_who_both_hold_get_the_pair_bonus_and_finish_together():
    p = rules.Pair(1)
    pair_run(p, 300)
    solo = Round(1)
    run(solo, 300)
    assert all(r.won and not r.done for r in p.rounds)
    assert p.together == rules.POSTS
    assert p.result()["by"][0] >= solo.score + rules.PAIR_POINTS * rules.POSTS - 200


def test_a_dismissed_guard_does_not_stop_the_other_one():
    p = rules.Pair(2)
    pair_run(p, 300, motion=(0.0, rules.MOVE_LIMIT * 3))
    a, b = p.rounds
    assert a.won and not a.done and b.done and not b.won and b.stars == 0
    assert a.post == rules.POSTS and p.together == 0
    assert p.result()["score"] == a.score + b.score


def test_watch_follows_watch_each_harder_until_the_stars_are_gone():
    r = Round(4)
    holds, reaches = [], []
    for w in range(3):
        run(r, 200, watches=w + 1, until=None)
        assert r.watch == w + 1 and not r.done
        holds.append(r.hold_len)
        reaches.append(r.reach_left)
    assert holds == sorted(holds) and holds[-1] > holds[0] + 1.0       # longer holds every watch
    assert reaches[-1] <= reaches[0] and reaches[-1] >= rules.REACH_MIN
    assert len(r.order) == 3 * rules.POSTS and all(a != b for a, b in zip(r.order, r.order[1:]))
    said = run(r, 60, pose={"squat": 0.0, "hands_up": 0.0}, motion=3.0, watches=99)     # only moving ends it
    assert r.done and r.stars == 0
