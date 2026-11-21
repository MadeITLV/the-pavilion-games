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


class OneEuro:
    """Steady when the value is still, quick when it moves."""

    def __init__(self, min_cutoff=1.5, beta=0.4, d_cutoff=1.0):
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

    def __init__(self, depth=True, model="yolo11n-pose.pt", camera=0, device=None):
        self.np = _need("numpy", "pip install numpy")
        self.cv2 = _need("cv2", "pip install opencv-python")
        self.depth = depth
        self.rs = _need("pyrealsense2", "pip install pyrealsense2 (macOS: pyrealsense2-macosx), "
                                         "or use --input webcam") if depth else None
        self.camera = camera
        self.queue = collections.deque(maxlen=8)
        self.filters = {}
        self.error = None
        self.running = True
        self.pipe = self.cap = None
        self.thread = None
        self.status = {"kind": "realsense" if depth else "webcam", "stream": None,
                       "device": None, "fps": 0.0, "error": None}
        self.preview = None
        self._last_frame_t = None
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

    def _open(self, model, device):
        # 1. the camera, here on the main thread
        if self.depth:
            self._open_realsense()
        else:
            self._open_webcam()
        # 2. the pose model
        _say(f"loading pose model {model}")
        try:
            import ultralytics as ul
        except ImportError:
            raise CameraError("camera input needs the 'ultralytics' package: "
                              "pip install ultralytics") from None
        if device is None:
            try:
                import torch
                device = ("mps" if torch.backends.mps.is_available()
                          else "cuda" if torch.cuda.is_available() else "cpu")
            except Exception:
                device = "cpu"
        self.model = ul.YOLO(model)
        blank = self.np.zeros((480, 640, 3), self.np.uint8)
        try:
            self.model.predict(blank, verbose=False, device=device)
        except Exception as e:
            if device == "cpu":
                raise CameraError(f"the pose model failed to run: {type(e).__name__}: {e}") from None
            _say(f"pose model failed on {device} ({type(e).__name__}), using cpu")
            device = "cpu"
            self.model.predict(blank, verbose=False, device=device)
        self.device = device
        self.status["device"] = device
        _say(f"ready, pose model on {device}")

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
        _say(f"opening camera {self.camera}")
        cap = self.cv2.VideoCapture(self.camera)
        ok = cap.isOpened()
        if ok:
            ok = False
            end = time.time() + 5.0
            while time.time() < end and not ok:
                ok, _ = cap.read()
        if not ok:
            cap.release()
            raise CameraError(f"cannot open camera {self.camera}.\n" +
                              (WEBCAM_HELP_MAC if MAC else
                               "  Check it is plugged in and not used by another program, "
                               "or try --camera 1."))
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
            if self.align is not None:
                frames = self.align.process(frames)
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
            self._process(img, dep, intr.fx, intr.fy, intr.ppx, intr.ppy)

    def _run_webcam(self):
        while self.running:
            ok, img = self.cap.read()
            if not ok:
                time.sleep(0.01)
                continue
            h, w = img.shape[:2]
            f = 0.73 * w                        # about a 69 degree wide lens, like the D435 colour camera
            self._process(img, None, f, f, w / 2, h / 2)

    def _depth_at(self, dep, u, v):
        np = self.np
        h, w = dep.shape
        x, y = int(round(u)), int(round(v))
        patch = dep[max(0, y - 2):min(h, y + 3), max(0, x - 2):min(w, x + 3)]
        vals = patch[(patch > 0.3) & (patch < 8.0)]
        return float(np.median(vals)) if vals.size else None

    def _process(self, img, dep, fx, fy, cx, cy):
        np = self.np
        t = time.perf_counter()
        res = self.model.track(img, persist=True, verbose=False, device=self.device)[0]
        bodies = []
        kp = res.keypoints
        if kp is not None and kp.xy is not None and len(kp.xy):
            xy = kp.xy.cpu().numpy()
            conf = kp.conf.cpu().numpy() if kp.conf is not None else np.ones(xy.shape[:2])
            ids = res.boxes.id
            ids = ids.int().cpu().tolist() if ids is not None else list(range(1000, 1000 + len(xy)))
            for pid, pts, cf in zip(ids, xy, conf):
                b = self._body(pid, pts, cf, img, dep, fx, fy, cx, cy, t)
                if b is not None:
                    bodies.append(b)
        self.queue.append(BodiesFrame(t, bodies))
        if self._last_frame_t is not None and t > self._last_frame_t:
            inst = 1.0 / (t - self._last_frame_t)
            self.status["fps"] += (inst - self.status["fps"]) * 0.1
        self._last_frame_t = t
        if self.want_preview:
            self.preview = self._make_preview(img, dep, res)
        live = {b.track_id for b in bodies}
        if len(self.filters) > 400:
            self.filters = {k: v for k, v in self.filters.items() if k[0] in live}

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
            ids = ids.int().cpu().tolist() if ids is not None else list(range(1000, 1000 + len(xy)))
            for pid, pts, cf in zip(ids, xy, conf):
                out["dets"].append((int(pid), {n: (float(pts[i][0]) / w, float(pts[i][1]) / h)
                                               for i, n in enumerate(JOINTS) if cf[i] >= MIN_CONF}))
        return out

    def _body(self, pid, pts, cf, img, dep, fx, fy, cx, cy, t):
        np = self.np
        idx = {n: i for i, n in enumerate(JOINTS)}
        core = ["l_shoulder", "r_shoulder", "l_hip", "r_hip"]
        if any(cf[idx[n]] < MIN_CONF for n in core):
            return None
        zs = {}
        if dep is not None:
            for n in JOINTS:
                i = idx[n]
                if cf[i] >= MIN_CONF:
                    zs[n] = self._depth_at(dep, pts[i][0], pts[i][1])
            tz = [zs[n] for n in core if zs.get(n)]
            if not tz:
                return None
            torso_z = float(np.median(tz))
        else:
            sh = (pts[idx["l_shoulder"]] + pts[idx["r_shoulder"]]) / 2
            hp = (pts[idx["l_hip"]] + pts[idx["r_hip"]]) / 2
            length = float(np.linalg.norm(sh - hp))
            if length < 8:
                return None
            torso_z = fy * TORSO_M / length
        joints, confs = {}, {}
        for n in JOINTS:
            i = idx[n]
            if cf[i] < MIN_CONF:
                continue
            z = zs.get(n) if dep is not None else torso_z
            # a point that landed on someone in front or behind: pull it back to the body
            if z is None or abs(z - torso_z) > 0.6:
                z = torso_z
            u, v = float(pts[i][0]), float(pts[i][1])
            p = (-(u - cx) / fx * z, -(v - cy) / fy * z, z)
            out = []
            for a, val in enumerate(p):
                f = self.filters.get((pid, n, a))
                if f is None:
                    f = self.filters[(pid, n, a)] = OneEuro()
                out.append(f(val, t))
            joints[n] = tuple(out)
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
        return Body(int(pid), joints, confs, color)
