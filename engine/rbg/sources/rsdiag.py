"""Step by step check of a RealSense camera.

librealsense on macOS can take the whole program down instead of raising an
error. So every step here runs in its own child process: the report says which
call was the last one that worked, what the camera said about itself, and which
ways of starting it deliver pictures.

    uv run engine/run.py --realsense-report
    sudo .venv/bin/python engine/run.py --realsense-report      (macOS, from a .venv)

The engine uses `first_working_mode` at start to pick a start-up that works.
"""
import glob
import json
import os
import platform
import subprocess
import sys
import tempfile
import time

OK = "RBG-OK"
FRAMES = "RBG-FRAMES"

PRE = """
import faulthandler, os, sys, time
faulthandler.enable()
def say(*a):
    print(*a, flush=True)
def done(*a):
    if a:
        say(*a)
    say("%s")
    sys.stderr.flush()
    os._exit(0)          # skip librealsense's own shutdown, it is not what we test
""" % OK

RS = """
import pyrealsense2 as rs
_log = os.environ.get("RBG_RS_LOG")
if _log:
    try:
        rs.log_to_file(rs.log_severity.debug, _log)
    except Exception as e:
        say("no library log:", e)
"""

FORMATS = {"color": "bgr8", "depth": "z16", "infrared": "y8"}


def start_code(streams, frames=5):
    """Child code: start a pipeline with these streams and wait for pictures.
    `streams` is a tuple of (kind, w, h, fps); empty means the camera's default."""
    lines = [RS, "pipe, cfg = rs.pipeline(), rs.config()"]
    for kind, w, h, fps in streams:
        idx = "1, " if kind == "infrared" else ""
        lines.append(f"cfg.enable_stream(rs.stream.{kind}, {idx}{w}, {h}, "
                     f"rs.format.{FORMATS[kind]}, {fps})")
    lines += [
        "say('calling pipeline.start')",
        "prof = pipe.start(cfg)" if streams else "prof = pipe.start()",
        "say('started:', ', '.join(str(s) for s in prof.get_streams()))",
        f"for i in range({frames}):",
        "    f = pipe.wait_for_frames(8000)",
        f"say('{FRAMES}', 'got pictures')",
        "say('calling pipeline.stop')",
        "pipe.stop()",
        "done('stopped cleanly')",
    ]
    return "\n".join(lines)


def mode_streams(mode):
    """An engine mode (picture, w, h, fps) as the streams to switch on."""
    pic, w, h, fps = mode
    return ((pic, w, h, fps), ("depth", w, h, fps))


STEP_IMPORT = """
import pyrealsense2 as rs
done("pyrealsense2", getattr(rs, "__version__", "?"), "from", rs.__file__)
"""

STEP_CONTEXT = RS + """
say("calling rs.context()")
ctx = rs.context()
done("context made")
"""

STEP_DEVICES = RS + """
ctx = rs.context()
say("calling query_devices()")
devs = ctx.query_devices()
n = len(devs)
say("cameras found:", n)
if n == 0:
    sys.exit(3)
for d in devs:
    for key in ("name", "serial_number", "firmware_version", "recommended_firmware_version",
                "usb_type_descriptor", "product_id", "product_line", "physical_port"):
        info = getattr(rs.camera_info, key, None)
        if info is None:
            continue
        say("  reading", key)
        if d.supports(info):
            say("   ", key, "=", d.get_info(info))
done()
"""

STEP_SENSORS = RS + """
dev = rs.context().query_devices()[0]
say("calling query_sensors()")
for s in dev.query_sensors():
    name = s.get_info(rs.camera_info.name)
    say("  sensor:", name, "- reading its picture sizes")
    profs = s.get_stream_profiles()
    kinds = sorted({str(p.stream_type()).split(".")[-1] for p in profs})
    say("    ", len(profs), "profiles:", ", ".join(kinds))
done()
"""

STEP_SENSOR_OPEN = RS + """
dev = rs.context().query_devices()[0]
sensor = dev.first_depth_sensor()
want = None
for p in sensor.get_stream_profiles():
    v = p.as_video_stream_profile()
    if (p.stream_type() == rs.stream.depth and p.format() == rs.format.z16
            and v.width() == 640 and v.height() == 480 and p.fps() == 15):
        want = p
        break
if want is None:
    say("no 640x480 15/s depth profile")
    sys.exit(4)
got = []
say("calling sensor.open")
sensor.open(want)
say("calling sensor.start")
sensor.start(lambda f: got.append(1))
end = time.time() + 8
while time.time() < end and len(got) < 5:
    time.sleep(0.05)
if len(got) < 5:
    say("only", len(got), "pictures in 8 seconds")
    sys.exit(5)
say("%s", "got pictures")
say("calling sensor.stop")
sensor.stop()
sensor.close()
done("stopped cleanly")
""" % FRAMES

STEP_RESET = RS + """
dev = rs.context().query_devices()[0]
say("calling hardware_reset()")
dev.hardware_reset()
say("reset sent, waiting 8 seconds for the camera to come back")
time.sleep(8)
n = len(rs.context().query_devices())
say("cameras found after the reset:", n)
if n == 0:
    sys.exit(3)
done()
"""


def run_child(code, timeout=30, log=None):
    """Run one step. Returns a dict: status ok / frames / crash / error / none /
    timeout, the lines it printed, and what it left on stderr."""
    env = dict(os.environ)
    env.pop("RBG_RS_LOG", None)
    if log:
        env["RBG_RS_LOG"] = log
    out = err = ""
    code_rc = None
    try:
        r = subprocess.run([sys.executable, "-c", PRE + code], capture_output=True, text=True,
                           timeout=timeout, env=env)
        out, err, code_rc = r.stdout or "", r.stderr or "", r.returncode
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = e.stderr.decode(errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
    lines = [ln for ln in out.splitlines() if ln.strip() and ln.strip() != OK]
    frames = any(ln.startswith(FRAMES) for ln in lines)
    lines = [ln.replace(FRAMES + " ", "") for ln in lines]
    res = {"out": lines, "err": err.strip(), "frames": frames, "signal": None, "code": code_rc}
    if code_rc is None:
        res["status"] = "timeout"
    elif OK in out.split():
        res["status"] = "ok"
    elif code_rc < 0:
        res["status"] = "crash"
        res["signal"] = -code_rc
    elif code_rc == 3 or "No device connected" in err:
        res["status"] = "none"
    else:
        res["status"] = "error"
    return res


def describe(res):
    """One line about how a step ended."""
    last = res["out"][-1].strip() if res["out"] else "nothing printed"
    if res["status"] == "ok":
        return "works"
    if res["status"] == "crash":
        tail = " The pictures did arrive before that." if res["frames"] else ""
        return f"CRASH (signal {res['signal']}) after: {last}.{tail}"
    if res["status"] == "timeout":
        return f"NO ANSWER, stuck after: {last}"
    if res["status"] == "none":
        return "no RealSense camera found (the library sees no device)"
    why = (res["err"].splitlines() or ["unknown error"])[-1]
    return f"ERROR after: {last}. {why}"


def first_working_mode(modes, timeout=30, say=None):
    """Try each engine mode in a child. Returns (mode, None) for the first that
    delivers pictures, else (None, results) with one (mode, result) per try."""
    results = []
    for mode in modes:
        res = run_child(start_code(mode_streams(mode)), timeout=timeout)
        results.append((mode, res))
        if res["frames"]:
            return mode, results
        if say:
            say(f"  {mode_name(mode)}: {describe(res)}")
        if res["status"] == "none":
            break
        time.sleep(1.0)                      # let the camera settle after a failure
    return None, results


def mode_name(mode):
    pic, w, h, fps = mode
    return f"{'colour' if pic == 'color' else 'infrared'} + depth {w}x{h} {fps}/s"


# ---- the full report -------------------------------------------------------

def _cmd(args, timeout=20):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return r.stdout or ""
    except Exception:
        return ""


def system_lines():
    out = [f"system: {platform.platform()}, {platform.machine()}",
           f"python: {platform.python_version()} at {sys.executable}",
           f"administrator (sudo): {'yes' if hasattr(os, 'geteuid') and os.geteuid() == 0 else 'no'}"]
    try:
        from importlib import metadata
        for name in ("pyrealsense2-macosx", "pyrealsense2"):
            try:
                out.append(f"{name}: {metadata.version(name)}")
            except metadata.PackageNotFoundError:
                pass
    except Exception:
        pass
    if sys.platform == "darwin":
        usb = ""
        for kind in ("SPUSBHostDataType", "SPUSBDataType"):
            text = _cmd(["system_profiler", kind])
            rows = text.splitlines()
            for i, row in enumerate(rows):
                if "realsense" in row.lower():
                    usb = "\n".join("    " + r.strip() for r in rows[i:i + 14] if r.strip())
                    break
            if usb:
                break
        out.append("camera as macOS sees it on USB:" + ("\n" + usb if usb else " not listed"))
        busy = _cmd(["pgrep", "-lf", "VDCAssistant|UVCAssistant|AppleCameraAssistant|cameracaptured"])
        out.append("macOS camera services running: " +
                   (", ".join(sorted({ln.split()[-1].rsplit('/', 1)[-1]
                                      for ln in busy.splitlines() if ln.strip()})) or "none"))
    return out


CRASH_DIRS = ("~/Library/Logs/DiagnosticReports", "/Library/Logs/DiagnosticReports")


def read_crash_report(path, frames=14):
    """The crashed thread of a macOS .ips crash report, as short lines."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    head, _, body = text.partition("\n")
    data = json.loads(body)
    images = data.get("usedImages", [])
    exc = data.get("exception", {})
    out = [f"exception: {exc.get('type', '?')} {exc.get('signal', '')} {exc.get('subtype', '')}".rstrip()]
    for th in data.get("threads", []):
        if not th.get("triggered"):
            continue
        if th.get("name") or th.get("queue"):
            out.append(f"crashed thread: {th.get('name') or th.get('queue')}")
        for fr in th.get("frames", [])[:frames]:
            i = fr.get("imageIndex", -1)
            image = images[i].get("name", "?") if 0 <= i < len(images) else "?"
            sym = fr.get("symbol") or hex(fr.get("imageOffset", 0))
            out.append(f"  {image}  {sym}")
        break
    return out


def newest_crash_report(since, wait=12.0):
    """macOS writes its crash report a few seconds after the crash."""
    end = time.time() + wait
    while True:
        found = []
        for d in CRASH_DIRS:
            for p in glob.glob(os.path.join(os.path.expanduser(d), "*.ips")):
                base = os.path.basename(p).lower()
                try:
                    if base.startswith("python") and os.path.getmtime(p) >= since - 2:
                        found.append((os.path.getmtime(p), p))
                except OSError:
                    pass
        if found:
            return max(found)[1]
        if time.time() >= end:
            return None
        time.sleep(1.0)


def report(out_path="realsense-report.txt", echo=print):
    """Run every step, print as it goes, save the lot. Returns 0 if some way of
    starting the camera delivers colour or infrared together with depth."""
    began = time.time()
    lines = []

    def put(s=""):
        lines.append(s)
        echo(s)

    put("RealSense report, " + time.strftime("%Y-%m-%d %H:%M"))
    for s in system_lines():
        put(s)
    put()
    logdir = tempfile.mkdtemp(prefix="rbg-rs-")
    first_crash = [None]

    def step(n, title, code, timeout=30):
        log = os.path.join(logdir, f"step{n}.log")
        put(f"[{n}] {title}")
        res = run_child(code, timeout=timeout, log=log)
        for ln in res["out"]:
            put("      " + ln)
        put("    = " + describe(res))
        if res["status"] != "ok":
            err = [ln for ln in res["err"].splitlines() if ln.strip()]
            for ln in err[-12:]:
                put("      ! " + ln)
            try:
                with open(log, encoding="utf-8", errors="replace") as f:
                    tail = f.read().splitlines()[-12:]
                if tail:
                    put("      library log, last lines:")
                    for ln in tail:
                        put("      | " + ln[:200])
            except OSError:
                pass
            if res["status"] == "crash" and first_crash[0] is None:
                first_crash[0] = n
        put()
        time.sleep(1.0)
        return res

    r = step(1, "load the library", STEP_IMPORT)
    if r["status"] != "ok":
        put("The library does not load, so nothing else can be tested.")
        return _finish(lines, out_path, began, first_crash[0], 2, echo)
    step(2, "make a context", STEP_CONTEXT)
    r = step(3, "find the camera and read what it says about itself", STEP_DEVICES)
    if r["status"] == "none":
        put("No camera found, so the start-up tests are skipped.")
        return _finish(lines, out_path, began, first_crash[0], 3, echo)
    step(4, "list the sensors", STEP_SENSORS)
    variants = [
        ("start: colour + depth 640x480 30/s (what the engine wants)",
         (("color", 640, 480, 30), ("depth", 640, 480, 30)), True),
        ("start: infrared + depth 640x480 30/s (no colour sensor)",
         (("infrared", 640, 480, 30), ("depth", 640, 480, 30)), True),
        ("start: depth only 640x480 15/s", (("depth", 640, 480, 15),), False),
        ("start: infrared only 640x480 15/s", (("infrared", 640, 480, 15),), False),
        ("start: colour only 640x480 15/s", (("color", 640, 480, 15),), False),
        ("start: colour + depth 424x240 15/s (small enough for USB 2)",
         (("color", 424, 240, 15), ("depth", 424, 240, 15)), True),
        ("start: infrared + depth 424x240 15/s",
         (("infrared", 424, 240, 15), ("depth", 424, 240, 15)), True),
        ("start: whatever the camera picks by default", (), False),
    ]
    n = 5
    usable, partial = [], []
    for title, streams, playable in variants:
        res = step(n, title, start_code(streams))
        if res["frames"]:
            (usable if playable else partial).append(title[7:])
        n += 1
    res = step(n, "start: depth sensor directly, without a pipeline", STEP_SENSOR_OPEN)
    if res["frames"]:
        partial.append("depth sensor directly")
    n += 1
    if not usable:
        r = step(n, "reset the camera hardware", STEP_RESET, timeout=45)
        n += 1
        if r["status"] == "ok":
            for title, streams, playable in variants[:2]:
                res = step(n, "after the reset, " + title, start_code(streams))
                if res["frames"]:
                    usable.append(title[7:] + " (after a reset)")
                n += 1
    put("SUMMARY")
    if usable:
        put("  The engine can use: " + "; ".join(usable))
    else:
        put("  No start-up gives a picture together with depth.")
    if partial:
        put("  Also delivering pictures: " + "; ".join(partial))
    return _finish(lines, out_path, began, first_crash[0], 0 if usable else 1, echo)


def _finish(lines, out_path, began, crashed_step, code, echo):
    if crashed_step is not None and sys.platform == "darwin":
        echo("looking for the macOS crash report ...")
        try:
            path = newest_crash_report(began)
            if path:
                lines.append("")
                lines.append(f"macOS crash report {path}")
                lines.extend("  " + ln for ln in read_crash_report(path))
                for ln in lines[-(len(lines) - lines.index(f"macOS crash report {path}")):]:
                    echo(ln)
            else:
                lines.append("")
                lines.append("no macOS crash report found (Console > Crash Reports may have one)")
                echo(lines[-1])
        except Exception as e:
            lines.append(f"could not read the macOS crash report: {type(e).__name__}: {e}")
            echo(lines[-1])
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        echo(f"\nSaved as {os.path.abspath(out_path)}")
    except OSError as e:
        echo(f"\ncould not save the report: {e}")
    return code
