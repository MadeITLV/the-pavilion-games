"""Rule tests for Rīta rosme. Run: cd games && uv run pytest rita-rosme"""
import importlib.util
import os
import random

_spec = importlib.util.spec_from_file_location("rr_rules", os.path.join(os.path.dirname(__file__), "rules.py"))
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)
Round = rules.Round
DT = 1 / 60


def to_work(r, key=None):
    """Run to the start of the next counted exercise, optionally forcing which one it is."""
    while not (r.phase == "CALL"):
        r.update(DT)
    if key:
        r.order[r.slot] = key
        r.key = key
        r.norm = rules.EXERCISES[key][1]
    while r.phase == "CALL":
        r.update(DT)
    assert r.phase == "WORK"


def test_the_programme_warms_up_rests_in_the_middle_and_never_repeats():
    for seed in range(200):
        o = rules.programme(random.Random(seed))
        assert len(o) == rules.SLOTS == len(set(o))
        assert o[0] in rules.WARM and o[4] in rules.REST
        assert all(o[i] in rules.HARD for i in (1, 3, 5, 6))


def test_nothing_counts_while_the_radio_is_still_talking():
    r = Round(1)
    while r.phase != "CALL":
        r.update(DT)
    r.update(DT, [{"fired": {r.key}}])
    assert r.score == 0


def test_reps_pay_and_the_norm_pays_extra_once():
    r = Round(1)
    to_work(r, "LEC")
    for n in range(r.norm + 2):
        r.update(DT, [{"fired": {"LEC"}}])
        for _ in range(15):
            r.update(DT, [{}])
    assert r.scores[0] == rules.REP * (r.norm + 2) + rules.NORM_BONUS
    assert r.norms == [1]


def test_the_wrong_move_and_a_double_count_pay_nothing():
    r = Round(1)
    to_work(r, "LEC")
    r.update(DT, [{"fired": {"SASIT"}}])
    assert r.score == 0
    r.update(DT, [{"fired": {"LEC"}}])
    r.update(DT, [{"fired": {"LEC"}}])                 # the same jump seen twice
    assert r.score == rules.REP


def test_swaying_counts_each_change_of_side():
    r = Round(1)
    to_work(r, "SVERIES")
    for lean in (-0.6, -0.6, 0.6, 0.1, 0.6, -0.5):
        r.update(DT, [{"lean": lean}])
    assert int(r.reps[0]) == 3


def test_a_hold_counts_seconds_only_while_it_is_held():
    r = Round(1)
    to_work(r, "STARKIS")
    for _ in range(int(2.5 / DT)):
        r.update(DT, [{"one_leg": 1.0}])
    for _ in range(int(1.0 / DT)):
        r.update(DT, [{"one_leg": 0.0}])
    assert int(r.reps[0]) == 2 and r.scores[0] == 2 * rules.REP


def test_a_lively_courtyard_doubles_what_a_rep_is_worth():
    r = Round(1)
    to_work(r, "SASIT")
    for _ in range(int(4 / DT)):
        r.update(DT, [{}], yard=1.0)
    assert r.mult > 1.9
    r.update(DT, [{"fired": {"SASIT"}}], yard=1.0)
    assert r.scores[0] in (19, 20)


def keen(r):
    """Somebody who meets every norm: the input that does it, whatever the exercise."""
    kind = rules.EXERCISES.get(r.key, ("free",))[0]
    side = 1 if int(r.t * 8) % 2 else -1
    return {"fired": {r.key} if int(r.t * 60) % 14 == 0 else set(), "lean": 0.6 * side, "one_leg": 1.0, "still": 1.0}


def test_the_free_programme_counts_anything_and_then_the_next_programme_starts_harder():
    r = Round(2)
    r.remarks = -99                                   # this test is not about remarks
    while r.phase != "FREE":
        r.update(DT)
    first = list(r.order)
    r.update(DT, [{"fired": {"LEC", "SASIT"}}])
    assert r.scores[0] == 2 * rules.FREE_REP
    for _ in range(int((rules.FREE + 0.5) / DT)):
        r.update(DT)
    assert not r.done and r.round_no == 1 and r.phase == "CALL" and r.slot == 0
    base = rules.EXERCISES[r.key][1]
    assert r.norm >= base * 0.94 * (1 + rules.HARDER) - 1 and r.norm > base * 0.94


def test_three_remarks_send_you_home_and_nothing_else_ends_the_round():
    idle = Round(3)
    t, said = 0.0, []
    while not idle.done and t < 200:
        idle.update(DT)
        said += [k for k, _ in idle.messages]
        t += DT
    assert idle.done and idle.remarks == rules.REMARKS and said.count("remark") == 3
    assert idle.slot == 3 and 30 < t < 45              # the first exercise was forgiven: out after the fourth
    r = Round(3, flow=None)
    t = 0.0
    while not r.done and r.round_no < 2 and t < 300:   # somebody who does the work goes on and on
        r.update(DT, [keen(r)])
        t += DT
    assert r.round_no == 2 and not r.done and r.remarks <= 1, (r.round_no, r.remarks)


def test_two_players_count_their_own_reps():
    r = Round(1, players=2)
    to_work(r, "SASIT")
    r.update(DT, [{"fired": {"SASIT"}}, {}])
    r.update(DT, [{}, {}])
    assert r.scores == [rules.REP, 0] and r.result()["by"] == [rules.REP, 0]


def test_a_programme_is_about_a_minute_and_the_same_seed_gives_the_same_programme():
    r = Round(3)
    r.remarks = -99
    t = 0.0
    while r.round_no == 0:
        r.update(DT)
        t += DT
    assert 55 < t < 75
    assert Round(3).order == Round(3).order


def test_the_radio_crackles_once_and_standing_still_pays():
    def round_with(still):
        r = Round(3, players=2)
        r.remarks = -99
        seen, events = [], []
        while r.round_no == 0:
            was = r.phase
            r.update(1 / 30, [{"fired": set(), "still": still[0]}, {"fired": set(), "still": still[1]}])
            if r.phase == "FREEZE" and was != "FREEZE":
                seen.append((r.slot, r.key))
            events += [(k, i) for k, i, _ in r.events if k in ("froze", "moved")]
        return r, seen, events
    r, seen, events = round_with((1.0, 0.0))
    assert len(seen) == 1 and seen[0][1] in rules.HARD and seen[0][0] >= 1
    assert events == [("moved", 1), ("froze", 0)], events
    assert r.scores[0] - r.scores[1] >= rules.FREEZE_BONUS and r.result()["details"]["froze"] == [1, 0]


def test_the_exercise_carries_on_after_the_crackle():
    r = Round(3)
    r.remarks = -99
    while r.phase != "FREEZE":
        r.update(1 / 30, [{"fired": set(), "still": 1.0}])
    key, left = r.key, r.left
    r.update(1.0, [{"fired": {key}, "still": 0.0}])            # a repetition during the crackle counts for nothing
    assert r.reps[0] == 0 and abs(r.left - left) < 1e-6
    while r.phase == "FREEZE":
        r.update(1 / 30, [{"fired": set(), "still": 1.0}])
    assert r.phase == "WORK" and r.key == key and abs(r.left - left) < 0.05
