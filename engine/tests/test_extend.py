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
        # a kick is read from the knee, so the first step of a run may pass for one; no more than that
        assert quiet(r, "RUN", "KICK") == [] and len(r.fired("KICK")) <= 1, r.log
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
        # the knee came up sharply: with no foot to look at, that is a (weak) kick too
        assert r.inp.level("ONE_LEG") < 0.1 and quiet(r, "KICK") == [], r.log
        r.log.clear(); r.downs.clear()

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
    # a taped round plays back to the very same score, in every game
    import random as _random
    from rbg import demo
    from rbg.headless import Round
    was, demo.MIN_SECONDS = demo.MIN_SECONDS, 0.0
    try:
        for s in specs:
            src = KeyboardSource()
            rnd = Round(s, seed=5, draw=False, tape=True)
            res = rnd.run(src, 200.0, on_tick=bot.Bot(s, src, _random.Random(3)))
            if res is None:
                continue
            path = rnd.tape.save(tempfile.mkdtemp(), res)
            pb = demo.Playback(s, *demo.load(path))
            while not pb.done:
                pb.step()
            assert pb.result is not None and pb.result.score == res.score, \
                f"{s.id}: the same seed and moves gave {pb.result} instead of {res}"
    finally:
        demo.MIN_SECONDS = was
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


def _shell_with_player_one():
    app = make_app()
    pygame.mouse.get_focused = lambda: False
    app.source.puppet.mouse_hand = None
    run_app(app, 0.3)
    run_app(app, 2.0, [key(pygame.K_u)])
    run_app(app, 0.3, [key(pygame.K_u, False)])
    for _ in range(40):
        if app.state == "menu":
            break
        run_app(app, 0.25)
    assert app.state == "menu" and app.player is not None, app.state
    return app


def test_second_player_joins_plays_and_leaves():
    from rbg.lock import ACTIVE, LOST, IDLE
    app = _shell_with_player_one()
    app.two_players = True              # off unless started with --two-players
    assert not app.two and app.p2_open
    run_app(app, 1.0, [key(pygame.K_o)])                 # someone walks up, beside the play area
    assert app.crowd.count == 1 and app.lock2.state == IDLE
    run_app(app, 1.0, [key(pygame.K_l)])                 # hands up out there is a cheer, not a join
    assert app.lock2.state == IDLE
    run_app(app, 1.2, [key(pygame.K_i)])                 # they step onto the play area, hands still up
    run_app(app, 1.5)
    assert app.lock2.state == ACTIVE and app.two, app.lock2.state
    assert app.player2.slot == 1 and app.player2.guest and app.lock2.track_id != app.lock.track_id
    run_app(app, 0.7, [key(pygame.K_l, False)])
    assert app.crowd.count == 0 and app.lock.state == ACTIVE     # a player is not the crowd
    spec = app.specs[0]
    assert app.can_two(spec)
    app.start_game(spec)
    assert app.state == "play" and app.mode == "2p"
    game = app.game
    assert len(game.ctx.players) == 2 and game.ctx.mode == "2p" and len(app.inp.players) == 2
    assert not app.p2_open
    while game.wait > 0 or game.call != "LEC":
        if game.wait <= 0:
            game.next_call()
        run_app(app, 0.1)
    run_app(app, 0.4, [key(pygame.K_F4), key(pygame.K_SPACE)])   # the keys move player two: they jump
    assert game.scores[1] > 0 and game.scores[0] == 0, game.scores
    assert app.inp.players[1].present and app.inp.present
    run_app(app, 0.2, [key(pygame.K_SPACE, False), key(pygame.K_F4)])
    # player two walks off: the round waits, then ends with what was scored
    run_app(app, 1.0, [key(pygame.K_o)])
    assert app.lock2.state == LOST and app.state == "play" and app.lost_lock() is app.lock2
    left = game.left
    run_app(app, 2.0)
    assert game.left == left                                     # paused
    run_app(app, 9.0)
    assert app.state == "result" and app.mode == "2p" and app.player2 is None, app.state
    row = app.store.db.execute("SELECT * FROM rounds").fetchone()
    detail = json.loads(row["detail"])
    assert row["mode"] == "2p" and row["name"] is None and detail["scores"][1] > 0
    assert detail["players"] == [app.player.name, app.player.name]      # two guests
    app.start_game(spec)
    assert app.mode == "1p" and len(app.game.ctx.players) == 1 and len(app.inp.players) == 1
    app.close()


def test_two_named_players_share_a_board_and_first_leaving_frees_both():
    from rbg.lock import ACTIVE, IDLE
    app = _shell_with_player_one()
    app.two_players = True
    app.player.name, app.player.guest = "ANNA", False
    app.player.profile_id = app.store.create_profile("ANNA", app.lock.measures)
    run_app(app, 0.2, [key(pygame.K_o)])
    run_app(app, 3.2, [key(pygame.K_i), key(pygame.K_l)])
    run_app(app, 0.5, [key(pygame.K_l, False)])
    assert app.two
    app.start_game(app.specs[0])
    assert app.mode == "2p"
    run_app(app, 31.5)
    assert app.state == "result", app.state
    rows = app.store.board("paraugs", 1, "2p")
    assert len(rows) == 1 and rows[0]["name"] == "ANNA+" + app.player2.name
    assert app.store.board("paraugs", 1, "1p") == []
    # player one walks out for good: nobody is left registered
    app.source.puppet.present = False
    run_app(app, 11.0)
    assert app.state == "attract" and app.lock.state == IDLE and app.lock2.state == IDLE
    assert app.player is None and app.player2 is None
    app.close()


def test_direct_game_for_two():
    import run
    argv = ["--mute", "--data", tempfile.mkdtemp(), "--games", os.path.join(ROOT, "games"),
            "--seed", "1", "--game", "paraugs", "--players", "2"]
    from rbg.app import App
    app = App(run.parse(argv), KeyboardSource())
    pygame.mouse.get_focused = lambda: False
    run_app(app, 1.5)
    assert app.state == "wait" and app.player is not None      # one body is not enough
    run_app(app, 2.5, [key(pygame.K_o), key(pygame.K_i)])      # a second body in the zone is
    assert app.state == "play" and app.mode == "2p", (app.state, app.lock2.state)
    app.close()


def test_best_round_is_taped_and_plays_back_the_same():
    from rbg import demo
    from rbg.loader import GameSpec
    data = tempfile.mkdtemp()
    app = make_app("paraugs", data=data)
    pygame.mouse.get_focused = lambda: False
    run_app(app, 1.0)
    for i in range(40):                       # jump at every call, crouch now and then
        run_app(app, 0.1, [key(pygame.K_SPACE)]); run_app(app, 0.3, [key(pygame.K_SPACE, False)])
        if i % 3 == 0:
            run_app(app, 0.5, [key(pygame.K_DOWN)]); run_app(app, 0.4, [key(pygame.K_DOWN, False)])
        if app.state != "play":
            break
    while app.state == "play":
        run_app(app, 0.5)
    score = app.sv["res"].score
    assert score > 0
    path = demo.tape_path(data, "paraugs")
    assert os.path.exists(path)
    head, ticks = demo.load(path)
    assert head["score"] == score and head["seed"] == 1 and len(ticks) > 1500
    spec = GameSpec(os.path.join(ROOT, "games", "paraugs")); spec.load()
    pb = demo.Playback(spec, head, ticks)
    while not pb.done:
        pb.step()
    assert pb.result is not None and pb.result.score == score        # the very same round
    # a worse round does not replace it; an equal or better one does
    worse = demo.Tape(spec, 1, "1p", app.round_players, [app.lock.base], app.flow, None)
    for _ in range(600):
        worse.tick(1 / 60, [[]])
    from rbg import Result
    assert worse.save(data, Result(score - 1)) is None
    assert worse.save(data, Result(score + 1)) == path
    short = demo.Tape(spec, 1, "1p", app.round_players, [app.lock.base], app.flow, None)
    short.tick(1 / 60, [[]])
    assert short.save(data, Result(10 ** 6)) is None                 # too short to show
    app.close()

    # the reel shows it, inside its own layers
    with open(path, "wb") as f:
        pass
    assert not demo.DemoReel([spec], data).paths() or demo.load(path) is None
    os.remove(path)
    reel = demo.DemoReel([spec], data, scale=1, pause=0.1)
    assert not reel.available() and reel.frame() is None
    reel.update(0.1)
    good = demo.Tape(spec, 1, "1p", [app.player], [app.lock.base], app.flow, 55)
    good.head, good.ticks = dict(head), ticks
    good.head.pop("score")
    assert good.save(data, Result(score)) == path
    assert reel.available()
    seen = set()
    for _ in range(60 * 34):
        reel.update(1 / 60)
        if reel.play is not None:
            seen.add(round(reel.progress, 1))
            assert reel.spec is spec and reel.score_text == spec.format_score(score)
            assert reel.name is None                                  # a guest's round
    assert reel.frame().get_size() == (320, 180) and len(seen) > 8
    assert reel.body() is None or "nose" in reel.body().joints
    # a tape whose game now refuses it is skipped, not fatal
    bad = dict(head, rules=99)
    import gzip
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json.dumps(bad) + "\n")
    reel2 = demo.DemoReel([spec], data, scale=1)
    reel2.update(0.1); reel2.update(0.1)
    assert reel2.play is None and not reel2.available()


def test_forgetting_a_profile_deletes_their_tape():
    from rbg import demo, Result, Player
    from rbg.flow import Flow
    from rbg.loader import GameSpec
    data = tempfile.mkdtemp()
    s = Store(data)
    m = dict(height=1.7, shoulder_w=0.4, torso=0.5, leg=0.85, arm=0.6)
    pid = s.create_profile("ANNA", m)
    spec = GameSpec(os.path.join(ROOT, "games", "paraugs"))
    p = Player("ANNA", 0, None, False, pid)
    p.flow = Flow()
    t = demo.Tape(spec, 1, "1p", [p], [None], Flow(), None)
    for _ in range(600):
        t.tick(1 / 60, [[]])
    path = t.save(data, Result(5))
    assert path and os.path.exists(path)
    s.forget(pid + 1)
    assert os.path.exists(path)
    s.forget(pid)
    assert not os.path.exists(path)
    s.close()


def test_kiosk_lets_an_idle_player_go_and_keeps_a_journal():
    import run
    from rbg import journal
    from rbg.app import App
    data = tempfile.mkdtemp()
    argv = ["--mute", "--data", data, "--games", os.path.join(ROOT, "games"), "--seed", "1", "--kiosk"]
    args = run.parse(argv)
    assert args.fullscreen
    app = App(args, KeyboardSource())
    pygame.mouse.get_focused = lambda: False
    app.source.puppet.mouse_hand = None
    run_app(app, 0.3)
    run_app(app, 2.0, [key(pygame.K_u)])
    run_app(app, 3.0, [key(pygame.K_u, False)])
    assert app.state == "menu", app.state
    run_app(app, 60.0)
    assert app.state == "menu" and app.running
    run_app(app, 20.0)
    assert app.state == "attract" and app.player is None        # let go after standing idle
    run_app(app, 0.2, [key(pygame.K_ESCAPE)])
    assert app.running                                           # Esc does not close a kiosk
    q = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_CTRL, unicode="")
    run_app(app, 0.1, [q])
    assert not app.running
    app.close()
    kinds = [ln["e"] for ln in journal.read(data)]
    assert kinds[0] == "start" and kinds[-1] == "stop", kinds
    for k in ("registered", "idle_out", "released"):
        assert k in kinds, kinds

    # the restart loop: a crash is logged and the shell comes back
    calls = []

    class Boom:
        def __init__(self, a, s):
            calls.append(1)
            self.journal = journal.Journal(data)
            self.store = type("S", (), {"close": lambda self: None})()

        def run(self):
            if len(calls) < 3:
                raise RuntimeError("boom")

    assert run.run_kiosk(Boom, args, None, pause_s=0.0) == 0 and len(calls) == 3
    assert open(os.path.join(data, "crash.log")).read().count("RuntimeError: boom") == 2
    calls.clear()

    class Always(Boom):
        def run(self):
            raise RuntimeError("always")

    assert run.run_kiosk(Always, args, None, max_restarts=2, pause_s=0.0) == 1 and len(calls) == 3


def test_stats_tool_reads_the_journal():
    import importlib.util
    from rbg import journal
    data = tempfile.mkdtemp()
    app = make_app("paraugs", data=data)
    pygame.mouse.get_focused = lambda: False
    run_app(app, 33.0)
    assert app.state == "result"
    app.start_game(app.direct)
    run_app(app, 2.0)
    app.source.puppet.present = False                  # walks off mid-round
    run_app(app, 12.0)
    app.close()
    spec = importlib.util.spec_from_file_location("stats_tool", os.path.join(ENGINE, "tools", "stats.py"))
    tool = importlib.util.module_from_spec(spec); spec.loader.exec_module(tool)
    s = tool.summarize(journal.read(data))
    g = s["games"]["paraugs"]
    assert g["started"] == 2 and g["ended"] == 2 and g["early"] == 1, g
    assert len(s["visits"]) == 1 and s["per_visit"] == [2]
    lines = []
    tool.report(s, lines.append)
    assert any("paraugs" in ln and "50%" in ln for ln in lines), lines
    assert tool.main(["--data", data]) == 0 and tool.main(["--data", tempfile.mkdtemp()]) == 0


def test_render_scale_for_big_displays():
    from rbg.render import pick_render_scale, G
    from rbg.render import pick_display
    assert pick_render_scale((1280, 720)) == (4, False)
    assert pick_render_scale((1512, 982)) == (4, False)         # a laptop: drawn at full size, bars round it
    assert pick_render_scale((1920, 1080)) == (4, True)         # drawn at 720p, the graphics card fills the screen
    assert pick_render_scale((3840, 2160)) == (4, True)         # 4K costs the same
    assert pick_render_scale((1920, 1080), cap=6) == (6, False) # --render-scale 6 on a fast machine
    assert pick_render_scale((1920, 1080), cap=3) == (3, True)  # --render-scale 3 on a slow one
    assert pick_render_scale((200, 100)) == (1, False)
    assert pick_display([(1512, 982), (2560, 1440)]) == 1       # the external monitor wins
    assert pick_display([(2560, 1440), (1512, 982)]) == 0
    assert pick_display([(1920, 1080), (1920, 1080)]) == 1      # equal: the one listed after the built-in
    assert pick_display([(1512, 982), (2560, 1440)], 0) == 0    # --display 0
    assert pick_display([(1512, 982)], 3) == 0
    assert pick_display([]) == 0
    # the quick way of putting the picture on the screen gives the very same pixels
    win = pygame.display.set_mode((1280, 720))
    shots = []
    for fast in (False, True):
        G.fast_present = fast
        g = G(4)
        g.begin()
        pygame.draw.rect(g.lo, (200, 40, 40), (10, 10, 100, 60))
        veil = pygame.Surface((100, 60), pygame.SRCALPHA)
        veil.fill((10, 200, 40, 90))
        g.lo.blit(veil, (60, 40))                    # see-through things blitted on the 8-bit layer
        pygame.draw.circle(g.hd, (20, 30, 240, 128), (640, 360), 200)
        g.text("ĀBOLS", 20, 100, g.pal.plaster, scale=2)
        for shake in ((0, 0), (1.5, -1)):
            g.shake(*shake)
            g.present(win)
            shots.append(pygame.image.tobytes(win, "RGB"))
    G.fast_present = True
    assert shots[0] == shots[2] and shots[1] == shots[3] and shots[0] != shots[1]


def test_player_figure_follows_the_body_and_can_be_touched():
    r = Rig(); r.join(); r.step(0.5)
    inp = r.inp
    assert inp.body is not None and inp.present
    inp.stage(cx=100, floor_y=160, height=80)
    pts = inp.mirror()
    assert abs(pts["l_ankle"][1] - 160) < 2 and abs((pts["l_ankle"][0] + pts["r_ankle"][0]) / 2 - 100) < 2
    assert 70 < 160 - pts["nose"][1] < 78                          # nose near the top of an 80-unit figure
    assert pts["r_wrist"][0] > pts["l_wrist"][0]                   # a mirror: right hand on the right
    assert inp.touch(*pts["nose"], r=3) == "nose"
    assert inp.touch(pts["nose"][0], pts["nose"][1] - 30, r=5) is None
    r.p.key(pygame.K_h, True); r.step(0.6)                         # right hand up: it can reach higher things
    up = inp.mirror()
    assert up["r_wrist"][1] < pts["nose"][1] - 10
    assert inp.touch(up["r_wrist"][0], up["r_wrist"][1] - 2, r=4, parts=("l_wrist", "r_wrist")) == "r_wrist"
    r.p.key(pygame.K_h, False)
    r.tap(pygame.K_RIGHT); r.step(1.0)                             # a sidestep moves the figure
    assert inp.mirror()["nose"][0] > pts["nose"][0] + 12
    inp.stage(cx=100, floor_y=160, height=80, follow=False)
    assert abs(inp.mirror()["nose"][0] - 100) < 3                  # or it stays put
    r.tap(pygame.K_SPACE); r.step(0.2)
    assert inp.mirror()["l_ankle"][1] < 158                        # a jump leaves the floor
    r.step(1.0)
    # eased: between two camera frames the figure keeps gliding
    a = inp.mirror()["nose"]
    r.p.key(pygame.K_DOWN, True); r.t += DT; r.p.step(DT)
    pf = r.lock.update(BodiesFrame(r.t, [r.p.body()]))
    inp.tick(1 / 60, [pf]); b = inp.mirror()["nose"]
    inp.tick(1 / 60, []); c = inp.mirror()["nose"]
    assert a[1] <= b[1] < c[1] or (b[1] == a[1] and c[1] == a[1]), (a, b, c)
    r.p.key(pygame.K_DOWN, False)
    # drawn where it stands, in the player's colour
    from rbg.render import G
    g = G(2); g.begin()
    inp.stage(cx=100, floor_y=160, height=80)
    r.step(1.0)
    g.figure(inp, shadow=False)
    nose = inp.mirror()["nose"]
    assert tuple(g.hd.get_at((round(nose[0] * 2), round(nose[1] * 2))))[:3] == g.pal.amber
    assert g.hd.get_at((2, 2))[3] == 0
    g.begin(); g.figure(inp, alpha=120, color=g.pal.verdigris)
    assert 100 < g.hd.get_at((round(nose[0] * 2), round(nose[1] * 2)))[3] < 140
    # gone when the player is
    r.p.present = False; r.step(1.0)
    assert inp.body is None and inp.mirror() == {} and inp.touch(100, 100, 500) is None
    g.begin(); g.figure(inp)
    assert g.hd.get_bounding_rect().w == 0


def test_forgiving_timing_listening_and_exertion():
    r = Rig(); r.join(); r.step(0.5)
    inp = r.inp
    assert inp.recent("JUMP") is None
    r.tap(pygame.K_SPACE); r.step(0.12)
    assert inp.fired("JUMP") is None                     # the tick it fired on has passed
    assert inp.recent("JUMP", 0.02) is None              # too long ago for a tight window
    e = inp.recent("JUMP", 0.3, take=False)
    assert e is not None and e.action == "JUMP"
    assert inp.recent("JUMP", 0.3) is e and inp.recent("JUMP", 0.3) is None      # handed out once
    r.step(1.0)
    try:
        inp.recent("NOPE"); assert False
    except KeyError:
        pass
    # listening for one thing: the others stay quiet but are still measured
    r.log.clear(); r.downs.clear()
    inp.listen("SQUAT")
    r.tap(pygame.K_SPACE); r.step(1.0); r.tap(pygame.K_a); r.step(0.8)
    assert not r.log and inp.recent("JUMP", 5.0) is None, r.log
    r.p.key(pygame.K_DOWN, True); r.step(0.6)
    assert "SQUAT" in r.downs and inp.level("SQUAT") > 0.9 and inp.level("STAND") < 0.1
    r.p.key(pygame.K_DOWN, False); r.step(0.8)
    assert not r.fired("STAND")
    inp.listen()
    r.tap(pygame.K_SPACE); r.step(1.0)
    assert len(r.fired("JUMP")) == 1
    # exertion: rises with a lot of movement, falls back with rest
    calm = inp.exertion
    assert calm < 0.2
    r.p.key(pygame.K_t, True)
    for _ in range(12):
        r.tap(pygame.K_c); r.step(1.0)
    busy = inp.exertion
    r.p.key(pygame.K_t, False); r.step(20.0)
    assert busy > calm + 0.15 and inp.exertion < busy * 0.5, (calm, busy, inp.exertion)
    inp.reset()
    assert inp.exertion == 0.0 and inp._listen is None


def test_noisy_source_spoils_frames_the_same_way_every_time():
    from rbg.sources.noisy import NoisySource, PROFILES

    def run(profile, seed):
        src = NoisySource(KeyboardSource(), profile, seed=seed)
        out, now = [], 0.0
        for _ in range(600):
            now += DT
            out += src.poll(now)
        return src, out

    src, a = run("bad", 3)
    _, b = run("bad", 3)
    _, c = run("bad", 4)
    assert [f.to_json() for f in a] == [f.to_json() for f in b]          # same seed, same faults
    assert [f.to_json() for f in a] != [f.to_json() for f in c]
    secs = 600 * DT
    assert 11 * secs < len(a) < 15 * secs and src.stats["dropped"] > 0     # about 15 a second, some lost
    assert all(y.t > x.t for x, y in zip(a, a[1:]))
    _, good = run("good", 1)
    assert len(good) > 28 * secs
    clean = Puppet().body().joints["l_hip"]
    off = max(abs(f.bodies[0].joints["l_hip"][0] - clean[0]) for f in good)
    assert 0.0 < off < 0.05                                              # wobbles, but stays a body
    try:
        NoisySource(KeyboardSource(), "normal", wobble=1)
        assert False
    except ValueError:
        pass
    assert set(PROFILES) == {"good", "normal", "bad", "webcam", "room"}


def test_moves_hold_up_against_a_rough_camera():
    sys.path.insert(0, os.path.join(ENGINE, "tools"))
    import movecheck as mc
    # a player who only stands or fidgets fires nothing, on a usual camera picture
    for kind in ("idle", "fidget"):
        clean = mc.perform(kind, 1.0, 2.6, 20.0, None, 1)[0]
        noisy, _, lost, _ = mc.perform(kind, 1.0, 2.6, 20.0, "normal", 1)
        assert lost == 0
        for m in ("swing", "wave", "steer", "clap", "jump", "flap", "lunge", "run", "reach", "step", "lane"):
            assert len(noisy[m]["fires"]) <= len(clean[m]["fires"]), (kind, m, noisy[m]["fires"])
    # and the moves themselves still come through
    res = mc.check(["jump", "wave", "swing", "run", "steer", "clap"], ["normal"], 6, 1)["normal"]
    assert res["lost"] == 0
    for m, r in res["rows"].items():
        assert r["want"] >= 40 and r["missed"] <= 0.08 and r["extra"] <= 2.5, (m, r)
        assert r["idle"] <= 0.5, (m, r)
    assert mc.main(["--move", "jump", "--profile", "good", "--loops", "3", "--max-missed", "0.1"]) == 0


def test_lunge_and_kick_work_with_no_depth():
    """A webcam gives no depth: every joint sits at the body's distance."""
    sys.path.insert(0, os.path.join(ENGINE, "tools"))
    import movecheck as mc
    res = mc.check(["lunge", "kick", "jump", "squat"], ["webcam"], 6, 1)["webcam"]
    for m, r in res["rows"].items():
        assert r["want"] >= 40 and r["missed"] <= 0.12 and r["extra"] <= 2.5, (m, r)
        assert r["idle"] <= 0.5 and r["fidget"] <= 1.5, (m, r)


def test_no_move_needs_the_feet():
    """A small room: the picture ends at the knees. The `room` picture is a webcam with no ankles."""
    sys.path.insert(0, os.path.join(ENGINE, "tools"))
    import movecheck as mc
    res = mc.check(["jump", "squat", "kick", "run", "one_leg", "hands_low", "stand"], ["room"], 4, 1)["room"]
    assert res["lost"] == 0                     # the player joined and was never dropped
    for m, r in res["rows"].items():
        assert r["want"] >= 12 and r["missed"] <= 0.12 and r["extra"] <= 3.0, (m, r)
        assert r["idle"] <= 0.5, (m, r)


def test_running_and_standing_up_are_not_jumps():
    r = Rig(1.0); r.join(); r.step(1.0); r.log.clear()
    r.p.key(pygame.K_t, True); r.step(3.0); r.p.key(pygame.K_t, False); r.step(1.0)
    assert r.fired("RUN") and not r.fired("JUMP"), r.log
    r.log.clear()
    for _ in range(3):                          # squat and stand up again
        r.p.key(pygame.K_DOWN, True); r.step(0.8); r.p.key(pygame.K_DOWN, False); r.step(0.8)
    assert not r.fired("JUMP"), r.log
    r.tap(pygame.K_SPACE); r.step(1.0)
    assert len(r.fired("JUMP")) == 1, r.log


def test_a_misplaced_wrist_is_not_a_swing_and_a_hidden_hand_keeps_the_player():
    from rbg.frames import Body
    from rbg.lock import PlayerLock, ACTIVE
    r = Rig(1.0); r.join()
    r.step(0.5); r.log.clear()
    lock = PlayerLock(0, auto=True)
    p, t = Puppet(), 0.0
    p.mouse_hand = None
    seen = 0
    for i in range(120):
        t += 1 / 30
        b = p.body()
        if i == 60:                 # one frame with the right wrist 30 cm off
            w = b.joints["r_wrist"]
            b.joints["r_wrist"] = (w[0] + 0.3, w[1] + 0.1, w[2])
        if 80 <= i < 110:           # a second with no right wrist at all
            b = Body(b.track_id, {k: v for k, v in b.joints.items() if k != "r_wrist"}, color=b.color)
        pf = lock.update(BodiesFrame(t, [b]))
        if lock.base is None:
            continue
        assert pf is not None and lock.state == ACTIVE, i
        if 80 <= i < 110:
            assert pf.body.conf["r_wrist"] == 0.0 and "r_wrist" in pf.joints
            seen += 1
        r.inp.tick(1 / 30, [pf])
        r.log += [(e.action, e.side) for e in r.inp.events]
    assert seen == 30 and "lost" not in lock.events
    assert not [e for e in r.log if e[0] == "SWING"], r.log


def test_frame_meter_counts_screen_and_camera_frames():
    app = make_app()
    for _ in range(70):
        app.step(1 / 60)
        app.meter(1 / 60, 0.004, 0.001)
    m = app.perf["show"]
    assert 55 < m["fps"] < 65 and 25 < m["cam"] < 35 and 3.9 < m["step"] < 4.1
    app.overlay = True
    app.step(DT)
    app.close()


def _as_webcam(body, torso=0.50, ears=None):
    """What the camera source makes of a body with no depth: scaled so the torso is
    half a metre, every joint at one distance. ears: the real ear-to-ear width."""
    from rbg.frames import Body, dist
    j = dict(body.joints)
    if ears:
        mid_x = (j["l_ear"][0] + j["r_ear"][0]) / 2
        for n, sign in (("l_ear", -1), ("r_ear", 1)):
            j[n] = (mid_x + sign * ears / 2, j[n][1], j[n][2])
    k = torso / dist(body.chest, body.hip)
    z = body.hip[2] * k
    return Body(body.track_id, {n: (p[0] * k, p[1] * k, z) for n, p in j.items()}, color=body.color)


def test_a_webcam_still_tells_a_child_from_an_adult():
    from rbg.frames import measures
    from rbg.lock import PlayerLock, ACTIVE, true_height
    for scale, ears, lo, hi in ((1.0, 0.145, 1.62, 1.90), (0.72, 0.14, 1.10, 1.40), (0.85, 0.142, 1.35, 1.62)):
        p = Puppet(scale, z=2.0)
        p.mouse_hand = None
        lock = PlayerLock(0, auto=True)
        t = 0.0
        while lock.state != ACTIVE:
            t += 1 / 30
            lock.update(BodiesFrame(t, [_as_webcam(p.body(), ears=ears)]))
            assert t < 3
        real = measures(p.body())["height"]
        assert lo < lock.height < hi and abs(lock.height - real) < 0.12, (scale, lock.height, real)
        # the camera's own figure is the same for everyone: that is the problem being solved
        assert 1.55 < lock.measures["height"] < 1.80
    # a child at 3 m is put at 4 m by the camera, outside the play area: still let in
    from rbg.lock import in_zone, place, ZONE
    kid = _as_webcam(Puppet(0.72, z=3.0).body(), ears=0.14)
    assert kid.hip[2] > ZONE["z_max"] and in_zone(kid) and abs(place(kid)[1] - 3.0) < 0.15
    grown = _as_webcam(Puppet(1.0, z=4.2).body(), ears=0.145)
    assert not in_zone(grown)
    # with depth nothing is changed
    lock = PlayerLock(0, auto=True)
    p = Puppet(0.72); p.mouse_hand = None
    t = 0.0
    while lock.state != ACTIVE:
        t += 1 / 30
        lock.update(BodiesFrame(t, [p.body()]))
    assert lock.height == lock.measures["height"] < 1.40
    assert true_height([], 1.7) == 1.7


def test_bending_forward_on_a_webcam_is_not_a_step_back():
    from rbg.frames import Body
    from rbg.inputs import PlayerInput, build_actions
    from rbg.lock import PlayerLock, ACTIVE
    p = Puppet(1.0)
    p.mouse_hand = None
    lock = PlayerLock(0, auto=True)
    inp = PlayerInput(build_actions({"actions": {"SOLIS": {"move": "step"}}}))
    t, fired = 0.0, []

    def feed(grow=1.0):
        nonlocal t
        t += 1 / 30
        b = _as_webcam(p.body())
        if grow != 1.0:         # the torso looks shorter, so the camera puts the body further away
            b = Body(b.track_id, {n: (q[0] * grow, q[1] * grow, q[2] * grow) for n, q in b.joints.items()})
        pf = lock.update(BodiesFrame(t, [b]))
        if pf is not None and lock.state == ACTIVE:
            inp.tick(1 / 30, [pf])
            fired.extend(inp.events)
        return pf

    for _ in range(30):
        feed()
    for i in range(45):         # bend forward: the torso looks up to a quarter shorter
        pf = feed(1.0 + 0.25 * min(1.0, i / 10))
    assert pf.flat and abs(pf.distance - pf.base.spot_z) < 0.05 and pf.hip[2] > pf.base.spot_z + 0.5
    assert not fired, fired
    # a real step back still reads: the shoulders shrink with everything else
    p.key(pygame.K_s, True); p.key(pygame.K_s, False)
    for _ in range(45):
        p.step(1 / 30)
        feed()
    assert [e.action for e in fired] == ["SOLIS"] and inp.value("SOLIS") == -1.0


def test_joining_with_the_hands_out_of_the_picture():
    from rbg.frames import Body
    from rbg.lock import PlayerLock, ACTIVE, ENROLLING
    p = Puppet(1.12, z=1.9)             # tall and near: raised hands are above the picture
    p.mouse_hand = None
    lock = PlayerLock(0, auto=False)
    t = 0.0

    def feed(cut):
        nonlocal t
        t += 1 / 30
        p.step(1 / 30)
        b = p.body()
        if cut:
            b = Body(b.track_id, {n: q for n, q in b.joints.items() if not n.endswith("_wrist")}, color=b.color)
        return lock.update(BodiesFrame(t, [b]))

    for _ in range(20):
        feed(False)
    assert lock.state == "idle"
    p.key(pygame.K_u, True)
    for _ in range(15):
        feed(False)                     # arms on the way up, still seen
    for _ in range(60):
        pf = feed(True)                 # held up, wrists gone
    assert lock.state == ACTIVE and pf is not None and pf.body.conf["l_wrist"] == 0.0
    assert abs(lock.base.arm - 0.57 * 1.12) < 0.05, lock.base.arm
    p.key(pygame.K_u, False)
    for i in range(30):                 # hands come down and are seen again: never lost
        pf = feed(i < 5)
        assert pf is not None and lock.state == ACTIVE
    assert "lost" not in lock.events and pf.body.conf.get("l_wrist", 1.0) != 0.0
    # a body with no elbows either cannot be helped
    b = p.body()
    bare = Body(9, {n: q for n, q in b.joints.items() if "wrist" not in n and "elbow" not in n})
    from rbg.lock import with_hands
    assert not with_hands(bare).complete


def test_a_moving_hand_pointer_is_drawn_a_little_ahead():
    from rbg import inputs
    from rbg.inputs import PlayerInput
    from rbg.lock import PlayerLock, ACTIVE

    def behind(lead):
        old, inputs.POINTER_LEAD = inputs.POINTER_LEAD, lead
        try:
            p = Puppet(); lock = PlayerLock(0, auto=True); inp = PlayerInput({})
            p.mouse_live = False
            t, x, gaps = 0.0, 100.0, []
            for i in range(150):
                t += 1 / 30
                if lock.state == ACTIVE:
                    p.mouse_live = True
                    if 60 <= i < 110:
                        x += 4.0                        # 120 lo units a second to the right
                    p.mouse = (x, 90.0)
                pf = lock.update(BodiesFrame(t, [p.body()]))
                if lock.base is None:
                    continue
                for _ in range(2):
                    inp.tick(1 / 60, [pf] if _ == 0 and pf else [])
                if 80 <= i < 110:
                    gaps.append(x - inp.pointer("right").x)
            return sum(gaps) / len(gaps), abs(inp.pointer("right").x - x)
        finally:
            inputs.POINTER_LEAD = old

    plain, rest0 = behind(0.0)
    led, rest1 = behind(0.07)
    # the puppet has no delay, so here the led pointer runs ahead; a camera is 60+ ms late
    assert plain > 1.0 and plain - 10.0 < led < plain - 2.5, (plain, led)
    assert rest0 < 0.5 and rest1 < 0.5                           # and exactly on it at rest


def test_the_best_moment_of_a_round_is_found_and_replayed():
    from rbg.frames import PlayerFrame
    from rbg.lock import PlayerLock, ACTIVE
    from rbg.moments import Moments, pick

    def record(act, scale=1.0, real=1.0):
        p = Puppet(scale); p.mouse_hand = None
        lock = PlayerLock(0, auto=True)
        t, m = 0.0, None
        for i in range(240):
            t += 1 / 30
            p.step(1 / 30)
            if lock.state == ACTIVE and m is None:
                m = Moments(lock.base, 0, real)
            act(i, p, m, t)
            b = p.body()
            pf = lock.update(BodiesFrame(t, [b]))
            if m is not None and pf is not None:
                if i == 100:            # one frame with a wrist far off: not a fast hand
                    j = dict(pf.body.joints); w = j["l_wrist"]; j["l_wrist"] = (w[0] - 0.5, w[1] + 0.3, w[2])
                    pf = PlayerFrame(pf.t, 0, type(b)(1, j), pf.base)
                m.feed(t, pf)
        return m

    still = record(lambda i, p, m, t: None)
    assert still.best() is None and pick([still, None]) is None

    def jump(i, p, m, t):
        if i == 150:
            p.key(pygame.K_SPACE, True)
    clip = record(jump).best()
    assert clip.kind == "jump" and 28 < clip.stat < 38, (clip.kind, clip.stat)      # the puppet jumps 34 cm
    assert 0.8 < clip.length / 2 <= 1.7 and clip.body(0.0).joints and len(clip.trail(1.0)) == 4
    top = max(clip.body(s / 10).joints["l_ankle"][1] for s in range(0, 33))
    assert top - clip.base.ankle_y > 0.25
    # a webcam's body is put right by the real-size factor
    assert abs(record(jump, real=0.7).best().stat - clip.stat * 0.7) < 1.0

    def squat_then_point(i, p, m, t):
        if i == 120:
            p.key(pygame.K_DOWN, True)
        if i == 150:
            p.key(pygame.K_DOWN, False)
        if i == 200 and m is not None:
            m.note(t, "ZELTA PĪLE", 1.0)
    m = record(squat_then_point)
    kinds = sorted(c[2] for c in m._candidates())
    assert kinds == ["game", "squat"], kinds
    clip = m.best()
    assert clip.kind == "game" and clip.label == "ZELTA PĪLE"      # what the game points at wins


def test_the_result_screen_opens_with_the_replay():
    def play(*extra):
        app = make_app("paraugs")
        if extra:
            app.replays = False
        p = app.source.puppet
        i = 0
        while app.state != "result":
            i += 1
            assert i < 60 * 60
            if app.state == "play" and i % 50 == 0:
                p.key(pygame.K_SPACE, True)
            app.step(1 / 60)
        return app

    app = play()
    assert app.replaying and app.sv["clip"].kind == "jump" and app.sv["res"] is not None
    n = 0
    while app.replaying:
        app.step(1 / 60); n += 1
        assert n < 60 * 5
    assert n > 60 and app.state == "result" and app.state_t < 0.1
    app.step(1 / 60)
    app.close()
    app = play("--no-replay")
    assert not app.replaying
    assert app.opening and app.sv["outro"] is not None       # the last frame, dimming under the word
    run_app(app, app.OUTRO + 0.1)
    assert not app.opening and app.state == "result"
    app.close()
    import run
    assert run.parse(["--no-replay"]).no_replay


def test_one_player_only_when_asked_for():
    """Started with --one-player, a second person who raises their hands stays a
    bystander: nothing waits for them."""
    app = _shell_with_player_one()
    assert app.two_players and app.p2_open               # two can play unless told otherwise
    app.two_players = False
    assert not app.p2_open
    run_app(app, 0.5, [key(pygame.K_o)])
    run_app(app, 3.5, [key(pygame.K_i), key(pygame.K_l)])     # onto the play area, join pose held
    assert app.lock2.state == "idle" and app.player2 is None and not app.two
    assert app.crowd.count == 1 and app.lock.state == "active"
    app.close()
    import run
    assert run.parse(["--one-player"]).one_player and not run.parse([]).one_player


def test_a_long_round_keeps_few_frames_and_still_finds_its_moment():
    """Rounds end only when the player fails, so they can be long: the frames kept for
    the replay stay few, and the best jump of the round is still the one shown."""
    from rbg.lock import PlayerLock, ACTIVE
    from rbg.moments import Moments
    p = Puppet(1.0); p.mouse_hand = None
    lock = PlayerLock(0, auto=True)
    t, m, most = 0.0, None, 0
    for i in range(30 * 120):             # two minutes at 30 frames a second
        t += 1 / 30
        p.step(1 / 30)
        if i % 300 == 150:
            p.key(pygame.K_SPACE, True)
        elif i % 300 == 160:
            p.key(pygame.K_SPACE, False)
        pf = lock.update(BodiesFrame(t, [p.body()]))
        if lock.state == ACTIVE and m is None:
            m = Moments(lock.base)
        if m is not None and pf is not None:
            m.feed(t, pf)
            most = max(most, len(m.frames))
        if i == 30 * 60 and m is not None:
            m.note(t, "ZELTA PĪLE", 0.2)
    assert most < 700, most               # not 3600
    clip = m.best()
    assert clip is not None and clip.kind in ("jump", "game"), clip and clip.kind
    assert len(clip.frames) >= 8
