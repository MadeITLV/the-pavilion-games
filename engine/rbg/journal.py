"""The journal: one line per thing that happened, in data/log/YYYY-MM-DD.jsonl.

Someone joined, a round began, how it ended, someone walked off. No pictures and
no skeletons, only events, so a week of an installation is a few hundred
kilobytes. `engine/tools/stats.py` turns it into numbers: which games are played,
for how long, how many rounds end early.
"""
import datetime as _dt
import json
import os
import time


class Journal:
    def __init__(self, data_dir, enabled=True):
        self.dir = os.path.join(data_dir, "log")
        self.enabled = enabled
        self._day, self._f = None, None

    def write(self, kind, **data):
        if not self.enabled:
            return
        now = time.time()
        day = _dt.date.fromtimestamp(now).isoformat()
        try:
            if day != self._day:
                self.close()
                os.makedirs(self.dir, exist_ok=True)
                self._f = open(os.path.join(self.dir, day + ".jsonl"), "a", encoding="utf-8")
                self._day = day
            self._f.write(json.dumps({"at": round(now, 2), "e": kind, **data},
                                     ensure_ascii=False, separators=(",", ":")) + "\n")
            self._f.flush()
        except OSError:
            self.enabled = False            # a full or read-only disk must not stop the games

    def close(self):
        if self._f is not None:
            try:
                self._f.close()
            except OSError:
                pass
        self._f = None


def read(data_dir, days=None):
    """Every journal line, oldest first. days: only the newest N files."""
    folder = os.path.join(data_dir, "log")
    if not os.path.isdir(folder):
        return []
    names = sorted(n for n in os.listdir(folder) if n.endswith(".jsonl"))
    if days:
        names = names[-days:]
    out = []
    for n in names:
        with open(os.path.join(folder, n), encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out
