import importlib.util, pathlib
_spec = importlib.util.spec_from_file_location("rules", pathlib.Path(__file__).resolve().parent.with_name("rules.py"))
rules = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(rules)
Round = rules.Round

DT = 1 / 60

def run(r, seconds, depth=1.0, lean=0.0, events=(), policy=None):
    for _ in range(int(seconds / DT)):
        if policy:
            depth, lean, events = policy(r)
        r.update(DT, depth, lean, events)
        if r.over:
            break

def perfect(r):
    """A player who does everything right and cracks seeds steadily."""
    ev = r.event
    depth, lean, events = 1.0, 0.0, {"SEKLINA"}
    if ev:
        if ev["kind"] == "TRAMVAJS":
            lean = ev["side"] * 0.8
        elif ev["kind"] == "VECMAMINA":
            depth = 0.0
        elif ev["kind"] == "BALOZI":
            events = {"VICINI"}
    return depth, lean, events

def test_waits_for_squat():
    r = Round(1); run(r, 5, depth=0.0)
    assert r.phase == "GATAVS" and r.t == 0 and r.stripes == 4

def test_standing_loses_all_stripes():
    r = Round(1); r.update(DT, 1.0); run(r, 20, depth=0.0)
    assert r.over and r.stripes == 0

def test_seed_needs_squat_and_cooldown():
    r = Round(1); r.update(DT, 1.0)
    r.update(DT, 1.0, 0, {"SEKLINA"}); r.update(DT, 1.0, 0, {"SEKLINA"})
    assert r.seeds == 1

def test_perfect_player_survives_into_stage_3():
    for seed in range(20):
        r = Round(seed); run(r, 90, policy=perfect)
        assert not r.over and r.stripes == 4, seed
        assert r.stage == 3 and r.seeds > 50 and r.babushka_passes >= 3

def test_ignoring_everything_ends_the_round():
    for seed in range(20):
        r = Round(seed); run(r, 300, depth=1.0)
        assert r.over, seed
        res = r.result()
        assert res["score"] == res["seeds"] * res["seconds"]

def test_score_and_rank():
    r = Round(3); run(r, 50, policy=perfect)
    assert r.score == r.seeds * int(r.t)
    assert rules.rank_for(50) == "r2"
    assert rules.rank_for(0) == "r0" and rules.rank_for(500) == "r4"

def test_pigeons_steal():
    r = Round(1); r.update(DT, 1.0); r.seeds = 10
    r.event = {"kind": "BALOZI", "state": "LIVE", "t": 0, "ok": False, "held": 0, "side": 1, "cargo": "", "stage": 1}
    run(r, 3.05); assert r.seeds == 7
    r.update(DT, 1.0, 0, {"VICINI"}); assert r.event is None

def test_a_cheering_crowd_tosses_seeds():
    r = Round(1); r.update(DT, 1.0)
    assert not r.cheer()                       # not in the first seconds
    r.cheer_cd = 0; n = r.seeds
    assert r.cheer() and not r.cheer()
    r.update(DT, 1.0)
    assert r.seeds == n + rules.CHEER_SEEDS and "PUBLIKA" in r.messages

def test_the_market_closes_pays_whoever_is_still_down_and_the_night_market_goes_on():
    r = Round(3); run(r, rules.CLOSING + 5, policy=perfect)
    assert not r.over and r.won and r.closings == 1 and r.t > rules.CLOSING
    assert r.score == r.seeds * int(r.t) + rules.CLOSING_BONUS * r.stripes
    assert r.result()["rank"] == "r4" and r.result()["won"]
    run(r, rules.CLOSING, policy=perfect)
    assert r.closings == 2 and r.bonus == 2 * rules.CLOSING_BONUS * r.stripes and not r.over
    run(r, 30, policy=lambda r: (0.0, 0.0, set()))            # standing up is still what ends it
    assert r.over
