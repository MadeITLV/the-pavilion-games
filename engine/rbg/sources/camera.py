"""Camera input: pose tracking on the colour picture, depth per joint.

--input realsense   RealSense colour + depth through pyrealsense2
--input webcam      any camera OpenCV can open (the D435's colour camera too);
                    distance is then estimated from body size, so moves toward
                    the camera (lunge) are weak in this mode

World coordinates out: metres, x toward the player's right, y up, z away from
the camera. Mount the camera level, at about chest height.

The camera is opened on the main thread, before the game window exists: macOS
only shows its camera permission prompt from there. RealSense is first started
in throwaway child processes (see rsdiag.py), because librealsense on macOS can
crash the whole program instead of raising an error. The first start-up that
delivers pictures is the one the engine then uses.
"""
import collections
import math
import os
import subprocess
import sys
import threading
import time
from . import Source
from ..frames import Body, BodiesFrame, JOINTS

MIN_CONF = 0.35
TORSO_M = 0.50                 # assumed shoulder-to-hip length when there is no depth
HOLD_S = 0.25                  # a joint the pose model loses for this long keeps its last place
# Head and trunk points all sit at the body's distance. Their own depth readings land on
# the body's edge or the wall behind and only add noise (the figure seemed to turn).
TRUNK = ("nose", "l_eye", "r_eye", "l_ear", "r_ear", "l_shoulder", "r_shoulder", "l_hip", "r_hip")
REACH = (-0.9, 0.4)            # a limb may be this far in front of / behind the torso (m)
# --model auto: the biggest pose model that keeps up with the camera. The bigger ones place
# the joints far more steadily (the small one's points jitter by several pixels).
# These are Ultralytics YOLO26 pose models (medium, small, nano), tried in this order: the
# first that runs within POSE_BUDGET is kept, and if none does, the fastest one measured.
# On a Mac each runs as Core ML on the neural engine, with the nano one on PyTorch as the
# last resort; elsewhere on PyTorch (cuda, else cpu). Ultralytics downloads the weights
# into the models folder on first use. --model <name> skips all this and uses that model.
AUTO_MODELS = ("yolo26m-pose.pt", "yolo26s-pose.pt", "yolo26n-pose.pt")
POSE_BUDGET = 0.040            # seconds a picture: 25 a second still feels live
STATS_EVERY = 10.0             # seconds between timing lines in the terminal
PAIRS = (("l_eye", "r_eye"), ("l_ear", "r_ear"), ("l_shoulder", "r_shoulder"),
         ("l_elbow", "r_elbow"), ("l_wrist", "r_wrist"), ("l_hip", "r_hip"),
         ("l_knee", "r_knee"), ("l_ankle", "r_ankle"))
# The pose model sometimes loses track of which side is which for a few frames (hands up,
# arms crossing): both shoulders and both hips slide onto the middle of the body and the
# figure seems to turn. A body cannot get half as wide in one frame, so such frames keep
# the last good shape, moved along with the body. A real turn lasts and is then accepted.
SQUEEZE = 0.5                  # narrower than this share of the usual width: confused
SUDDEN = 0.7                   # or this much narrower than one frame before
BACK = 0.85                    # confusion ends at this share of the width before it
SQUEEZE_MAX_S = 0.8            # after this long it is a real turn


class OneEuro:
    """Steady when the value is still, quick when it moves."""

    def __init__(self, min_cutoff=1.0, beta=1.5, d_cutoff=1.0):
        self.mc, self.beta, self.dc = min_cutoff, beta, d_cutoff
        self.x = self.dx = self.t = None

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x, t):
        if self.x is None or t - self.t > 0.5:
            self.x, self.dx, self.t = x, 0.0, t
            return x
        dt = max(1e-3, t - self.t)
        dx = (x - self.x) / dt
        a = self._alpha(self.dc, dt)
        self.dx += (dx - self.dx) * a
        a = self._alpha(self.mc + self.beta * abs(self.dx), dt)
        self.x += (x - self.x) * a
        self.t = t
        return self.x


MAC = sys.platform == "darwin"
# Ways to start the RealSense, tried in order: (picture, width, height, frames a second).
# "infrared" reads the left infrared picture for the pose model instead of the colour one.
# It comes from the depth sensor itself, so it still works when macOS keeps the colour
# sensor to itself, and it already lines up with the depth picture.
MODES = (("color", 640, 480, 30), ("infrared", 640, 480, 30),
         ("color", 424, 240, 15), ("infrared", 424, 240, 15))


def _say(msg):
    print("camera:", msg, file=sys.stderr, flush=True)


def _need(module, hint):
    try:
        return __import__(module)
    except ImportError:
        raise SystemExit(f"camera input needs the '{module}' package: {hint}") from None


def _python():
    """This Python as typed in a terminal, short when it is the project's .venv."""
    exe = sys.executable
    try:
        rel = os.path.relpath(exe)
        if not rel.startswith(".."):
            return rel
    except ValueError:
        pass
    return f'"{exe}"'


def _sudo_hint():
    return ("  macOS only lets librealsense reach the camera as administrator. Run:\n"
            f"    sudo {_python()} engine/run.py --input realsense\n"
            "  or use the D435 as a plain camera, without depth:\n"
            f"    {_python()} engine/run.py --input webcam")


def _report_hint():
    sudo = "sudo " if MAC else ""
    return ("  For a step by step report of where it fails, run this and send the output:\n"
            f"    {sudo}{_python()} engine/run.py --realsense-report\n"
            "  Until then the D435 works as a plain camera, without depth:\n"
            f"    {_python()} engine/run.py --input webcam")


def probe_realsense(modes=MODES, timeout=30):
    """Start the RealSense in a child process, one way after another. Returns
    (mode, None) for the first way that delivers pictures, else (None, message).
    A crash in there cannot take us down."""
    from . import rsdiag
    mode, results = rsdiag.first_working_mode(modes, timeout=timeout, say=_say)
    if mode is not None:
        return mode, None
    root = hasattr(os, "geteuid") and os.geteuid() == 0
    last = results[-1][1]
    if last["status"] == "none":
        return None, "no RealSense camera found. Check the cable (USB 3), or use --input webcam."
    if last["status"] == "timeout":
        msg = ("the RealSense did not answer within %d seconds. Unplug it, plug it back in "
               "(a USB 3 port and cable), and try again." % timeout)
    elif all(r["status"] == "crash" for _, r in results):
        where = (last["out"] or ["loading the library"])[-1].strip()
        msg = (f"the RealSense library crashed while opening the camera (signal {last['signal']}), "
               f"in every start-up tried. Last step reached: {where}.")
    else:
        msg = "the RealSense could not be opened. " + "; ".join(
            f"{rsdiag.mode_name(m)}: {rsdiag.describe(r)}" for m, r in results)
    if MAC and not root:
        msg += "\n" + _sudo_hint()
    else:
        msg += "\n" + _report_hint()
    return None, msg


WEBCAM_HELP_MAC = (
    "macOS has not allowed this terminal to use the camera.\n"
    "  Open System Settings > Privacy & Security > Camera and switch on your terminal app\n"
    "  (Terminal, iTerm, or the editor you run this from), then quit that app fully,\n"
    "  reopen it and run the command again.")


class CameraError(Exception):
    pass


PREVIEW = (320, 240)


class CameraSource(Source):
    name = "camera"

    def __init__(self, depth=True, model="auto", camera=0, device=None, models_dir=None):
        self.np = _need("numpy", "uv sync --extra camera")
        self.cv2 = _need("cv2", "uv sync --extra camera")
        self.depth = depth
        self.rs = _need("pyrealsense2", "uv sync --extra realsense, "
                                         "or use --input webcam") if depth else None
        self.camera = camera
        self.models_dir = models_dir or os.path.join(os.path.expanduser("~"), ".cache", "rbg-models")
        self.pose_kw = {"device": device}
        self.queue = collections.deque(maxlen=8)
        self.reset_tracking()
        self.error = None
        self.running = True
        self.pipe = self.cap = None
        self.thread = None
        self.status = {"kind": "realsense" if depth else "webcam", "stream": None,
                       "device": None, "fps": 0.0, "error": None}
        self.preview = None
        self._last_frame_t = None
        self.stats = {"pose": 0.0, "align": 0.0, "lag": 0.0, "skipped": 0, "frames": 0}
        self._stats_t = time.perf_counter()
        try:
            self._open(model, device)
        except CameraError as e:
            # No exit: the window still opens and the debugging view says why.
            self.error = str(e)
            self.status["error"] = self.error
            _say(self.error)
            self.close()
            return
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def reset_tracking(self):
        """Everything remembered about the people in view."""
        self.filters = {}
        self.held = {}              # (track id, joint) -> (t, u, v): last place the model saw it
        self.zoff = {}              # (track id, joint) -> (t, metres in front of the torso)
        self.shape = {}             # track id -> left/right guard state, see _fix_sides
        self.places = {}            # own ids for when the tracker gives none: id -> (t, u, v)
        self.legs = {}              # track id -> (thigh, shin) in pixels, see _fill_legs
        self._next_id = 1000

    def _open(self, model, device):
        # 1. the camera, here on the main thread
        if self.depth:
            self._open_realsense()
        else:
            self._open_webcam()
        # 2. the pose model
        try:
            import ultralytics as ul
        except ImportError:
            raise CameraError("camera input needs the 'ultralytics' package: "
                              "uv sync --extra camera") from None
        if device is None:
            try:
                import torch
                device = ("mps" if torch.backends.mps.is_available()
                          else "cuda" if torch.cuda.is_available() else "cpu")
            except Exception:
                device = "cpu"
        test = self.np.random.default_rng(1).integers(0, 255, (480, 640, 3), dtype=self.np.uint8)
        if model == "auto":
            plan = [(m, "coreml") for m in AUTO_MODELS] if MAC else []
            plan += [(m, "torch") for m in (AUTO_MODELS if not MAC else AUTO_MODELS[-1:])]
        else:
            plan = [(model, "coreml" if model.endswith(".mlpackage") else "torch")]
        chosen = None
        for i, (name, kind) in enumerate(plan):
            last = i == len(plan) - 1
            try:
                m, kw = self._load_model(ul, name, kind, device)
                secs = self._time_model(m, test, kw)
            except Exception as e:
                if last and chosen is None:
                    raise CameraError(f"the pose model failed to run: {type(e).__name__}: {e}") from None
                _say(f"{name} ({kind}) did not work: {type(e).__name__}: {e}")
                continue
            where = "neural engine" if kind == "coreml" else kw["device"]
            _say(f"{name} on {where}: {secs * 1000:.0f} ms a picture")
            if chosen is None or secs < chosen[3]:
                chosen = (m, kw, f"{name} on {where}", secs)
            if model != "auto" or secs <= POSE_BUDGET:
                chosen = (m, kw, f"{name} on {where}", secs)
                break
            _say(f"too slow for {1 / POSE_BUDGET:.0f} pictures a second, trying a smaller one")
        self.model, self.pose_kw, label, _ = chosen
        self.device = self.pose_kw.get("device")
        self.status["device"] = label.replace("-pose", "").replace(".pt", "").upper()
        _say(f"ready, pose model {label}")

    def _load_model(self, ul, name, kind, device):
        """A pose model and the arguments to run it with. Model files are kept in the
        data folder. On a Mac the model is converted once for Core ML, which runs it on the
        neural engine several times faster than PyTorch does on the GPU."""
        os.makedirs(self.models_dir, exist_ok=True)
        path = name if os.path.sep in name else os.path.join(self.models_dir, name)
        if kind == "coreml":
            ml = path if path.endswith(".mlpackage") else os.path.splitext(path)[0] + ".mlpackage"
            if not os.path.exists(ml):
                _say(f"preparing {os.path.basename(ml)} for the neural engine (once, up to a minute)")
                ml = ul.YOLO(path).export(format="coreml", imgsz=640, half=True, verbose=False)
            return ul.YOLO(ml, task="pose"), {"device": "cpu", "imgsz": 640}
        m = ul.YOLO(path)
        if device is None:
            try:
                import torch
                device = ("mps" if torch.backends.mps.is_available()
                          else "cuda" if torch.cuda.is_available() else "cpu")
            except Exception:
                device = "cpu"
        try:
            m.predict(self.np.zeros((480, 640, 3), self.np.uint8), verbose=False, device=device)
        except Exception as e:
            if device == "cpu":
                raise
            _say(f"pose model failed on {device} ({type(e).__name__}), using cpu")
            device = "cpu"
        return m, {"device": device}

    def _time_model(self, m, img, kw):
        """Seconds per picture, after warming up (the first runs compile for the GPU)."""
        for _ in range(3):
            m.predict(img, verbose=False, **kw)
        times = []
        for _ in range(5):
            t = time.perf_counter()
            m.predict(img, verbose=False, **kw)
            times.append(time.perf_counter() - t)
        return sorted(times)[len(times) // 2]

    def _open_realsense(self):
        rs = self.rs
        _say("checking the RealSense")
        mode, problem = probe_realsense()
        if problem:
            raise CameraError(problem)
        time.sleep(0.5)                              # let the device settle after the check
        pic, w, h, fps = mode
        pipe, cfg = rs.pipeline(), rs.config()
        if pic == "infrared":
            cfg.enable_stream(rs.stream.infrared, 1, w, h, rs.format.y8, fps)
        else:
            cfg.enable_stream(rs.stream.color, w, h, rs.format.bgr8, fps)
        cfg.enable_stream(rs.stream.depth, w, h, rs.format.z16, fps)
        try:
            profile = pipe.start(cfg)
        except RuntimeError as e:
            raise CameraError(f"the RealSense passed the check but then refused to start ({e}).\n"
                              + _report_hint()) from None
        self.pipe = pipe
        self.picture = pic
        # the infrared picture and the depth picture are the same sensor: no aligning needed
        self.align = rs.align(rs.stream.color) if pic == "color" else None
        self.depth_scale = profile.get_device().first_depth_sensor().get_depth_scale()
        stream = rs.stream.color if pic == "color" else rs.stream.depth
        self.intr = profile.get_stream(stream).as_video_stream_profile().get_intrinsics()
        self.status["stream"] = f"{w}x{h} {fps}/s" + (" IR" if pic == "infrared" else "")
        _say(f"RealSense open, {w}x{h} at {fps} frames a second"
             + (", pose from the infrared picture" if pic == "infrared" else ""))

    def _open_webcam(self):
        from . import cameras
        cams = cameras.mac_cameras() if MAC else None
        try:
            number = cameras.resolve(self.camera, cams)
        except ValueError as e:
            raise CameraError(str(e)) from None
        name = f" ({cams[number][1]})" if cams and 0 <= number < len(cams) else ""
        _say(f"opening camera {number}{name}")
        if cams is not None and number >= len(cams):
            raise CameraError(cameras.why_not(number, cams, None))
        cap = cameras.open_mac(number, self.cv2) if cams else self.cv2.VideoCapture(number)
        if getattr(cap, "error", None):
            _say(f"camera {number}: {cap.error}")
        try:
            cap.set(self.cv2.CAP_PROP_BUFFERSIZE, 1)     # the newest picture, not a queue of old ones
        except Exception:
            pass
        opened = ok = cap.isOpened()
        if ok:
            ok = False
            end = time.time() + 5.0
            while time.time() < end and not ok:
                ok, _ = cap.read()
        if not ok:
            cap.release()
            if MAC:
                raise CameraError(cameras.why_not(number, cams, cameras.mac_permission()))
            raise CameraError(f"cannot open camera {number}"
                              + (" (it opened but gave no pictures)" if opened else "") + ".\n"
                              "  Check it is plugged in and not used by another program, "
                              "or see --list-cameras.")
        self.camera = number
        self.cap = cap
        self.status["stream"] = (f"{int(cap.get(self.cv2.CAP_PROP_FRAME_WIDTH))}x"
                                 f"{int(cap.get(self.cv2.CAP_PROP_FRAME_HEIGHT))}")
        _say("camera open")

    # ---- main thread ----------------------------------------------------
    def poll(self, now):
        out = []
        while self.queue:
            out.append(self.queue.popleft())
        return out

    def debug_info(self):
        info = dict(self.status)
        p = self.preview
        if p is not None:
            info.update(p)
        return info

    def close(self):
        self.running = False
        if getattr(self, "thread", None):
            self.thread.join(timeout=2.0)
        try:
            if self.pipe is not None and not MAC:
                self.pipe.stop()             # on macOS stopping can crash; run.py just exits
            if self.cap is not None:
                self.cap.release()
        except Exception:
            pass

    # ---- camera thread --------------------------------------------------
    def _run(self):
        try:
            if self.depth:
                self._run_realsense()
            else:
                self._run_webcam()
        except Exception as e:                      # shown by the debugging view
            self.error = f"the camera stopped: {type(e).__name__}: {e}"
            self.status["error"] = self.error
            _say(self.error)

    def _run_realsense(self):
        np, intr = self.np, self.intr
        while self.running:
            frames = self.pipe.wait_for_frames()
            # When the pose model is slower than the camera, frames pile up in the library and
            # everything lags further and further behind. Take the newest one, skip the rest.
            while True:
                newer = self.pipe.poll_for_frames()
                if not newer:
                    break
                frames = newer
                self.stats["skipped"] += 1
            t_cap = time.perf_counter()
            if self.align is not None:
                frames = self.align.process(frames)
                self._ema("align", time.perf_counter() - t_cap)
                c = frames.get_color_frame()
            else:
                c = frames.get_infrared_frame(1)
            d = frames.get_depth_frame()
            if not c or not d:
                continue
            img = np.asanyarray(c.get_data())
            if img.ndim == 2:                       # infrared: grey, the pose model wants 3 channels
                img = self.cv2.cvtColor(img, self.cv2.COLOR_GRAY2BGR)
            dep = np.asanyarray(d.get_data()).astype(np.float32) * self.depth_scale
            self._process(img, dep, intr.fx, intr.fy, intr.ppx, intr.ppy, t_cap)

    def _run_webcam(self):
        # OpenCV on macOS hands out only pictures taken after read() was called. Reading
        # and running the pose model one after the other therefore misses every other
        # picture once the model takes longer than a frame (17 a second instead of 30).
        # A second thread keeps reading; this one always takes the newest picture.
        cond = threading.Condition()
        box = {"img": None, "t": 0.0, "n": 0, "dead": None}

        def grab():
            try:
                while self.running:
                    ok, img = self.cap.read()
                    if not ok:
                        time.sleep(0.01)
                        continue
                    with cond:
                        if box["img"] is not None:
                            self.stats["skipped"] += 1
                        box["img"], box["t"] = img, time.perf_counter()
                        box["n"] += 1
                        cond.notify()
            except Exception as e:
                box["dead"] = e
                with cond:
                    cond.notify()

        reader = threading.Thread(target=grab, daemon=True)
        reader.start()
        while self.running:
            with cond:
                while box["img"] is None and box["dead"] is None and self.running:
                    cond.wait(0.5)
                if box["dead"] is not None:
                    raise box["dead"]
                img, t_cap = box["img"], box["t"]
                box["img"] = None
            if img is None:
                continue
            h, w = img.shape[:2]
            f = 0.73 * w                        # about a 69 degree wide lens, like the D435 colour camera
            self._process(img, None, f, f, w / 2, h / 2, t_cap)
        reader.join(timeout=1.0)

    def _depth_at(self, dep, u, v, r=None):
        """Depth near a picture point. A limb is in front of whatever is behind it, so of
        the readings around the point the nearer ones are taken (a low percentile), which
        keeps a wrist from reading the wall when the point sits on the arm's edge."""
        np = self.np
        h, w = dep.shape
        if r is None:
            r = max(2, round(w / 160))          # 4 pixels at 640 wide
        x, y = int(round(u)), int(round(v))
        patch = dep[max(0, y - r):min(h, y + r + 1), max(0, x - r):min(w, x + r + 1)]
        vals = patch[(patch > 0.3) & (patch < 8.0)]
        if vals.size < 3:
            return None
        return float(np.percentile(vals, 30))

    def _torso_depth(self, dep, us, vs):
        """Median depth over the middle of the torso, between shoulders and hips: a big,
        flat patch of the body, far steadier than the four joints' own readings."""
        np = self.np
        h, w = dep.shape
        x0, x1 = min(us), max(us)
        y0, y1 = min(vs), max(vs)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = max(2.0, (x1 - x0) * 0.25), max(2.0, (y1 - y0) * 0.3)
        box = dep[int(max(0, cy - hh)):int(min(h, cy + hh + 1)),
                  int(max(0, cx - hw)):int(min(w, cx + hw + 1))]
        vals = box[(box > 0.3) & (box < 8.0)]
        if vals.size < 8:
            return None
        return float(np.median(vals[::max(1, vals.size // 400)]))

    def _filter(self, key, val, t, **kw):
        f = self.filters.get(key)
        if f is None:
            f = self.filters[key] = OneEuro(**kw)
        return f(val, t)

    def _ema(self, key, val):
        self.stats[key] += (val - self.stats[key]) * 0.1

    def _process(self, img, dep, fx, fy, cx, cy, t=None):
        np = self.np
        if t is None:
            t = time.perf_counter()
        t_pose = time.perf_counter()
        res = self.model.track(img, persist=True, verbose=False, **self.pose_kw)[0]
        self._ema("pose", time.perf_counter() - t_pose)
        bodies = []
        kp = res.keypoints
        if kp is not None and kp.xy is not None and len(kp.xy):
            xy = kp.xy.cpu().numpy()
            conf = kp.conf.cpu().numpy() if kp.conf is not None else np.ones(xy.shape[:2])
            ids = res.boxes.id
            ids = ids.int().cpu().tolist() if ids is not None else self._own_ids(xy, t, img.shape[1])
            for pid, pts, cf in zip(ids, xy, conf):
                b = self._body(pid, pts, cf, img, dep, fx, fy, cx, cy, t)
                if b is not None:
                    bodies.append(b)
        self.queue.append(BodiesFrame(t, bodies))
        now = time.perf_counter()
        self._ema("lag", now - t)
        self.stats["frames"] += 1
        self.status["timing"] = (f"POSE {self.stats['pose'] * 1000:.0f}MS  "
                                 + (f"ALIGN {self.stats['align'] * 1000:.0f}MS  "
                                    if self.stats["align"] else "")
                                 + f"LAG {self.stats['lag'] * 1000:.0f}MS")
        if now - self._stats_t >= STATS_EVERY:
            span = now - self._stats_t
            _say(f"{self.stats['frames'] / span:.1f} frames/s, pose {self.stats['pose'] * 1000:.0f} ms"
                 + (f", align {self.stats['align'] * 1000:.0f} ms" if self.stats["align"] else "")
                 + f", camera-to-input {self.stats['lag'] * 1000:.0f} ms, "
                 f"{self.stats['skipped']} old frames skipped, {len(bodies)} in view")
            self.stats["frames"] = self.stats["skipped"] = 0
            self._stats_t = now
        if self._last_frame_t is not None and t > self._last_frame_t:
            inst = 1.0 / (t - self._last_frame_t)
            self.status["fps"] += (inst - self.status["fps"]) * 0.1
        self._last_frame_t = t
        if self.want_preview:
            self.preview = self._make_preview(img, dep, res)
        live = {b.track_id for b in bodies}
        if len(self.filters) > 400:
            self.filters = {k: v for k, v in self.filters.items() if k[0] in live}
        if len(self.held) > 400:
            self.held = {k: v for k, v in self.held.items() if k[0] in live}
            self.zoff = {k: v for k, v in self.zoff.items() if k[0] in live}
            self.shape = {k: v for k, v in self.shape.items() if k in live}
            self.legs = {k: v for k, v in self.legs.items() if k in live}

    def _make_preview(self, img, dep, res):
        """Small pictures and the raw detections, for the debugging view."""
        np, cv2 = self.np, self.cv2
        h, w = img.shape[:2]
        small = cv2.cvtColor(cv2.resize(img, PREVIEW), cv2.COLOR_BGR2RGB)
        out = {"image": (small.tobytes(), PREVIEW), "depth": None, "dets": []}
        if dep is not None:
            d = np.clip((dep - 0.3) / 4.7, 0.0, 1.0)
            d8 = (255 - d * 255).astype(np.uint8)
            d8[dep <= 0] = 0                                    # no reading: black
            col = cv2.applyColorMap(cv2.resize(d8, PREVIEW, interpolation=cv2.INTER_NEAREST),
                                    cv2.COLORMAP_TURBO)
            col[cv2.resize((dep <= 0).astype(np.uint8), PREVIEW,
                           interpolation=cv2.INTER_NEAREST) > 0] = 0
            out["depth"] = (cv2.cvtColor(col, cv2.COLOR_BGR2RGB).tobytes(), PREVIEW)
        kp = res.keypoints
        if kp is not None and kp.xy is not None and len(kp.xy):
            xy = kp.xy.cpu().numpy()
            conf = kp.conf.cpu().numpy() if kp.conf is not None else np.ones(xy.shape[:2])
            ids = res.boxes.id
            ids = ids.int().cpu().tolist() if ids is not None else [-1] * len(xy)
            for pid, pts, cf in zip(ids, xy, conf):
                out["dets"].append((int(pid), {n: (float(pts[i][0]) / w, float(pts[i][1]) / h)
                                               for i, n in enumerate(JOINTS) if cf[i] >= MIN_CONF}))
        return out

    def _own_ids(self, xy, t, width):
        """The tracker gives no IDs until it is sure of someone. Rather than a new number
        every frame (which the player lock reads as a new person), keep each person's
        number by where they are in the picture."""
        out, used = [], set()
        for pts in xy:
            u, v = float(pts[5:7, 0].mean()), float(pts[5:7, 1].mean())       # the shoulders
            best, bd = None, 0.15 * width
            for pid, (pt, pu, pv) in self.places.items():
                d = math.hypot(u - pu, v - pv)
                if pid not in used and t - pt <= 0.7 and d < bd:
                    best, bd = pid, d
            if best is None:
                best = self._next_id
                self._next_id += 1
            used.add(best)
            self.places[best] = (t, u, v)
            out.append(best)
        if len(self.places) > 50:
            self.places = {k: v for k, v in self.places.items() if t - v[0] <= 0.7}
        return out

    def _fix_sides(self, pid, pts, cf, idx, t):
        """See SQUEEZE. pts is changed in place."""
        need = ("l_shoulder", "r_shoulder", "l_hip", "r_hip")
        if any(cf[idx[n]] < MIN_CONF for n in need):
            return
        P = {n: pts[idx[n]] for n in need}
        width = (P["l_shoulder"][0] - P["r_shoulder"][0]) + (P["l_hip"][0] - P["r_hip"][0])
        tall = abs((P["l_hip"][1] + P["r_hip"][1]) - (P["l_shoulder"][1] + P["r_shoulder"][1])) / 2
        if tall < 4:
            return
        r = width / tall
        st = self.shape.get(pid)
        if st is None or t - st["t"] > 1.0:
            if r > 0.2:                             # start only from a body that faces the camera
                self.shape[pid] = {"ref": r, "last": r, "good": pts.copy(), "gcf": cf.copy(),
                                   "t": t, "bad": None}
            return
        st["t"] = t
        if r < -SQUEEZE * st["ref"]:                # fully mirrored: the sides are swapped
            for a, b in PAIRS:
                ia, ib = idx[a], idx[b]
                pts[[ia, ib]] = pts[[ib, ia]]
                cf[[ia, ib]] = cf[[ib, ia]]
            r = -r
        if st["bad"] is None:
            # a body turns gradually; a width that drops by a third in one frame is the model
            if r >= SUDDEN * st["last"] and r >= SQUEEZE * st["ref"]:
                st["ref"] += (r - st["ref"]) * 0.05
                st["last"] = r
                st["good"], st["gcf"] = pts.copy(), cf.copy()
                return
            st["bad"] = t
        elif r >= BACK * st["last"]:                # back to the shape it had
            st["bad"] = None
            st["last"] = r
            st["good"], st["gcf"] = pts.copy(), cf.copy()
            return
        if t - st["bad"] > SQUEEZE_MAX_S:           # it lasts: a real turn, take it as it is
            st["ref"], st["last"], st["bad"] = max(r, 0.05), max(r, 0.05), None
            st["good"], st["gcf"] = pts.copy(), cf.copy()
            return
        g = st["good"]
        body_shift = ((pts[idx["l_shoulder"]] + pts[idx["r_shoulder"]] + pts[idx["l_hip"]]
                       + pts[idx["r_hip"]]) - (g[idx["l_shoulder"]] + g[idx["r_shoulder"]]
                                               + g[idx["l_hip"]] + g[idx["r_hip"]])) / 4
        for a, b in PAIRS:
            ia, ib = idx[a], idx[b]
            if st["gcf"][ia] < MIN_CONF or st["gcf"][ib] < MIN_CONF:
                continue
            if cf[ia] >= MIN_CONF and cf[ib] >= MIN_CONF:
                shift = (pts[ia] + pts[ib] - g[ia] - g[ib]) / 2
            else:
                shift = body_shift
            pts[ia], pts[ib] = g[ia] + shift, g[ib] + shift
            cf[ia] = cf[ib] = max(MIN_CONF, min(cf[ia], cf[ib]))

    def _fill_legs(self, pid, pts, cf, idx):
        """In a small room the feet are below the picture; the knees are the lowest points
        to count on. A missing ankle is put straight below its knee, at the shin length
        last seen (or a typical one), so the body still counts as whole and a jump still
        lifts the ankles. Knees are not made up: without them nobody joins."""
        thigh, shin = self.legs.get(pid, (None, None))
        for s_ in ("l", "r"):
            h, k, a = idx[s_ + "_hip"], idx[s_ + "_knee"], idx[s_ + "_ankle"]
            if cf[h] >= MIN_CONF and cf[k] >= MIN_CONF:
                d = float(abs(pts[k][1] - pts[h][1]))
                thigh = d if thigh is None else max(d, thigh * 0.995)
            if cf[k] >= MIN_CONF and cf[a] >= MIN_CONF:
                d = float(abs(pts[a][1] - pts[k][1]))
                shin = d if shin is None else max(d, shin * 0.995)
        if thigh is None:                          # torso length is about the thigh's
            sh = (pts[idx["l_shoulder"]][1] + pts[idx["r_shoulder"]][1]) / 2
            hp = (pts[idx["l_hip"]][1] + pts[idx["r_hip"]][1]) / 2
            thigh_guess = float(abs(hp - sh)) * 0.85
        else:
            thigh_guess = thigh
        shin_guess = shin if shin is not None else thigh_guess * 0.95
        self.legs[pid] = (thigh, shin)
        for s_ in ("l", "r"):
            h, k, a = idx[s_ + "_hip"], idx[s_ + "_knee"], idx[s_ + "_ankle"]
            if cf[a] < MIN_CONF and cf[k] >= MIN_CONF:
                pts[a] = (pts[k][0], pts[k][1] + shin_guess)
                cf[a] = MIN_CONF

    @staticmethod
    def _fill_nose(pts, cf, idx):
        """The nose is often missed (head turned toward a screen, the infrared picture),
        and without it the body does not count as whole. Put it between the eyes and ears
        when those are seen, else above the shoulders."""
        i = idx["nose"]
        if cf[i] >= MIN_CONF:
            return
        sh = (pts[idx["l_shoulder"]] + pts[idx["r_shoulder"]]) / 2
        hp = (pts[idx["l_hip"]] + pts[idx["r_hip"]]) / 2
        tall = float(abs(hp[1] - sh[1]))
        face = [pts[idx[n]] for n in ("l_eye", "r_eye", "l_ear", "r_ear") if cf[idx[n]] >= MIN_CONF]
        if face:
            u = sum(p[0] for p in face) / len(face)
            v = sum(p[1] for p in face) / len(face) + 0.05 * tall
        else:
            u, v = sh[0], sh[1] - 0.47 * tall
        pts[i] = (u, v)
        cf[i] = MIN_CONF

    def _body(self, pid, pts, cf, img, dep, fx, fy, cx, cy, t):
        np = self.np
        idx = {n: i for i, n in enumerate(JOINTS)}
        core = ["l_shoulder", "r_shoulder", "l_hip", "r_hip"]
        # A joint the model misses for a frame or two keeps its last place, so a body does
        # not vanish (and the player is not lost) on one weak frame.
        raw = [[round(float(p[0]), 1), round(float(p[1]), 1), round(float(c), 2)]
               for p, c in zip(pts, cf)]
        pts = np.array(pts, np.float32, copy=True)
        cf = np.array(cf, np.float32, copy=True)
        for n in JOINTS:
            i, key = idx[n], (pid, n)
            if cf[i] >= MIN_CONF:
                self.held[key] = (t, float(pts[i][0]), float(pts[i][1]))
            else:
                h = self.held.get(key)
                if h is not None and 0.0 <= t - h[0] <= HOLD_S:
                    pts[i] = (h[1], h[2])
                    cf[i] = MIN_CONF
        if any(cf[idx[n]] < MIN_CONF for n in core):
            return None
        self._fix_sides(pid, pts, cf, idx, t)
        self._fill_nose(pts, cf, idx)
        self._fill_legs(pid, pts, cf, idx)
        us = [float(pts[idx[n]][0]) for n in core]
        vs = [float(pts[idx[n]][1]) for n in core]
        if dep is not None:
            torso_z = self._torso_depth(dep, us, vs)
            if torso_z is None:
                tz = [z for z in (self._depth_at(dep, u, v) for u, v in zip(us, vs)) if z]
                torso_z = float(np.median(tz)) if tz else None
            if torso_z is None:
                return None
        else:
            sh = (pts[idx["l_shoulder"]] + pts[idx["r_shoulder"]]) / 2
            hp = (pts[idx["l_hip"]] + pts[idx["r_hip"]]) / 2
            length = float(np.linalg.norm(sh - hp))
            if length < 8:
                return None
            torso_z = fy * TORSO_M / length
        # one steady distance for the whole body; every point is placed at it
        tz = self._filter((pid, "torso"), torso_z, t, min_cutoff=0.8, beta=0.5)
        joints, confs = {}, {}
        for n in JOINTS:
            i = idx[n]
            if cf[i] < MIN_CONF:
                continue
            u, v = float(pts[i][0]), float(pts[i][1])
            off = 0.0
            if dep is not None and n not in TRUNK:
                # only the limbs get their own depth, for reaching toward the camera
                zj = self._depth_at(dep, u, v)
                key = (pid, n)
                if zj is not None and REACH[0] <= zj - tz <= REACH[1]:
                    off = zj - tz
                    self.zoff[key] = (t, off)
                else:                           # a hole, or the wall / someone else behind
                    last = self.zoff.get(key)
                    if last is not None and 0.0 <= t - last[0] <= HOLD_S:
                        off = last[1]
            x = self._filter((pid, n, 0), -(u - cx) / fx * tz, t)
            y = self._filter((pid, n, 1), -(v - cy) / fy * tz, t)
            z = tz + self._filter((pid, n, 2), off, t, min_cutoff=0.7, beta=0.8)
            joints[n] = (x, y, z)
            confs[n] = float(cf[i])
        color = None
        try:
            us = [pts[idx[n]][0] for n in core]
            vs = [pts[idx[n]][1] for n in core]
            x0, x1 = int(max(0, min(us))), int(min(img.shape[1], max(us)))
            y0, y1 = int(max(0, min(vs))), int(min(img.shape[0], max(vs)))
            if x1 - x0 > 4 and y1 - y0 > 4:
                m = img[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)
                color = (int(m[2]), int(m[1]), int(m[0]))
        except Exception:
            color = None
        return Body(int(pid), joints, confs, color, raw)
