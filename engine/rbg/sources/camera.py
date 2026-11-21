"""Camera input: pose tracking on the colour picture, depth per joint.

NOT YET RUN ON REAL HARDWARE. Written against the pyrealsense2, ultralytics and
OpenCV interfaces as documented; expect to tune it on the first real session.

--input realsense   RealSense colour + depth through pyrealsense2
--input webcam      any camera OpenCV can open (the D435's colour camera too);
                    distance is then estimated from body size, so moves toward
                    the camera (lunge) are weak in this mode

World coordinates out: metres, x toward the player's right, y up, z away from
the camera. Mount the camera level, at about chest height.
"""
import collections
import math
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


def _need(module, hint):
    try:
        return __import__(module)
    except ImportError:
        raise SystemExit(f"camera input needs the '{module}' package: {hint}") from None


class CameraSource(Source):
    name = "camera"

    def __init__(self, depth=True, model="yolo11n-pose.pt", camera=0, device=None):
        self.np = _need("numpy", "pip install numpy")
        self.cv2 = _need("cv2", "pip install opencv-python")
        ul = _need("ultralytics", "pip install ultralytics")
        self.depth = depth
        self.rs = _need("pyrealsense2", "pip install pyrealsense2 (macOS: pyrealsense2-macosx), "
                                         "or use --input webcam") if depth else None
        if device is None:
            try:
                import torch
                device = ("mps" if torch.backends.mps.is_available()
                          else "cuda" if torch.cuda.is_available() else "cpu")
            except Exception:
                device = "cpu"
        self.device = device
        self.model = ul.YOLO(model)
        self.camera = camera
        self.queue = collections.deque(maxlen=8)
        self.filters = {}
        self.error = None
        self.fps = 0.0
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    # ---- main thread ----------------------------------------------------
    def poll(self, now):
        if self.error:
            raise SystemExit(f"camera input stopped: {self.error}")
        out = []
        while self.queue:
            out.append(self.queue.popleft())
        return out

    def close(self):
        self.running = False
        self.thread.join(timeout=2.0)

    # ---- camera thread --------------------------------------------------
    def _run(self):
        try:
            if self.depth:
                self._run_realsense()
            else:
                self._run_webcam()
        except Exception as e:                      # surfaced on the main thread by poll()
            self.error = f"{type(e).__name__}: {e}"

    def _run_realsense(self):
        rs, np = self.rs, self.np
        pipe, cfg = rs.pipeline(), rs.config()
        cfg.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
        cfg.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
        profile = pipe.start(cfg)
        align = rs.align(rs.stream.color)
        scale = profile.get_device().first_depth_sensor().get_depth_scale()
        intr = profile.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
        try:
            while self.running:
                frames = align.process(pipe.wait_for_frames())
                c, d = frames.get_color_frame(), frames.get_depth_frame()
                if not c or not d:
                    continue
                img = np.asanyarray(c.get_data())
                dep = np.asanyarray(d.get_data()).astype(np.float32) * scale
                self._process(img, dep, intr.fx, intr.fy, intr.ppx, intr.ppy)
        finally:
            pipe.stop()

    def _run_webcam(self):
        cv2 = self.cv2
        cap = cv2.VideoCapture(self.camera)
        if not cap.isOpened():
            raise RuntimeError(f"cannot open camera {self.camera}")
        try:
            while self.running:
                ok, img = cap.read()
                if not ok:
                    time.sleep(0.01)
                    continue
                h, w = img.shape[:2]
                f = 0.73 * w                        # about a 69 degree wide lens, like the D435 colour camera
                self._process(img, None, f, f, w / 2, h / 2)
        finally:
            cap.release()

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
        live = {b.track_id for b in bodies}
        if len(self.filters) > 400:
            self.filters = {k: v for k, v in self.filters.items() if k[0] in live}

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
