"""Record bodies frames to a file and play them back, so games and detectors
can be worked on without a camera."""
import json
from . import Source
from ..frames import BodiesFrame


class Recorder:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")

    def write(self, frame):
        self.f.write(json.dumps(frame.to_json(), separators=(",", ":")) + "\n")

    def close(self):
        self.f.close()


class ReplaySource(Source):
    name = "replay"

    def __init__(self, path, loop=True):
        with open(path, encoding="utf-8") as f:
            self.frames = [BodiesFrame.from_json(json.loads(line)) for line in f if line.strip()]
        if not self.frames:
            raise ValueError(f"{path}: no frames")
        self.loop = loop
        self.i = 0
        self.t0 = None
        self.shift = 0.0

    def poll(self, now):
        if self.t0 is None:
            self.t0 = now - self.frames[0].t
        out = []
        while True:
            if self.i >= len(self.frames):
                if not self.loop:
                    break
                span = self.frames[-1].t - self.frames[0].t + 1 / 30
                self.shift += span
                self.i = 0
            fr = self.frames[self.i]
            if fr.t + self.shift + self.t0 > now:
                break
            out.append(BodiesFrame(fr.t + self.shift + self.t0, fr.bodies))
            self.i += 1
            if len(out) > 8:
                break
        return out
