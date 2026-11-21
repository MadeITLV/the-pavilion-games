"""Headless tests for the round-2 engine parts: new moves, crowd, flow, tools.
Run with: uv run pytest engine/tests"""
import json, os, sys, tempfile
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.dirname(HERE)
ROOT = os.path.dirname(ENGINE)
sys.path.insert(0, ENGINE)
sys.path.insert(0, HERE)
import pygame
from test_engine import Rig, DT, make_app, run_app, key
from rbg.crowd import Crowd
from rbg.flow import Flow, start_level
from rbg.frames import BodiesFrame
from rbg.sources.keyboard import Puppet, KeyboardSource
from rbg.store import Store


def quiet(r, *fair):
    """Nothing fired but what the test allows as fair company."""
    got = sorted({e[0] for e in r.log} - set(fair))
    return got


def test_new_moves():
    for scale in (1.0, 0.7):
        r = Rig(scale); r.join()
        r.step(1.5)
        assert r.inp.level("STILL") > 0.9 and r.inp.level("ENERGY") < 0.05
        assert not r.log, r.log

        # running on the spot: steps alternate, the level follows the pace
        r.p.key(pygame.K_t, True); r.step(2.0)
        steps = r.fired("RUN")
        assert len(steps) >= 4 and {s[1] for s in steps} == {"left", "right"}, r.log
        assert 0.6 < r.inp.level("RUN") <= 1.0 and r.inp.level("STILL") < 0.2
        assert r.inp.level("ENERGY") > 0.2
        r.p.key(pygame.K_t, False); r.step(1.2)
        assert r.inp.level("RUN") == 0.0
        assert quiet(r, "RUN") == [], r.log
        r.log.clear(); r.downs.clear()

        # one kick or one jump is not a run
        r.tap(pygame.K_a); r.step(0.8); r.tap(pygame.K_SPACE); r.step(1.0)
        assert not r.fired("RUN") and not r.fired("CLAP"), r.log
        r.log.clear(); r.downs.clear()

        r.tap(pygame.K_c); r.step(1.3)
        c = [e for e in r.inp.events]
        assert len(r.fired("CLAP")) == 1, r.log
        assert quiet(r, "CLAP", "SWING") == [], r.log          # hands flung together: a swing is fair
        r.log.clear(); r.downs.clear()

        r.p.key(pygame.K_z, True); r.step(1.0)
        assert r.inp.level("ONE_LEG") > 0.9 and r.inp.value("ONE_LEG") == -1.0
        assert r.inp.held("ONE_LEG") > 0.5
        r.p.key(pygame.K_z, False); r.step(1.0)
        assert r.inp.level("ONE_LEG") < 0.1 and not r.log, r.log
        r.downs.clear()

        for k, side, val in ((pygame.K_h, "right", 1.0), (pygame.K_y, "left", -1.0)):
            r.p.key(k, True); r.step(0.6)
            assert r.inp.level("REACH") > 0.9 and r.inp.value("REACH") == val
            assert r.inp.level("HANDS_UP") < 0.1                # one hand is not the join pose
            f = r.fired("REACH"); assert len(f) == 1 and f[0][1] == side, r.log
            r.p.key(k, False); r.step(0.6); r.log.clear(); r.downs.clear()

        r.tap(pygame.K_w); r.step(1.0)
        assert r.inp.value("STEP") == 1
        r.tap(pygame.K_s); r.tap(pygame.K_s); r.step(1.3)
        assert r.inp.value("STEP") == -1
        r.tap(pygame.K_w); r.step(1.0)
        assert r.inp.value("STEP") == 0 and len(r.fired("STEP")) == 4, r.log
        assert quiet(r, "STEP") == [] and r.inp.value("LANE") == 0
        r.log.clear(); r.downs.clear()

        r.p.key(pygame.K_PERIOD, True); r.step(1.0)
        assert r.inp.value("STEER") > 0.7 and r.inp.level("STEER") > 0.7
        r.p.key(pygame.K_PERIOD, False); r.p.key(pygame.K_COMMA, True); r.step(1.0)
        assert r.inp.value("STEER") < -0.7
        r.p.key(pygame.K_COMMA, False); r.step(1.2)
        assert abs(r.inp.value("STEER")) < 0.05
        assert quiet(r, "SWING") == [], r.log


def test_still_notices_a_small_movement():
    r = Rig(); r.join(); r.step(1.5)
    assert r.inp.level("STILL") > 0.9
    r.p.mouse_hand = "right"; r.p.mouse_live = True
    for i in range(12):                              # a hand drifts slowly
        r.p.mouse = (200 + i * 4, 110); r.step(DT)
    assert r.inp.level("STILL") < 0.5, r.inp.level("STILL")
    r.step(1.5)
    assert r.inp.level("STILL") > 0.9


def test_crowd_counts_cheers_and_jumps():
    crowd = Crowd()
    player = Puppet(1.0, track_id=1)
    fans = [Puppet(0.9, x=1.3, z=3.0, track_id=5), Puppet(0.7, x=-1.4, z=3.2, track_id=6)]
    for f in fans:
        f.mouse_hand = None
    t = [0.0]
    log = {"cheered": 0, "jumps": 0}

    def step(seconds):
        for _ in range(round(seconds / DT)):
            t[0] += DT
            for p in [player] + fans:
                p.step(DT)
            crowd.feed(BodiesFrame(t[0], [p.body() for p in [player] + fans]), players=(1,))
            crowd.tick(DT)
            log["cheered"] += crowd.cheered
            log["jumps"] += crowd.jumps

    step(0.3)
    assert crowd.count == 0                          # a passer-by is not yet a fan
    step(1.0)
    assert crowd.count == 2 and crowd.cheer < 0.05 and crowd.energy < 0.05
    assert [p.id for p in crowd.people] == [6, 5]    # left to right on the screen
    assert crowd.people[0].x < 160 < crowd.people[1].x
    fans[0].key(pygame.K_u, True); step(0.6)
    assert 0.4 < crowd.cheer < 0.6 and log["cheered"] == 1
    fans[1].key(pygame.K_u, True); step(0.6)
    assert crowd.cheer > 0.9 and log["cheered"] == 1
    for f in fans:
        f.key(pygame.K_u, False)
    step(0.8)
    assert crowd.cheer < 0.1
    fans[0].key(pygame.K_SPACE, True); step(1.0)
    assert log["jumps"] == 1, log
    player.key(pygame.K_u, True); player.key(pygame.K_SPACE, True); step(1.0)
    assert log["jumps"] == 1 and crowd.cheer < 0.1   # the player is not the crowd
    # they walk off
    for _ in range(40):
        t[0] += DT
        crowd.feed(BodiesFrame(t[0], [player.body()]), players=(1,)); crowd.tick(DT)
    assert crowd.count == 0 and crowd.cheer == 0.0


def test_flow_settles_where_the_player_succeeds_three_times_in_four():
    import random
    for skill in (0.2, 0.5, 0.8):
        rng = random.Random(4)
        fl = Flow(start=0.3)
        tail = []
        for i in range(400):
            # the player manages things below their skill, fails above it
            p = 0.97 if fl.level < skill - 0.1 else 0.3 if fl.level > skill + 0.1 else 0.75
            (fl.hit if rng.random() < p else fl.miss)()
            if i > 200:
                tail.append(fl.level)
        mean = sum(tail) / len(tail)
        assert abs(mean - skill) < 0.12, (skill, mean)
    fl = Flow(0.5)
    assert fl.pick(10, 20) == 15 and fl.step("a", "b", "c") == "b" and not fl.used
    fl.hit(); fl.hit(); assert fl.streak == 2 and fl.used
    fl.miss(); assert fl.streak == -1 and fl.accuracy == 2 / 3
    assert Flow(1.0).step("a", "b") == "b"
    assert start_level(None, 1.2) < start_level(None, 1.8) < start_level(0.9, 1.8)
    assert start_level(0.6, 1.2) > start_level(None, 1.2)      # a known child is not held back


def test_store_remembers_skill():
    s = Store(tempfile.mkdtemp())
    m = dict(height=1.7, shoulder_w=0.4, torso=0.5, leg=0.85, arm=0.6)
    pid = s.create_profile("ANNA", m)
    assert s.skill(pid, "g", 1) is None and s.skill(None, "g", 1) is None
    s.set_skill(pid, "g", 1, 0.8)
    assert abs(s.skill(pid, "g", 1) - 0.8) < 1e-9
    s.set_skill(pid, "g", 1, 0.3)
    assert 0.3 < s.skill(pid, "g", 1) < 0.8          # blended, not replaced
    assert s.skill(pid, "g", 2) is None              # new rules, new start
    s.set_skill(None, "g", 1, 0.5)                   # a guest: nothing kept
    s.forget(pid)
    assert s.skill(pid, "g", 1) is None
    s.close()


def test_round_gets_flow_crowd_and_height():
    app = make_app("paraugs")
    pygame.mouse.get_focused = lambda: False
    run_app(app, 1.0)
    assert app.state == "play"
    ctx = app.game.ctx
    assert 1.5 < ctx.players[0].height < 2.0 and not ctx.players[0].child
    assert abs(ctx.flow.level - 0.30) < 1e-6
    assert app.inp.crowd is app.crowd and app.crowd.count == 0
    run_app(app, 1.0, [key(pygame.K_o)])                       # a bystander walks in
    assert app.crowd.count == 1 and app.lock.track_id == 1
    run_app(app, 0.6, [key(pygame.K_l)])
    assert app.inp.crowd.cheer > 0.9
    run_app(app, 0.5, [key(pygame.K_l, False), key(pygame.K_o)])
    run_app(app, 0.8)
    assert app.crowd.count == 0
    app.close()
    small = make_app("paraugs")
    small.source = KeyboardSource(0.7)
    run_app(small, 1.0)
    assert small.game.ctx.players[0].child and small.game.ctx.flow.level < 0.2
    small.close()


def test_recording_marks_and_tools():
    from rbg.sources.replay import ReplaySource
    path = os.path.join(tempfile.mkdtemp(), "s.jsonl")
    app = make_app("paraugs")
    from rbg.sources.replay import Recorder
    app.recorder = Recorder(path)
    pygame.mouse.get_focused = lambda: False
    run_app(app, 1.5)
    run_app(app, 0.2, [key(pygame.K_SPACE)]); run_app(app, 1.0, [key(pygame.K_SPACE, False)])
    run_app(app, 33.0)
    assert app.state == "result"
    app.close()
    src = ReplaySource(path, loop=False)
    kinds = [m["m"] for m in src.marks]
    assert kinds[:2] == ["registered", "round"] and "result" in kinds, kinds
    assert src.marks[1]["game"] == "paraugs" and len(src.frames) > 900
    import importlib.util
    spec = importlib.util.spec_from_file_location("session_tool", os.path.join(ENGINE, "tools", "session.py"))
    tool = importlib.util.module_from_spec(spec); spec.loader.exec_module(tool)
    for cmd in (["info", path], ["moves", path, "--quiet"], ["moves", path, "--game", "paraugs"],
                ["peaks", path], ["play", path, "--game", "paraugs"]):
        assert tool.main(cmd) == 0, cmd


def test_bot_plays_every_game_without_a_crash():
    import importlib.util
    spec = importlib.util.spec_from_file_location("bot_tool", os.path.join(ENGINE, "tools", "bot.py"))
    bot = importlib.util.module_from_spec(spec); spec.loader.exec_module(bot)
    from rbg.loader import discover
    specs, errors = discover(os.path.join(ROOT, "games"))
    assert not errors, errors
    for s in specs:
        rnd, res = bot.play(s, seed=2, seconds=20.0)
        assert rnd.ticks > 600 or res is not None, s.id
        still, _ = bot.play(s, seed=2, seconds=8.0, still=True)     # nobody moving must not crash
        assert not still.events or s.id, s.id
    # the same seed and the same moves give the same round
    a, ra = bot.play(specs[0], seed=3, seconds=15.0, draw=False)
    b, rb = bot.play(specs[0], seed=3, seconds=15.0, draw=False)
    assert [(round(t, 3), e.action) for t, e in a.events] == [(round(t, 3), e.action) for t, e in b.events]


def test_moves_during_hit_stop_are_kept():
    app = make_app("paraugs")
    pygame.mouse.get_focused = lambda: False
    run_app(app, 1.0)
    while app.game.wait > 0 or app.game.call != "LEC":
        if app.game.wait <= 0:
            app.game.next_call()
        run_app(app, 0.1)
    before = app.game.done
    app.fx.hitstop(0.2)
    run_app(app, 0.15, [key(pygame.K_SPACE)])       # the jump happens while the game holds still
    assert app.game.done == before and app.held_frames
    run_app(app, 0.3)
    assert app.game.done == before + 1
    app.close()
