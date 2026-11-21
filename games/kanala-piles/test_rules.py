"""Desk tests for the rules. Run from the games folder: python3 -m pytest kanala-piles"""
import importlib.util, os, sys

_spec = importlib.util.spec_from_file_location("kp_rules", os.path.join(os.path.dirname(__file__), "rules.py"))
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)
Round, Swimmer = rules.Round, rules.Swimmer


def playing(seed=1):
    r = Round(seed)
    r.update(rules.COUNTDOWN + 0.01)
    assert r.phase == "SPELE"
    r.swimmers.clear()
    r._spawn = r._swan = 999
    r._gold_at = r._bread_at = None
    return r


def put(r, kind, x=600, y=345):
    s = Swimmer(kind, x, y, 100)
    r.swimmers.append(s)
    return s


def lunge(r, x=600, y=345, hand="R"):
    r.update(1 / 60, {hand: (x, y)}, {hand})


def test_duck_goes_in_the_basket():
    r = playing(); put(r, "PILE"); lunge(r)
    assert r.score == 1 and r.caught == 1 and not r.swimmers


def test_fast_duck_counts_as_two_and_gold_as_five():
    r = playing(); put(r, "ATRA"); lunge(r)
    assert r.score == 2
    r.update(0.5)                          # not at the same moment: that would be a two-hand catch
    put(r, "ZELTA"); lunge(r, hand="L")
    assert r.score == 7


def test_same_hand_must_rest_between_grabs():
    r = playing(); put(r, "PILE"); put(r, "PILE", x=620)
    lunge(r); lunge(r)
    assert r.score == 1
    r.update(0.4)
    lunge(r, hand="L")
    assert r.score == 2


def test_miss_splashes_and_scatters_nearby_ducks_only():
    r = playing(); near = put(r, "PILE", x=700); far = put(r, "PILE", x=1200)
    lunge(r, x=500)
    assert r.misses == 1 and r.splashes and near.scared > 0 and far.scared == 0 and r.score == 0


def test_swan_fines_one_duck_and_stays():
    r = playing(); put(r, "PILE"); lunge(r)
    swan = put(r, "GULBIS"); lunge(r, hand="L")
    assert r.score == 0 and r.fines == 1 and swan in r.swimmers
    r.grab["L"] = 0; lunge(r, x=swan.x, hand="L")
    assert r.score == 0 and r.fines == 2          # never below zero


def test_impostors_score_nothing():
    r = playing(); put(r, "GUMIJA"); lunge(r)
    put(r, "BATONS"); lunge(r, hand="L")
    assert r.score == 0 and r.fooled == 2 and r.caught == 0


def test_basket_leaks_when_you_rest():
    r = playing(); put(r, "ATRA"); lunge(r)
    for _ in range(int((rules.LEAK_AFTER + rules.LEAK_EVERY + 0.5) * 60)):
        r.update(1 / 60)
    assert r.score == 1 and r.escaped == 1


def test_round_ends_and_reports():
    r = Round(3)
    for _ in range(int((rules.COUNTDOWN + rules.ROUND + rules.VERDICT + 1) * 60)):
        r.update(1 / 60)
        if r.done:
            break
    assert r.done and r.result()["score"] == 0 and r.verdict_key() == "SPRIEDUMS_0"


def test_a_met_norm_starts_the_next_hour_faster_and_a_missed_one_ends_the_round():
    r = playing()
    r.hour_caught, score = rules.NORM, r.score
    r.t = rules.ROUND - 0.01
    r.update(1 / 30)
    assert r.phase == "SPELE" and r.hour == 1 and r.hour_caught == 0 and not r.rush
    assert r.score == score + rules.NORM_POINTS and r.norm == rules.NORM + rules.NORM_STEP
    assert r.pace > 1.0 and rules.ROUND - 1 < r.left <= rules.ROUND
    r.hour_caught = r.norm - 1                      # one short
    r.t = 2 * rules.ROUND - 0.01
    r.update(1 / 30)
    assert r.phase == "BEIGAS" and r.result()["details"]["hours"] == 1


def test_verdict_grammar():
    r = Round()
    for n, key in ((1, "SPRIEDUMS_1"), (2, "SPRIEDUMS_N"), (11, "SPRIEDUMS_N"), (21, "SPRIEDUMS_1")):
        r.score = n
        assert r.verdict_key() == key


def test_a_full_round_has_everything_in_it():
    r = Round(5); kinds = set(); bread = False
    while not r.done:
        r.update(1 / 60)
        kinds |= {s.kind for s in r.swimmers}
        bread = bread or r.bread is not None
    assert {"PILE", "ATRA", "ZELTA", "GULBIS"} <= kinds and bread


def test_both_hands_at_once_bring_one_more_duck():
    r = playing(); put(r, "PILE", x=400); put(r, "PILE", x=800)
    r.update(1 / 60, {"L": (400, 345), "R": (800, 345)}, {"L", "R"})
    assert r.score == 3 and r.pairs == 1
    assert any(f[0] == "DUBULTA" for f in r.floaters)


def test_three_in_a_row_bring_one_more_and_a_slip_starts_over():
    r = playing()
    for i in range(3):
        put(r, "PILE"); lunge(r); r.update(0.5)
    assert r.score == 4 and r.streak == 3
    lunge(r, x=100, y=345)                 # a miss
    assert r.streak == 0 and r.best_streak == 3
    r.update(0.5)
    put(r, "PILE"); lunge(r)
    assert r.score == 5


def test_the_last_seconds_are_a_rush_and_the_basket_holds():
    r = Round(3)
    r.update(rules.COUNTDOWN + 0.01)
    r.score = 5
    r.t = rules.ROUND - rules.RUSH - 0.05
    for _ in range(int(7.5 * 60)):
        r.update(1 / 60)
    assert r.rush and r.score == 5 and r.escaped == 0
    assert len([s for s in r.swimmers if s.kind in rules.REAL]) >= 6


def test_a_cheering_crowd_throws_bread():
    r = playing()
    r.cheer_cd = 0
    assert r.cheer() and r.bread
    assert not r.cheer()                       # one loaf at a time
    assert len([s for s in r.swimmers if s.kind in rules.REAL]) >= 3
    assert r.cheers == 1


def test_a_clap_freezes_the_ducks_and_sends_the_swan_off():
    r = playing()
    duck, swan = put(r, "ATRA", x=600), put(r, "GULBIS", x=900)
    rubber = put(r, "GUMIJA", x=300)
    assert r.clap()
    x, rx = duck.x, rubber.x
    for _ in range(60):
        r.update(1 / 60)
    assert duck.x == x and rubber.x != rx          # the real duck sits still, the rubber one never noticed
    assert swan.scared > 0
    assert not r.clap()                            # a second clap right away does nothing
    for _ in range(60):
        r.update(1 / 60)
    assert duck.x != x                             # and then it swims on


def test_a_player_who_never_claps_is_told_once():
    r = playing()
    seen = set()
    for _ in range(int(14 * 60)):
        r.update(1 / 60)
        if r.banner:
            seen.add(r.banner[0])
    assert "SASIT" in seen


def test_two_players_share_the_basket_and_each_has_a_count():
    r = Round(1, players=2)
    r.update(rules.COUNTDOWN + 0.01)
    r.swimmers.clear(); r._spawn = r._swan = 999; r._gold_at = r._bread_at = None
    put(r, "PILE", x=300); fast = put(r, "ATRA", x=700)
    r.update(1 / 60, {"L": (300, 345)}, {"L"})
    for _ in range(90):
        r.update(1 / 60)
    r.update(1 / 60, {"R2": (fast.x, fast.y)}, {"R2"})
    assert r.by == [1, 2] and r.score == 3
    assert r.result()["details"]["by"] == [1, 2]


def test_two_players_catching_at_the_same_moment_get_a_bonus():
    r = Round(1, players=2)
    r.update(rules.COUNTDOWN + 0.01)
    r.swimmers.clear(); r._spawn = r._swan = 999; r._gold_at = r._bread_at = None
    put(r, "PILE", x=300); put(r, "PILE", x=900)
    r.update(1 / 60, {"L": (300, 345), "R2": (900, 345)}, {"L", "R2"})
    assert r.together == 1 and r.score == 4 and r.by == [2, 2]


def test_two_players_get_a_busier_canal():
    def arrivals(players):
        r = Round(5, players=players)
        r.update(rules.COUNTDOWN + 0.01)
        n = 0
        for _ in range(20 * 60):
            before = len(r.swimmers)
            r.update(1 / 60)
            n += max(0, len(r.swimmers) - before)
        return n
    assert arrivals(2) > arrivals(1) * 1.2


def test_two_players_have_a_bigger_norm():
    assert Round(1, players=2).norm == Round(1).norm * 3 // 2
