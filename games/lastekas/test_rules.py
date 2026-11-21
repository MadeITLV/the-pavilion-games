"""Rule tests for Lāstekas. Run: cd games && uv run pytest lastekas"""
import importlib.util
import os

_spec = importlib.util.spec_from_file_location("ls_rules", os.path.join(os.path.dirname(__file__), "rules.py"))
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)
Round, Icicle = rules.Round, rules.Icicle
DT = 1 / 60
HT = 96.0


def body(cx=160.0, hands="down", reach=None):
    """A standing figure 96 units tall with its feet at (cx, FLOOR)."""
    def at(x, y):
        return (cx + x * HT, rules.FLOOR - y * HT)
    b = {"nose": at(0, 0.92), "l_shoulder": at(-0.11, 0.80), "r_shoulder": at(0.11, 0.80),
         "l_elbow": at(-0.14, 0.63), "r_elbow": at(0.14, 0.63),
         "l_wrist": at(-0.14, 0.47), "r_wrist": at(0.14, 0.47)}
    if hands == "up":
        b.update(l_elbow=at(-0.17, 0.96), r_elbow=at(0.17, 0.96), l_wrist=at(-0.13, 1.13), r_wrist=at(0.13, 1.13))
    if reach:                                   # put the right wrist exactly there
        b["r_wrist"] = reach
    return b


def playing(players=1, seed=1):
    r = Round(seed, players=players)
    r.update(rules.READY + 0.01)
    assert r.phase == "PLAY"
    r.next = r.next_snow = 999
    return r


def hang(r, x, length=24.0, state="grow"):
    c = Icicle(x, 30.0)
    c.len, c.state = length, state
    r.icicles.append(c)
    return c


def kinds(r):
    return [e[0] for e in r.events]


def test_an_icicle_grows_trembles_and_falls_to_the_pavement():
    r = playing()
    c = hang(r, 200, length=3.0)
    seen = []
    for _ in range(int(8 / DT)):
        r.update(DT, [body(100)])
        seen += kinds(r)
        if c.gone:
            break
    assert seen.index("shake") < seen.index("fall") < seen.index("land")
    assert r.lives == [3] and r.score == 0


def test_a_hand_snaps_a_hanging_icicle():
    r = playing()
    c = hang(r, 160)
    r.update(DT, [body(160, reach=(160, c.tip))])
    assert c.gone and r.scores == [rules.SNAP] and r.snaps == 1 and "snap" in kinds(r)


def test_a_stub_is_too_short_to_snap():
    r = playing()
    c = hang(r, 160, length=4.0)
    r.update(DT, [body(160, reach=(160, c.tip))])
    assert not c.gone and r.score == 0


def test_an_icicle_on_the_head_costs_a_hat_and_then_you_are_safe_for_a_moment():
    r = playing()
    hang(r, 160, state="fall")
    hang(r, 161, state="fall")
    for _ in range(int(2 / DT)):
        r.update(DT, [body(160)])
    assert r.lives == [2] and r.hits == 1


def test_a_fist_in_the_way_smashes_it_instead():
    r = playing()
    hang(r, 160, state="fall")
    nose_y = body(160)["nose"][1]
    for _ in range(int(2 / DT)):
        r.update(DT, [body(160, reach=(160, nose_y - 14))])
    assert r.lives == [3] and r.smashes == 1 and r.scores == [rules.SMASH]


def test_standing_next_to_one_is_a_near_miss_and_standing_far_is_nothing():
    for cx, pts in ((160 + 20, rules.NEAR_POINTS), (160 + 60, 0)):
        r = playing()
        hang(r, 160, state="fall")
        for _ in range(int(2 / DT)):
            r.update(DT, [body(cx)])
        assert r.lives == [3] and r.score == pts


def test_five_in_a_row_doubles_and_a_hit_resets_it():
    r = playing()
    for _ in range(rules.STREAK_N):
        c = hang(r, 160)
        r.update(DT, [body(160, reach=(160, c.tip))])
    assert r.mult(0) == 2
    c = hang(r, 160)
    r.update(DT, [body(160, reach=(160, c.tip))])
    assert r.score == rules.SNAP * rules.STREAK_N + rules.SNAP * 2
    hang(r, 160, state="fall")
    for _ in range(int(2 / DT)):
        r.update(DT, [body(160)])
    assert r.mult(0) == 1


def test_the_caretakers_snow_buries_whoever_stays_in_the_shadow():
    for stays, lives in ((True, 2), (False, 3)):
        r = playing()
        r.next_snow = 0.0
        r.update(DT, [body(160)])
        assert r.snow and r.snow["x"] <= 160 <= r.snow["x"] + rules.SNOW_W     # he aims at the player
        for _ in range(int((rules.SNOW_WARN + 0.2) / DT)):
            r.update(DT, [body(160 if stays else r.snow["x"] - 30)])
        assert r.lives == [lives]


def test_three_hits_end_the_round_and_surviving_pays_for_each_hat():
    r = playing()
    for _ in range(3):
        r.hurt = [0.0]
        hang(r, 160, state="fall")
        for _ in range(int(1.5 / DT)):
            r.update(DT, [body(160)])
    assert r.phase == "END" and not r.won
    r = playing()
    for _ in range(int((rules.ROUND + 1) / DT)):
        r.update(DT, [body(160)])
        if r.phase == "END":
            break
    assert r.won and r.score == rules.LIFE_POINTS * 3
    assert r.phase == "PLAY" and r.winter == 1 and not r.thaw       # spring pays, and the next winter begins
    assert rules.ROUND - 2 < r.left <= rules.ROUND and r._level() > 0.3


def test_every_winter_is_harder_and_only_the_hats_end_the_round():
    r = playing()
    levels = []
    for w in range(4):
        r.t = rules.ROUND * (w + 1) - 0.01
        r.icicles.clear(); r.next_snow = 999
        r.update(DT, [{}])
        levels.append(r._level())
    assert r.winter == 4 and r.phase == "PLAY" and not r.done
    assert levels == sorted(levels) and levels[-1] > levels[0] + 0.3


def test_the_thaw_brings_more_down_and_pays_double():
    r = Round(4)
    r.update(rules.READY + 0.01)
    r.next_snow = 999
    r.t = rules.ROUND - rules.THAW - 0.05
    falls = 0
    for _ in range(int(9 / DT)):
        r.update(DT, [body(20)])
        falls += kinds(r).count("fall")
    assert r.thaw and falls >= 8
    c = hang(r, 160)
    r.update(DT, [body(160, reach=(160, c.tip))])
    assert r.scores[0] == rules.SNAP * 2


def test_a_cheering_crowd_brings_the_sun_out():
    r = playing()
    assert not r.cheer()
    r.cheer_cd = 0
    assert r.cheer() and r.sun > 0 and not r.cheer()
    c = hang(r, 160)
    r.update(DT, [body(160, reach=(160, c.tip))])
    assert r.score == rules.SNAP * 2


def test_two_players_have_their_own_hats_and_points_and_one_can_go_on_alone():
    r = playing(players=2)
    c = hang(r, 210)
    r.update(DT, [body(110), body(210, reach=(210, c.tip))])
    assert r.scores == [0, rules.SNAP]
    for _ in range(3):
        r.hurt = [0.0, 0.0]
        hang(r, 110, state="fall")
        for _ in range(int(1.5 / DT)):
            r.update(DT, [body(110), body(210)])
    assert r.lives == [0, 3] and r.phase == "PLAY"
    hang(r, 110, state="fall")                       # nothing more can happen to the one who is out
    for _ in range(int(1.5 / DT)):
        r.update(DT, [body(110), body(210)])
    assert r.lives == [0, 3] and r.result()["by"] == r.scores


def test_a_player_the_camera_lost_is_left_alone():
    r = playing()
    hang(r, 160, state="fall")
    for _ in range(int(2 / DT)):
        r.update(DT, [{}])
    assert r.lives == [3]


def test_the_same_seed_gives_the_same_round():
    def play(seed):
        r = Round(seed)
        log = []
        for _ in range(int(30 / DT)):
            r.update(DT, [body(160, hands="up")])
            log += [(k, round(x)) for k, x, _, _ in r.events]
        return log, r.score
    assert play(5) == play(5)


def test_ranks_rise_with_the_score():
    assert rules.rank_for(0) == "r0" and rules.rank_for(700) == "r2" and rules.rank_for(9999) == "r4"
