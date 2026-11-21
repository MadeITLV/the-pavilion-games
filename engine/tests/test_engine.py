"""Headless tests: python engine/tests/test_engine.py"""
import json, os, sys, tempfile, types
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.dirname(HERE)
ROOT = os.path.dirname(ENGINE)
sys.path.insert(0, ENGINE)
import pygame
from rbg.sources.keyboard import Puppet, KeyboardSource
from rbg.frames import BodiesFrame
from rbg.lock import PlayerLock, ACTIVE, LOST, IDLE
from rbg.inputs import PlayerInput, build_actions
from rbg.moves import LIBRARY
from rbg.store import Store

DT = 1 / 30
ALL = {"actions": {n.upper(): {"move": n} for n in LIBRARY}}


class Rig:
    """A puppet, a lock and every library move bound, stepped at camera rate."""
    def __init__(self, scale=1.0):
        self.p = Puppet(scale)
        self.lock = PlayerLock(0, auto=False)
        self.inp = PlayerInput(build_actions(ALL))
        self.t = 0.0
        self.log = []
        self.downs = []

    def step(self, seconds):
        for _ in range(round(seconds / DT)):
            self.t += DT
            self.p.step(DT)
            bodies = [self.p.body()] if self.p.present else []
            pf = self.lock.update(BodiesFrame(self.t, bodies))
            self.inp.tick(DT, [pf] if pf else [])
            self.log += [(e.action, e.side, round(e.strength, 2)) for e in self.inp.events]
            self.downs += [n for n, a in self.inp.actions.items() if a.down]

    def tap(self, key, hold=0.0):
        self.p.key(key, True)
        if hold:
            self.step(hold)
        self.p.key(key, False)

    def join(self):
        self.p.mouse_hand = None
        self.p.key(pygame.K_u, True)
        self.step(1.8)
        self.p.key(pygame.K_u, False)
        self.step(0.5)
        assert self.lock.state == ACTIVE, self.lock.state
        self.log.clear(); self.downs.clear()

    def fired(self, name):
        return [e for e in self.log if e[0] == name]


def test_join_needs_pose():
    r = Rig()
    r.step(2.0)
    assert r.lock.state == IDLE
    r.join()
    assert abs(r.lock.measures["height"] - 1.75) < 0.12, r.lock.measures


def expect_only(r, fired, downs=()):
    """Exactly these actions fired; nothing else did."""
    got = sorted({e[0] for e in r.log})
    assert got == sorted(fired), f"fired {got}, expected {sorted(fired)}"
    for d in downs:
        assert d in r.downs, f"{d} did not turn on; downs {r.downs}"


def test_moves():
    for scale in (1.0, 0.7):                       # an adult and a child-sized body
        r = Rig(scale); r.join()
        r.step(1.0); expect_only(r, [])
        assert r.inp.level("STAND") > 0.9 and r.inp.level("SQUAT") < 0.1

        r.tap(pygame.K_SPACE); r.step(1.0)
        assert len(r.fired("JUMP")) == 1, r.log
        expect_only(r, ["JUMP"]); r.log.clear(); r.downs.clear()

        r.p.key(pygame.K_DOWN, True); r.step(1.0)
        assert r.inp.level("SQUAT") > 0.95 and r.inp.held("SQUAT") > 0.5
        assert "SQUAT" in r.downs
        r.p.key(pygame.K_DOWN, False); r.step(1.0)
        assert r.inp.level("SQUAT") < 0.05
        expect_only(r, ["STAND"]); assert len(r.fired("STAND")) == 1
        r.log.clear(); r.downs.clear()

        r.tap(pygame.K_RIGHT); r.step(1.0)
        assert r.inp.value("LANE") == 1, r.inp.value("LANE")
        r.tap(pygame.K_LEFT); r.tap(pygame.K_LEFT); r.step(1.5)
        assert r.inp.value("LANE") == -1
        r.tap(pygame.K_RIGHT); r.step(1.0)
        assert r.inp.value("LANE") == 0
        expect_only(r, ["LANE"]); assert len(r.fired("LANE")) == 4, r.log
        r.log.clear(); r.downs.clear()

        r.p.key(pygame.K_e, True); r.step(0.8)
        assert r.inp.value("LEAN") > 0.9
        r.p.key(pygame.K_e, False); r.p.key(pygame.K_q, True); r.step(0.8)
        assert r.inp.value("LEAN") < -0.9
        r.p.key(pygame.K_q, False); r.step(0.8)
        expect_only(r, []); r.log.clear(); r.downs.clear()

        r.tap(pygame.K_f); r.step(1.2)
        f = r.fired("FLAP"); assert len(f) == 1, r.log
        medium = f[0][2]
        r.log.clear()
        r.tap(pygame.K_r); r.step(1.2)
        f = r.fired("FLAP"); assert len(f) == 1, r.log
        assert 0.45 < medium < 0.8 and f[0][2] > 0.9, (medium, f[0][2])
        r.log = [e for e in r.log if e[0] != "SWING"]     # arms flung up: a swing is fair
        expect_only(r, ["FLAP"]); r.log.clear(); r.downs.clear()

        r.p.key(pygame.K_g, True); r.step(0.8)
        assert r.inp.level("ARMS_OUT") > 0.9
        r.p.key(pygame.K_g, False); r.step(0.8)
        assert r.inp.level("ARMS_OUT") < 0.1
        r.log.clear(); r.downs.clear()

        for key, side in ((pygame.K_a, "left"), (pygame.K_d, "right")):
            r.tap(key); r.step(0.8)
            k = r.fired("KICK"); assert len(k) == 1 and k[0][1] == side, r.log
            expect_only(r, ["KICK"]); r.log.clear()

        r.p.mouse_hand = "right"; r.p.mouse = (200, 90); r.step(0.6); r.log.clear(); r.downs.clear()
        r.tap(pygame.K_x); r.step(0.8)
        l = r.fired("LUNGE"); assert len(l) == 1 and l[0][1] == "right", r.log
        expect_only(r, ["LUNGE"]); r.log.clear()

        # slow hand: pointer follows, no swing
        for i in range(30):
            r.p.mouse = (200 + i * 2, 90); r.step(DT)
        p = r.inp.pointer("right")
        assert abs(p.x - 258) < 6 and abs(p.y - 90) < 4, (p.x, p.y)
        assert p.tracked and not r.fired("SWING")
        # fast drag: one swing, with a path
        for i in range(5):
            r.p.mouse = (258 - i * 30, 90 + i * 8); r.step(DT)
        r.step(0.4)
        s = [e for e in r.log if e[0] == "SWING"]
        assert len(s) == 1 and s[0][1] == "right", r.log
        r.log.clear(); r.downs.clear()

        r.p.mouse_hand = None; r.step(0.6); r.log.clear(); r.downs.clear()
        r.tap(pygame.K_m); r.step(1.0)
        assert len(r.fired("HAND_TO_MOUTH")) == 1, r.log
        r.log.clear(); r.downs.clear()

        r.p.key(pygame.K_v, True); r.step(1.5)
        assert r.inp.level("WAVE") == 1.0 and len(r.fired("WAVE")) == 1, r.log
        r.p.key(pygame.K_v, False); r.step(1.2)
        assert r.inp.level("WAVE") == 0.0
        r.log.clear(); r.downs.clear()

        r.p.key(pygame.K_u, True); r.step(0.6)
        assert r.inp.level("HANDS_UP") > 0.9
        r.p.key(pygame.K_u, False); r.step(0.6)
        r.p.key(pygame.K_DOWN, True); r.p.key(pygame.K_b, True); r.step(0.8)
        assert r.inp.level("HANDS_LOW") > 0.9, r.inp.level("HANDS_LOW")
        r.p.key(pygame.K_DOWN, False); r.p.key(pygame.K_b, False); r.step(0.8)
        assert r.inp.level("HANDS_LOW") < 0.1 and r.inp.level("HANDS_UP") < 0.1


def test_a_grab_needs_no_depth():
    """A hand brought down fast and stopped fires the lunge with no movement toward the
    camera at all, so a plain webcam can play. Sweeps, slow hands and tracker jumps do not."""
    r = Rig(); r.join()
    p = r.p
    p.mouse_hand, p.mouse_live = "right", True

    def glide(a, b, seconds):
        for i in range(1, round(seconds / DT) + 1):
            k = i * DT / seconds
            p.mouse = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
            r.step(DT)
        r.step(0.3)

    p.mouse = (214, 50); r.step(0.5); r.log.clear()
    glide((214, 50), (216, 112), 0.15)                      # the dive
    l = r.fired("LUNGE"); assert len(l) == 1 and l[0][1] == "right", r.log
    at = r.inp.pointer("right"); assert abs(at.y - 112) < 10, at.y
    r.log.clear()
    glide((216, 112), (214, 50), 0.15)                      # back up, fast
    glide((214, 50), (90, 70), 0.15)                        # a sweep sideways
    glide((90, 70), (90, 130), 1.2)                         # slowly down
    glide((90, 130), (90, 60), 0.4)
    p.mouse = (90, 150); r.step(0.3)                        # the tracker jumps
    assert not r.fired("LUNGE"), r.log
    from rbg import ui                                      # and the demonstration shows that grab
    assert not ui.SCRIPTS["lunge"][1] and ui.SCRIPTS["lunge"][2]


def test_standing_and_squatting_is_not_leaving():
    r = Rig(); r.join()
    r.p.key(pygame.K_DOWN, True); r.step(3.0)
    assert r.lock.state == ACTIVE
    r.p.key(pygame.K_DOWN, False); r.step(1.0)
    assert r.lock.state == ACTIVE


def test_lost_and_back_and_release():
    r = Rig(); r.join()
    r.p.present = False; r.step(0.3)
    assert r.lock.state == ACTIVE              # a short gap is bridged
    r.step(1.0)
    assert r.lock.state == LOST
    r.p.present = True; r.p.track_id = 7       # the tracker gave the same person a new ID
    r.step(0.3)
    assert r.lock.state == ACTIVE and r.lock.track_id == 7
    r.p.present = False; r.step(11.0)
    assert r.lock.state == IDLE


def test_lock_ignores_other_people():
    r = Rig(); r.join()
    other = Puppet(0.8, x=0.6, track_id=2)
    for _ in range(60):
        r.t += DT; r.p.step(DT); other.step(DT)
        pf = r.lock.update(BodiesFrame(r.t, [other.body(), r.p.body()]))
        assert pf is not None and pf.body.track_id == 1
    # the player leaves and only the other person remains: they must not take over
    for _ in range(90):
        r.t += DT; other.step(DT)
        pf = r.lock.update(BodiesFrame(r.t, [other.body()]))
        assert pf is None
    assert r.lock.state == LOST


def test_text_really_draws():
    """Text must put ink on the page and leave the background alone, on both
    layers and with both ways of building glyphs."""
    from rbg import font
    from rbg.render import G
    pygame.display.init(); pygame.display.set_mode((1280, 720))
    g = G(4)
    g.crt = "off"                  # exact colours are checked below
    assert g.font_mode == "alpha", g.font_mode
    back, ink = (36, 54, 79), (239, 230, 207)
    for mode in ("alpha", "key"):
        font.MODE = mode; font._cache.clear()
        g.begin(); g.lo.fill(back)
        g.text("ĶIŅĶĒZI", 10, 10, ink)
        g.text("ĶIŅĶĒZI", 10, 40, ink, scale=2, layer="hd")
        lit = sum(1 for x in range(8, 60) for y in range(8, 24) if g.lo.get_at((x, y))[:3] == ink)
        bg = sum(1 for x in range(8, 60) for y in range(8, 24) if g.lo.get_at((x, y))[:3] == back)
        assert 60 < lit < 200 and lit + bg == 52 * 16, (mode, lit, bg)
        win = pygame.display.get_surface(); g.present(win)
        lit = sum(1 for x in range(40, 400, 2) for y in range(160, 260, 2) if win.get_at((x, y))[:3] == ink)
        bg = sum(1 for x in range(40, 400, 2) for y in range(160, 260, 2) if win.get_at((x, y))[:3] == back)
        assert lit > 300 and lit + bg == 180 * 50, (mode, lit, bg)
    font.MODE = "alpha"; font._cache.clear()


def test_store():
    d = tempfile.mkdtemp()
    s = Store(d)
    adult = dict(height=1.75, shoulder_w=0.38, torso=0.52, leg=0.86, arm=0.57)
    child = dict(height=1.25, shoulder_w=0.28, torso=0.38, leg=0.60, arm=0.40)
    pa = s.create_profile("JĀNIS", adult)
    pc = s.create_profile("ANNA", child)
    m = s.match(dict(adult, height=1.76))
    assert [r["name"] for r, _ in m] == ["JĀNIS"], m
    assert s.match(dict(height=1.95, shoulder_w=0.45, torso=0.6, leg=0.98, arm=0.66)) == []
    r1 = s.add_round("g", 1, "1p", 100, pa, "JĀNIS", now=10)
    r2 = s.add_round("g", 1, "1p", 100, pc, "ANNA", now=20)
    r3 = s.add_round("g", 1, "1p", 250, None, None, now=30)          # a guest
    assert [r["name"] for r in s.board("g", 1)] == ["JĀNIS", "ANNA"]   # tie: earlier first
    assert s.record("g", 1) == 100 and s.place(r3) == 1 and s.place(r2) == 2
    s.claim_round(r3, pc, "ANNA")
    assert s.record("g", 1) == 250 and s.personal_best(pc, "g", 1) == 250
    assert s.board("g", 2) == []                                       # new rules, fresh board
    s.forget(pc)
    assert [r["name"] for r in s.board("g", 1)] == ["JĀNIS"]
    s.close()


def test_camera_maths_with_a_simulated_camera():
    """Project a puppet into a fake colour + depth picture and read it back."""
    try:
        import numpy as np
    except ImportError:
        print("     (numpy missing, skipped)")
        return
    from rbg.sources.camera import CameraSource
    from rbg.frames import JOINTS, measures
    cam = object.__new__(CameraSource)
    cam.np = np
    cam.reset_tracking()
    fx = fy = 600.0; cx, cy = 320.0, 240.0
    p = Puppet(1.0, x=0.3, z=2.5); p.mouse_hand = None
    truth = p.body()
    pts = np.zeros((17, 2), np.float32); dep = np.zeros((480, 640), np.float32)
    for i, n in enumerate(JOINTS):
        x, y, z = truth.joints[n]
        u, v = cx - x / z * fx, cy - y / z * fy          # the camera sees the player mirrored
        pts[i] = (u, v)
        dep[max(0, int(v) - 4):int(v) + 5, max(0, int(u) - 4):int(u) + 5] = z
    img = np.zeros((480, 640, 3), np.uint8); img[:] = (160, 90, 60)       # BGR
    conf = np.ones(17, np.float32)
    b = cam._body(5, pts, conf, img, dep, fx, fy, cx, cy, 0.0)
    assert b is not None and b.complete and b.track_id == 5
    from rbg.sources.camera import TRUNK
    body_z = truth.hip[2]
    for n in JOINTS:
        (x, y, z), (tx, ty, tz) = b.joints[n], truth.joints[n]
        # every point is placed at the body's one steady distance: a few cm off sideways at most
        assert abs(x - tx) < 0.035 and abs(y - ty) < 0.035, (n, b.joints[n], truth.joints[n])
        if n in TRUNK:                  # head and trunk sit at the body's distance
            assert abs(z - body_z) < 0.03, (n, z, body_z)
        else:                           # limbs keep their own depth, for reaching
            assert abs(z - tz) < 0.02, (n, b.joints[n], truth.joints[n])
    assert b.joints["r_wrist"][0] > b.joints["l_wrist"][0]      # the player's right is +x
    assert b.color == (60, 90, 160)
    m, mt = measures(b), measures(truth)
    assert all(abs(m[k] - mt[k]) < 0.03 for k in m), (m, mt)
    # no depth (webcam): distance from torso size, still about right
    cam.reset_tracking()
    b2 = cam._body(5, pts, conf, img, None, fx, fy, cx, cy, 0.0)
    assert abs(b2.hip[2] - 2.5) < 0.2, b2.hip
    # a wrist that landed on someone far behind is pulled back to the body
    cam.reset_tracking()
    u, v = pts[JOINTS.index("r_wrist")]
    dep[int(v) - 4:int(v) + 5, int(u) - 4:int(u) + 5] = 4.2
    b3 = cam._body(5, pts, conf, img, dep, fx, fy, cx, cy, 0.0)
    assert abs(b3.joints["r_wrist"][2] - 2.5) < 0.1, b3.joints["r_wrist"]


def _fake_rs(how):
    """Children started from here import the fake pyrealsense2."""
    fake = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_rs")
    os.environ["PYTHONPATH"] = fake
    os.environ["FAKE_RS"] = how


def test_camera_keeps_the_body_shape_when_the_model_mixes_up_sides():
    """Seen on a real D435 session: for a few frames the pose model slides both
    shoulders and hips onto the middle of the body, so the figure seemed to turn.
    Also: a missed nose must not make the body incomplete, and without tracker IDs
    a person keeps one number."""
    try:
        import numpy as np
    except ImportError:
        print("     (numpy missing, skipped)")
        return
    from rbg.sources.camera import CameraSource
    from rbg.frames import JOINTS
    cam = object.__new__(CameraSource)
    cam.np = np
    cam.reset_tracking()
    fx = fy = 600.0; cx, cy = 320.0, 240.0
    p = Puppet(1.0, x=0.0, z=2.5); p.mouse_hand = None
    truth = p.body()
    pts = np.array([[cx - truth.joints[n][0] / truth.joints[n][2] * fx,
                     cy - truth.joints[n][1] / truth.joints[n][2] * fy] for n in JOINTS], np.float32)
    dep = np.full((480, 640), 2.5, np.float32)
    img = np.zeros((480, 640, 3), np.uint8)
    conf = np.ones(17, np.float32)
    t = 0.0
    for _ in range(10):
        b = cam._body(3, pts, conf, img, dep, fx, fy, cx, cy, t); t += 0.04
    width = b.joints["r_shoulder"][0] - b.joints["l_shoulder"][0]
    squeezed = pts.copy()
    for a, c in (("l_shoulder", "r_shoulder"), ("l_hip", "r_hip"), ("l_wrist", "r_wrist")):
        ia, ic = JOINTS.index(a), JOINTS.index(c)
        m = (pts[ia] + pts[ic]) / 2
        squeezed[ia] = m + (pts[ia] - m) * 0.1
        squeezed[ic] = m + (pts[ic] - m) * 0.1
    for _ in range(5):
        b = cam._body(3, squeezed, conf, img, dep, fx, fy, cx, cy, t); t += 0.04
        w = b.joints["r_shoulder"][0] - b.joints["l_shoulder"][0]
        assert w > 0.8 * width, (w, width)
    # a missed nose is put back above the shoulders, so the body is still whole
    no_nose = conf.copy(); no_nose[0] = 0.0
    no_nose[1:5] = 0.0
    cam.reset_tracking()
    b = cam._body(3, pts, no_nose, img, dep, fx, fy, cx, cy, 10.0)
    assert b.complete and b.joints["nose"][1] > b.joints["l_shoulder"][1]
    # a small room: no feet in the picture. Ankles go below the knees; no knees, no body
    cam.reset_tracking()
    no_feet = conf.copy()
    no_feet[JOINTS.index("l_ankle")] = no_feet[JOINTS.index("r_ankle")] = 0.0
    b = cam._body(4, pts, no_feet, img, dep, fx, fy, cx, cy, 30.0)
    assert b.complete
    for s_ in "lr":
        assert b.joints[s_ + "_ankle"][1] < b.joints[s_ + "_knee"][1] - 0.2, b.joints
    no_knees = no_feet.copy()
    no_knees[JOINTS.index("l_knee")] = no_knees[JOINTS.index("r_knee")] = 0.0
    cam.reset_tracking()
    b = cam._body(4, pts, no_knees, img, dep, fx, fy, cx, cy, 40.0)
    assert not b.complete
    # no tracker IDs: one person keeps one number, a second person gets another
    a = cam._own_ids([pts], 20.0, 640)
    b2 = cam._own_ids([pts + 3.0], 20.04, 640)
    two = cam._own_ids([pts + 3.0, pts + 300.0], 20.08, 640)
    assert a == b2 and two[0] == a[0] and two[1] != a[0], (a, b2, two)


def test_realsense_check_survives_a_crash():
    """The RealSense is first started in child processes, so a crash inside the
    library becomes a message with the way out, not a dead program. If one way
    of starting crashes the next is tried."""
    from rbg.sources import camera, rsdiag
    keep = {k: os.environ.get(k) for k in ("PYTHONPATH", "FAKE_RS")}
    was = camera.MAC
    try:
        _fake_rs("ok")
        assert camera.probe_realsense() == (camera.MODES[0], None)
        # colour kills the library: the infrared start-up is found instead
        _fake_rs("colour-crash")
        mode, msg = camera.probe_realsense()
        assert mode == ("infrared", 640, 480, 30) and msg is None, (mode, msg)
        # pictures arrive but stopping crashes: still usable
        _fake_rs("stop-crash")
        assert camera.probe_realsense()[0] == camera.MODES[0]
        _fake_rs("crash")
        mode, msg = camera.probe_realsense()
        assert mode is None and "crashed" in msg and "signal 11" in msg, msg
        assert "calling pipeline.start" in msg and "--realsense-report" in msg, msg
        camera.MAC = True
        mode, msg = camera.probe_realsense()
        if os.geteuid() != 0:
            assert "sudo" in msg and "--input webcam" in msg, msg
        camera.MAC = was
        _fake_rs("none")
        mode, msg = camera.probe_realsense()
        assert mode is None and "no RealSense camera found" in msg, msg
        res = rsdiag.run_child("import time; time.sleep(5)", timeout=1)
        assert res["status"] == "timeout"
        res = rsdiag.run_child("say('before'); raise RuntimeError('failed to set power state')")
        assert res["status"] == "error" and "failed to set power state" in rsdiag.describe(res)
    finally:
        camera.MAC = was
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_realsense_report_names_the_failing_step():
    """The step by step report: which call was reached, which start-ups work."""
    from rbg.sources import rsdiag
    keep = {k: os.environ.get(k) for k in ("PYTHONPATH", "FAKE_RS")}
    out = os.path.join(tempfile.mkdtemp(), "report.txt")
    said = []
    try:
        _fake_rs("colour-crash")
        code = rsdiag.report(out, echo=said.append)
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    text = open(out, encoding="utf-8").read()
    assert code == 0, text
    assert "usb_type_descriptor = 3.2" in text, text
    assert "CRASH (signal 11) after: calling pipeline.start" in text, text
    assert "The engine can use: infrared + depth 640x480 30/s" in text, text
    assert "fake library log" in text, text
    # a macOS crash report is boiled down to the crashed thread
    ips = os.path.join(tempfile.mkdtemp(), "Python-1.ips")
    body = {"exception": {"type": "EXC_BAD_ACCESS", "signal": "SIGSEGV"},
            "usedImages": [{"name": "librealsense2.dylib"}, {"name": "libusb-1.0.dylib"}],
            "threads": [{"frames": [{"imageIndex": 1, "symbol": "other"}]},
                        {"triggered": True, "frames": [
                            {"imageIndex": 1, "symbol": "libusb_claim_interface"},
                            {"imageIndex": 0, "imageOffset": 4096}]}]}
    with open(ips, "w") as f:
        f.write('{"app_name":"Python"}\n' + json.dumps(body))
    got = rsdiag.read_crash_report(ips)
    assert got[0].startswith("exception: EXC_BAD_ACCESS SIGSEGV"), got
    assert "libusb-1.0.dylib  libusb_claim_interface" in got[1] and "0x1000" in got[2], got


def test_webcam_that_will_not_open_says_what_to_do():
    """The message names the real reason: no such camera (with the list, and a word on
    a RealSense that macOS sees on USB but does not offer as a camera), camera
    permission, or a camera that gives no pictures. Cameras can be picked by name."""
    from rbg.sources import camera, cameras

    class Cap:
        def __init__(self, i): pass
        def isOpened(self): return False
        def release(self): pass
        def set(self, *a): pass

    def attempt(choice, cams, perm, usb=""):
        src = object.__new__(camera.CameraSource)
        src.cv2 = types.SimpleNamespace(VideoCapture=Cap, CAP_PROP_BUFFERSIZE=38)
        src.camera = choice
        saved = (camera.MAC, cameras.mac_cameras, cameras.mac_permission, cameras.realsense_on_usb,
                 cameras.open_mac)
        try:
            camera.MAC = True
            cameras.open_mac = lambda n, cv2: Cap(n)
            cameras.mac_cameras = lambda: cams
            cameras.mac_permission = lambda: perm
            cameras.realsense_on_usb = lambda: usb
            src._open_webcam()
            raise AssertionError("should have stopped")
        except camera.CameraError as e:
            return str(e)
        finally:
            (camera.MAC, cameras.mac_cameras, cameras.mac_permission, cameras.realsense_on_usb,
             cameras.open_mac) = saved

    one = [(0, "FaceTime HD Camera", "Built-in")]
    msg = attempt("1", one, "allowed", usb="Intel(R) RealSense(TM) Depth Camera 435")
    assert "there is no camera 1" in msg and "FaceTime HD Camera" in msg, msg
    assert "does not offer it as a camera" in msg, msg
    assert "Privacy" not in msg, msg
    msg = attempt("0", one, "denied")
    assert "Privacy & Security > Camera" in msg and "FaceTime" in msg, msg
    msg = attempt("0", one, "allowed")
    assert "gave no pictures" in msg, msg
    two = one + [(1, "Intel(R) RealSense(TM) Depth Camera 435 with RGB Module RGB", "")]
    assert cameras.resolve("realsense", two) == 1
    assert cameras.resolve("2", two) == 2
    msg = attempt("logitech", two, "allowed")
    assert "no camera called" in msg and "RealSense" in msg, msg


def make_app(direct=None, data=None):
    import run
    argv = ["--mute", "--data", data or tempfile.mkdtemp(), "--games", os.path.join(ROOT, "games"),
            "--seed", "1"]
    if direct:
        argv += ["--game", direct]
    args = run.parse(argv)
    from rbg.app import App
    app = App(args, KeyboardSource())
    if not direct:                       # the example game is hidden from the menu; test with it anyway
        from rbg.loader import GameSpec
        spec = GameSpec(os.path.join(ROOT, "games", "paraugs")); spec.load()
        app.specs = [spec]
    return app


def key(k, down=True, uni=""):
    return pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP, key=k, unicode=uni)


def run_app(app, seconds, events=()):
    events = list(events)
    for i in range(round(seconds * 60)):
        app.step(1 / 60, events if i == 0 else ())


def test_framing_hint_when_the_feet_are_out_of_the_picture():
    """A laptop camera at arm's length sees no feet, so nobody can join. The attract
    screen says what to do instead of just waiting."""
    import run
    from rbg.app import App, T
    from rbg.frames import Body, BodiesFrame

    class FakeCam(KeyboardSource):
        name = "camera"

        def poll(self, now):
            return []

    pygame.mouse.get_focused = lambda: False
    args = run.parse(["--mute", "--data", tempfile.mkdtemp(), "--games", os.path.join(ROOT, "games")])
    app = App(args, FakeCam())
    full = Puppet(1.0, x=0.0, z=2.5); full.mouse_hand = None
    b = full.body()
    top = Body(1, {k: v for k, v in b.joints.items() if "ankle" not in k and "knee" not in k})
    app.last_bodies = BodiesFrame(0.0, [top])
    run_app(app, 1.0)
    assert app.framing_hint() == T["see_feet"], app.framing_hint()
    near = Body(1, {k: (x, y, 0.9) for k, (x, y, z) in b.joints.items()})
    app.last_bodies = BodiesFrame(0.0, [near])
    run_app(app, 1.0)
    assert app.framing_hint() == T["too_near"], app.framing_hint()
    app.last_bodies = BodiesFrame(0.0, [b])
    run_app(app, 1.0)
    assert app.framing_hint() is None
    app.close()


def test_camera_debugging_view():
    """F2 shows what the camera sees. It opens by itself when the camera failed,
    and the window still comes up to say why."""
    import run
    from rbg.app import App
    from rbg import font

    class FakeCam(KeyboardSource):
        name = "camera"
        info = None

        def debug_info(self):
            return self.info

    def app_with(info, *extra):
        src = FakeCam(); src.info = info
        args = run.parse(["--mute", "--data", tempfile.mkdtemp(), "--games",
                          os.path.join(ROOT, "games"), *extra])
        return App(args, src), src

    pygame.mouse.get_focused = lambda: False
    for v in App.CAM_T.values():
        assert not font.unsupported(v), v
    # a camera that failed to open
    err = ("the RealSense library crashed while opening the camera (signal 11).\n"
           "  macOS only lets librealsense reach the camera as administrator.")
    app, src = app_with({"kind": "realsense", "error": err, "fps": 0.0})
    assert app.camview
    run_app(app, 0.2)
    app.close()
    # a working camera: colour, depth, two people, one of them joining
    w, h = 320, 240
    colour = bytes([40, 90, 140]) * (w * h)
    depth = bytes([200, 60, 20]) * (w * h)
    dets = [(1, {"nose": (0.5, 0.2), "l_shoulder": (0.55, 0.35), "r_shoulder": (0.45, 0.35),
                 "l_hip": (0.54, 0.6), "r_hip": (0.46, 0.6)}),
            (2, {"nose": (0.8, 0.3), "l_shoulder": (0.84, 0.42), "r_shoulder": (0.76, 0.42)})]
    app, src = app_with({"kind": "realsense", "stream": "640x480 30/s", "device": "mps",
                         "fps": 24.6, "error": None, "image": (colour, (w, h)),
                         "depth": (depth, (w, h)), "dets": dets})
    assert not app.camview
    run_app(app, 0.3, [key(pygame.K_F2)])
    assert app.camview and src.want_preview
    k = app.g.scale
    assert app.g.hd.get_at((40 * k, 60 * k))[:3] == (40, 90, 140)        # the colour picture
    assert app.g.hd.get_at((200 * k, 60 * k))[:3] == (200, 60, 20)       # the depth picture
    run_app(app, 2.0, [key(pygame.K_u)])
    out = os.environ.get("RBG_SHOTS")
    if out:
        pygame.image.save(app.window, os.path.join(out, "camview.png"))
    run_app(app, 0.2, [key(pygame.K_F2)])
    assert not app.camview and not src.want_preview
    app.close()
    # the keyboard stand-in has no pictures but the view still works
    app, src = app_with(None, "--debug")
    assert app.camview
    run_app(app, 0.5)
    app.close()


def test_camera_source_end_to_end_with_a_fake_camera():
    """The real CameraSource class, with OpenCV's camera and the pose model
    replaced by fakes: open on the main thread, frames out, pictures for the
    debugging view, and a clean message when the camera will not open."""
    try:
        import numpy as np, cv2
    except ImportError:
        print("     (numpy or opencv missing, skipped)")
        return
    import threading, time
    from rbg.sources import camera
    from rbg.frames import JOINTS
    fx = 0.73 * 640
    p = Puppet(1.0, x=0.0, z=2.5); p.mouse_hand = None
    truth = p.body()
    pts = np.array([[320 - truth.joints[n][0] / truth.joints[n][2] * fx,
                     240 - truth.joints[n][1] / truth.joints[n][2] * fx] for n in JOINTS], np.float32)
    opened_on = []

    class T:                                    # the little bit of a torch tensor that is used
        def __init__(self, a): self.a = np.asarray(a)
        def cpu(self): return self
        def numpy(self): return self.a
        def int(self): return T(self.a.astype(int))
        def tolist(self): return self.a.tolist()
        def __len__(self): return len(self.a)

    class Res:
        keypoints = types.SimpleNamespace(xy=T([pts]), conf=T(np.ones((1, 17), np.float32)))
        boxes = types.SimpleNamespace(id=T([4]))

    class Model:
        def __init__(self, name): pass
        def predict(self, img, **kw): return [Res()]
        def track(self, img, **kw): return [Res()]

    class Cap:
        works = True
        def __init__(self, i): opened_on.append(threading.current_thread() is threading.main_thread())
        def isOpened(self): return self.works
        def read(self): time.sleep(0.01); return True, np.full((480, 640, 3), 90, np.uint8)
        def get(self, prop): return 640 if prop == cv2.CAP_PROP_FRAME_WIDTH else 480
        def release(self): pass

    real_cap, had = cv2.VideoCapture, sys.modules.get("ultralytics")
    cv2.VideoCapture = Cap
    sys.modules["ultralytics"] = types.SimpleNamespace(YOLO=Model)
    try:
        src = camera.CameraSource(depth=False, device="cpu")
        assert src.error is None and opened_on == [True], (src.error, opened_on)
        src.want_preview = True
        frames, end = [], time.time() + 5
        while time.time() < end and (len(frames) < 5 or src.preview is None):
            frames += src.poll(0); time.sleep(0.02)
        assert len(frames) >= 5
        b = frames[-1].bodies[0]
        assert b.track_id == 4 and b.complete and abs(b.hip[2] - 2.5) < 0.3, b.hip
        info = src.debug_info()
        assert info["kind"] == "webcam" and info["stream"] == "640x480" and info["fps"] > 1
        assert len(info["image"][0]) == 320 * 240 * 3 and info["depth"] is None
        assert info["dets"][0][0] == 4 and len(info["dets"][0][1]) == 17
        src.close()
        # depth picture for the view
        dep = np.full((480, 640), 2.5, np.float32); dep[:50] = 0
        pv = src._make_preview(np.zeros((480, 640, 3), np.uint8), dep, Res())
        assert len(pv["depth"][0]) == 320 * 240 * 3 and pv["depth"][0][:3] == bytes(3)
        # a camera that will not open: no crash, no exit, an error for the view
        Cap.works = False
        src = camera.CameraSource(depth=False, device="cpu")
        assert src.error and "cannot open camera 0" in src.error
        assert src.poll(0) == [] and src.debug_info()["error"] == src.error
        src.close()
    finally:
        cv2.VideoCapture = real_cap
        if had is None:
            sys.modules.pop("ultralytics", None)
        else:
            sys.modules["ultralytics"] = had


def test_direct_game_round():
    app = make_app("paraugs")
    pygame.mouse.get_focused = lambda: False
    run_app(app, 1.0)
    assert app.state == "play", app.state
    for _ in range(40):                       # answer every call
        call = app.game.call
        if app.game.wait <= 0:
            if call == "LEC":
                run_app(app, 0.1, [key(pygame.K_SPACE)]); run_app(app, 0.1, [key(pygame.K_SPACE, False)])
            else:
                run_app(app, 0.5, [key(pygame.K_DOWN)]); run_app(app, 0.4, [key(pygame.K_DOWN, False)])
        run_app(app, 0.5)
        if app.state != "play":
            break
    assert app.state == "result", app.state
    assert app.sv["res"].score > 50, app.sv["res"]
    rows = app.store.db.execute("SELECT * FROM rounds").fetchall()
    assert len(rows) == 1 and rows[0]["name"] is None and rows[0]["score"] == app.sv["res"].score
    return app


def test_mouse_hand_in_a_direct_game():
    """With --game the lock is automatic: the pointer must sit under the mouse and
    every click must lunge, wherever the mouse was when the round began."""
    app = make_app("paraugs")
    pygame.mouse.get_focused = lambda: False
    pup = app.source.puppet
    pup.mouse = (70, 113)
    run_app(app, 1.5)
    assert abs(app.lock.base.arm - 0.57) < 0.01, app.lock.base.arm
    from rbg.inputs import PlayerInput, build_actions
    inp = PlayerInput(build_actions({"actions": {"TVER": {"move": "lunge"}}}))
    n = 0
    for mouse in ((70, 113), (250, 40), (160, 150), (20, 20)):
        pup.mouse = mouse
        for i in range(60 * 3):
            ev = [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(0, 0))] if i % 60 == 30 else []
            app.step(1 / 60, ev)
            inp.tick(1 / 60, app.frames)
            n += len(inp.events)
        for _ in range(12):             # the arm comes back out after a lunge
            app.step(1 / 60)
            inp.tick(1 / 60, app.frames)
        p = inp.pointer("right")
        assert abs(p.x - mouse[0]) < 2 and abs(p.y - mouse[1]) < 2, (mouse, p.x, p.y)
    assert n == 12, n
    app.close()


def test_full_shell_flow():
    data = tempfile.mkdtemp()
    app = make_app(None, data)
    pygame.mouse.get_focused = lambda: False
    pup = app.source.puppet
    pup.mouse_hand = None
    run_app(app, 1.0)
    assert app.state == "attract"
    run_app(app, 2.2, [key(pygame.K_u)])
    run_app(app, 0.2, [key(pygame.K_u, False)])
    assert app.state == "hello" and app.player.guest, app.state
    run_app(app, 2.0)
    assert app.state == "menu"
    # point at the first cover and hold
    idx = [s.id for s in app.specs].index("paraugs")
    tile = app.dwell.tiles[idx]
    pup.mouse_hand = "right"; pup.mouse = tile.rect.center
    run_app(app, 2.5)
    assert app.state == "practice", app.state
    run_app(app, 0.2, [key(pygame.K_SPACE)]); run_app(app, 0.8, [key(pygame.K_SPACE, False)])
    assert app.sv["i"] == 0 and app.sv["reps"] == 1, app.sv          # each move twice
    run_app(app, 0.2, [key(pygame.K_SPACE)]); run_app(app, 1.5, [key(pygame.K_SPACE, False)])
    assert app.sv["i"] == 1, app.sv
    run_app(app, 0.6, [key(pygame.K_DOWN)]); run_app(app, 0.6, [key(pygame.K_DOWN, False)])
    run_app(app, 0.6, [key(pygame.K_DOWN)]); run_app(app, 1.5, [key(pygame.K_DOWN, False)])
    assert app.state == "play", app.state
    # leave mid-round: pause, then come back
    run_app(app, 0.1, [key(pygame.K_p)]); run_app(app, 1.5)
    left = app.game.left
    run_app(app, 1.0)
    assert app.game.left == left, "the round must freeze while the player is lost"
    run_app(app, 0.1, [key(pygame.K_p)]); run_app(app, 0.5)
    assert app.game.left < left
    run_app(app, 0.2, [key(pygame.K_SPACE)]); run_app(app, 0.2, [key(pygame.K_SPACE, False)])
    run_app(app, 31)
    assert app.state == "result", app.state
    for _ in range(60):                  # the round's last frame and its best moment come first
        if not app.opening:
            break
        run_app(app, 0.1)
    assert not app.opening
    # take a name: point at the tile, then type it
    t = next(t for t in app.dwell.tiles if t.id == "name")
    pup.mouse = t.rect.center
    run_app(app, 3.0)
    assert app.state == "name", app.state
    pup.mouse = (5, 5)
    run_app(app, 0.2, [key(pygame.K_z, uni="ž"), key(pygame.K_a, uni="a"), key(pygame.K_n, uni="n")])
    t = next(t for t in app.dwell.tiles if t.id == ("ch", "E"))
    pup.mouse = t.rect.center
    run_app(app, 1.6)
    assert app.sv["name"] == "ŽANE", app.sv["name"]
    pup.mouse = (5, 5)
    run_app(app, 0.2, [key(pygame.K_RETURN)])
    assert app.state == "result" and app.player.name == "ŽANE" and not app.player.guest
    assert [r["name"] for r in app.store.board("paraugs", 1)] == ["ŽANE"]
    # walk away, come back: recognised by body
    t = next(t for t in app.dwell.tiles if t.id == "quit")
    pup.mouse = t.rect.center
    run_app(app, 3.0)
    assert app.state == "attract" and app.player is None, app.state
    pup.mouse_hand = None
    run_app(app, 2.2, [key(pygame.K_u)])
    run_app(app, 0.2, [key(pygame.K_u, False)])
    assert app.state == "hello" and app.sv["name"] == "ŽANE", (app.state, app.sv)
    run_app(app, 4.0)
    assert app.state == "menu" and app.player.name == "ŽANE"
    app.close()


def test_move_demos_and_join_hints():
    """Every library move has a looping demonstration that really moves, the
    practice screen shows it next to the player, and people in view are told
    how to join."""
    from rbg import ui
    from rbg.app import T as T_
    missing = [k for k in LIBRARY if k not in ui.SCRIPTS]
    assert not missing, f"no demo for {missing}"
    for kind in ui.SCRIPTS:
        d = ui.Demo(kind)
        first = dict(d.body().joints)
        moved = 0.0
        for _ in range(round(d.period * 30)):
            d.step(1 / 30)
            j = d.body().joints
            moved = max(moved, max(abs(j[n][1] - first[n][1]) + abs(j[n][0] - first[n][0])
                                   + abs(j[n][2] - first[n][2]) for n in first))
        assert moved > 0.1, (kind, moved)
    pygame.mouse.get_focused = lambda: False
    app = make_app()
    app.source.puppet.mouse_hand = None
    app.source.puppet.z = 4.5                       # too far back to join
    run_app(app, 0.5)
    said = []
    real = ui.callout
    ui.callout = lambda g, x, y, text, *a, **k: said.append(text)
    try:
        run_app(app, 0.5)
        assert app.state == "attract" and T_["closer"] in said, said
        said.clear()
        app.source.puppet.z = 2.5
        run_app(app, 0.5)
        assert T_["raise"] in said, said
    finally:
        ui.callout = real
    app.close()


def test_join_never_asks_for_feet():
    """R's room is too small to show feet (the camera fills ankles in below the knees),
    so no shell text asks for legs, feet or the whole body."""
    from rbg.app import T as T_
    assert "CEĻ" in T_["see_feet"]
    for k, v in T_.items():
        assert not any(w in v for w in ("KĀJ", "PĒD", "VISU ĶERMENI")), (k, v)


def test_long_prompts_wrap_instead_of_shrinking():
    """A long move prompt breaks into two big lines (at a colon if it has one)."""
    from rbg import font
    from rbg.app import wrap_prompt
    assert wrap_prompt("LEC!") == ["LEC!"]
    assert wrap_prompt("SASIT PLAUKSTAS: PĪLES SASTINGST!") == ["SASIT PLAUKSTAS:", "PĪLES SASTINGST!"]
    for line in wrap_prompt("CEL ROKU UN ĀTRI GRĀB LEJĀ!"):
        assert font.text_width(line, 2) <= 312, line


def test_second_player_is_invited():
    """With one player in the menu, a second person in view is asked to join,
    and gets a ring in the second player's colour while holding the pose."""
    from rbg import ui
    from rbg.app import T as T_
    pygame.mouse.get_focused = lambda: False
    app = make_app()
    app.source.puppet.mouse_hand = None
    run_app(app, 1.0)
    run_app(app, 2.2, [key(pygame.K_u)]); run_app(app, 0.2, [key(pygame.K_u, False)]); run_app(app, 4.0)
    assert app.state == "menu", app.state
    said = []
    real = ui.callout
    ui.callout = lambda g, x, y, text, *a, **k: said.append(text)
    try:
        run_app(app, 0.3, [key(pygame.K_o)]); run_app(app, 0.3, [key(pygame.K_i)])
        run_app(app, 4.0)
        assert T_["join2p"] in said, said
        said.clear()
        run_app(app, 0.8, [key(pygame.K_l)])
        assert app.lock2.state == "enrolling" and T_["hold_on"] in said, (app.lock2.state, said)
    finally:
        ui.callout = real
    app.close()


def test_dwell_survives_a_trembling_hand():
    """A hand that wobbles over a tile's edge or drops out for a moment still picks it."""
    from rbg.app import Dwell, Tile
    import types as _t
    d = Dwell([Tile("a", (100, 100, 40, 20)), Tile("b", (150, 100, 40, 20))], hold=1.0, delay=0.0)
    picked, t = None, 0.0
    for i in range(200):
        t += 1 / 60
        x = 138 + (5 if i % 7 < 3 else 0)               # wobbles 3 units past a's right edge
        ptr = None if i % 20 == 10 else _t.SimpleNamespace(x=x, y=110)   # and drops out now and then
        got = d.update(1 / 60, ptr)
        if got:
            picked = got
            break
    assert picked == "a" and t < 1.4, (picked, t)
    d = Dwell([Tile("a", (100, 100, 40, 20)), Tile("b", (150, 100, 40, 20))], hold=1.0, delay=0.0)
    for _ in range(30):
        d.update(1 / 60, _t.SimpleNamespace(x=120, y=110))
    d.update(1 / 60, _t.SimpleNamespace(x=170, y=110))       # straight onto another tile: it switches
    assert d.hover == "b" and d.progress < 0.1


def test_coach_shows_the_moves_after_misses():
    """Three misses in a row bring a small demonstration up in the corner for a few seconds."""
    pygame.mouse.get_focused = lambda: False
    app = make_app("paraugs")
    run_app(app, 1.0)
    assert app.state == "play"
    assert app.sv.get("coach_t", 0) <= 0
    for _ in range(3):
        app.flow.miss()
    run_app(app, 0.5)
    assert app.sv["coach_t"] > 0, app.sv
    run_app(app, 5.0)
    assert app.sv["coach_t"] <= 0
    app.close()


def test_see_through_people():
    """Everyone in view is drawn as a see-through figure over the menu screens:
    the player amber, a bystander grey. Not in a game unless asked for."""
    import copy
    from rbg.palette import pal
    pygame.mouse.get_focused = lambda: False

    def tinted(app, col):
        """Pixels of the hd layer that are this colour at the ghost's alpha."""
        hd, n = app.g.hd, 0
        for x in range(0, hd.get_width(), 2):
            for y in range(0, hd.get_height(), 2):
                c = hd.get_at((x, y))
                if tuple(c)[:3] == tuple(col)[:3] and c.a == app.GHOST_ALPHA:
                    n += 1
        return n

    app = make_app()
    run_app(app, 0.3)
    assert app.state == "attract" and tinted(app, pal.concrete) > 50      # seen before joining
    run_app(app, 0.1, [key(pygame.K_u)])
    run_app(app, 3.0)
    run_app(app, 0.1, [key(pygame.K_u, down=False)])
    run_app(app, 3.0)
    assert app.lock.state == ACTIVE and app.state not in ("attract", "wait"), app.state
    assert tinted(app, pal.amber) > 50
    # a bystander next to the player stays grey, and the player is drawn on top
    real_poll = app.source.poll

    def poll(now):
        out = real_poll(now)
        for bf in out:
            for b in list(bf.bodies):
                other = copy.deepcopy(b)
                other.track_id = b.track_id + 77
                other.joints = {n: (x + 0.8, y, z + 0.6) for n, (x, y, z) in b.joints.items()}
                bf.bodies.append(other)
        return out

    app.source.poll = poll
    run_app(app, 0.2)
    assert tinted(app, pal.amber) > 50 and tinted(app, pal.concrete) > 50
    s, p = app.ghost_points(app.last_bodies.bodies[0])
    assert p["r_wrist"][0] > p["l_wrist"][0] or abs(p["r_wrist"][0] - p["l_wrist"][0]) < 6   # mirror
    run_app(app, 0.1, [key(pygame.K_F3), key(pygame.K_F3)])               # menu -> always -> off
    assert app.ghosts == "off" and tinted(app, pal.amber) == 0
    app.close()
    # straight into a game: no figures over the play field by default
    app = make_app(direct="paraugs")
    run_app(app, 4.0)
    assert app.state == "play", app.state
    assert tinted(app, pal.amber) == 0
    app.close()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print("ok  ", t.__name__)
        except Exception:
            failed += 1
            import traceback
            print("FAIL", t.__name__)
            traceback.print_exc()
    sys.exit(1 if failed else 0)

