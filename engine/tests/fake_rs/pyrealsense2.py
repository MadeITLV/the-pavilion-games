"""A stand-in for pyrealsense2, for the tests. FAKE_RS picks how it misbehaves:
ok, colour-crash (dies when a colour stream starts), crash (dies on any start),
none (no camera)."""
import os
import signal
import types

HOW = os.environ.get("FAKE_RS", "ok")
__version__ = "0.0-fake"
stream = types.SimpleNamespace(color="color", depth="depth", infrared="infrared")
format = types.SimpleNamespace(bgr8="bgr8", z16="z16", y8="y8")
log_severity = types.SimpleNamespace(debug=0)
camera_info = types.SimpleNamespace(name="name", serial_number="serial_number",
                                    firmware_version="firmware_version",
                                    usb_type_descriptor="usb_type_descriptor")


def log_to_file(level, path):
    open(path, "w").write("fake library log\n")


class _Dev:
    def supports(self, key):
        return True

    def get_info(self, key):
        return {"name": "Fake D435", "usb_type_descriptor": "3.2"}.get(key, "1")

    def query_sensors(self):
        return []

    def hardware_reset(self):
        pass


class context:
    def query_devices(self):
        return [] if HOW == "none" else [_Dev()]


class config:
    def __init__(self):
        self.streams = []

    def enable_stream(self, kind, *a):
        self.streams.append(kind)


class pipeline:
    def start(self, cfg=None):
        kinds = cfg.streams if cfg else ["color", "depth"]
        if HOW == "none":
            raise RuntimeError("No device connected")
        if HOW == "crash" or (HOW == "colour-crash" and "color" in kinds):
            os.kill(os.getpid(), signal.SIGSEGV)
        return types.SimpleNamespace(get_streams=lambda: kinds)

    def wait_for_frames(self, ms=5000):
        return object()

    def stop(self):
        if HOW == "stop-crash":
            os.kill(os.getpid(), signal.SIGSEGV)
