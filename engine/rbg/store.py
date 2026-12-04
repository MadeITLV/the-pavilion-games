"""Profiles and high scores, in one small SQLite file on this computer."""
import datetime as _dt
import json
import os
import shutil
import sqlite3
import time
from .frames import MEASURE_KEYS
from .lock import signature_distance, color_distance

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles(
  id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
  height REAL, shoulder_w REAL, torso REAL, leg REAL, arm REAL,
  visits INTEGER DEFAULT 1,
  color TEXT, color_at REAL, first_seen REAL, last_seen REAL);
CREATE TABLE IF NOT EXISTS rounds(
  id INTEGER PRIMARY KEY, game TEXT NOT NULL, rules INTEGER NOT NULL,
  mode TEXT NOT NULL, profile_id INTEGER, name TEXT,
  score INTEGER NOT NULL, detail TEXT, title TEXT,
  played_at REAL NOT NULL, duration REAL, seed INTEGER);
CREATE INDEX IF NOT EXISTS rounds_board ON rounds(game, rules, mode, score);
CREATE TABLE IF NOT EXISTS skill(
  profile_id INTEGER NOT NULL, game TEXT NOT NULL, rules INTEGER NOT NULL,
  level REAL NOT NULL, rounds INTEGER DEFAULT 1, updated REAL,
  PRIMARY KEY(profile_id, game, rules));
"""
RENAMED = {"uz-kortockam": "skvakika"}     # old game id: new one, so old scores follow a rename
NAME_MAX = 8
COLOR_FRESH = 12 * 3600          # clothing colour only helps on the same day


class Store:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.data_dir = data_dir
        self.path = os.path.join(data_dir, "rbg.sqlite")
        self._backup(data_dir)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        for old, new in RENAMED.items():
            self.db.execute("UPDATE rounds SET game=? WHERE game=?", (new, old))
            self.db.execute("UPDATE OR IGNORE skill SET game=? WHERE game=?", (new, old))
        self.db.commit()

    def _backup(self, data_dir):
        if not os.path.exists(self.path):
            return
        bdir = os.path.join(data_dir, "backup")
        os.makedirs(bdir, exist_ok=True)
        dst = os.path.join(bdir, f"rbg-{_dt.date.today():%Y%m%d}.sqlite")
        if not os.path.exists(dst):
            shutil.copy2(self.path, dst)

    def close(self):
        self.db.close()

    # ---- profiles ------------------------------------------------------
    def profile(self, pid):
        return self.db.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()

    def profile_by_name(self, name):
        return self.db.execute("SELECT * FROM profiles WHERE name=?", (name,)).fetchone()

    def match(self, m, color=None, now=None, limit=3):
        """Saved profiles that could be this body, closest first: [(row, distance)].
        Under 1.0 is a possible match; the caller decides how sure that is."""
        now = now or time.time()
        out = []
        for row in self.db.execute("SELECT * FROM profiles"):
            if row["height"] is None:
                continue
            d = signature_distance(m, {k: row[k] for k in MEASURE_KEYS})
            if color and row["color"] and now - (row["color_at"] or 0) < COLOR_FRESH:
                cd = color_distance(color, json.loads(row["color"]))
                d = d * 0.7 + cd * 3.0
            if d < 1.0:
                out.append((row, d))
        out.sort(key=lambda x: x[1])
        return out[:limit]

    def create_profile(self, name, m, color=None, now=None):
        now = now or time.time()
        cur = self.db.execute(
            "INSERT INTO profiles(name,height,shoulder_w,torso,leg,arm,color,color_at,first_seen,last_seen)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (name, *(m[k] for k in MEASURE_KEYS), json.dumps(list(color)) if color else None,
             now if color else None, now, now))
        self.db.commit()
        return cur.lastrowid

    def seen(self, pid, m, color=None, now=None):
        """A confirmed visit: fold today's measures into the running average."""
        now = now or time.time()
        row = self.profile(pid)
        if row is None:
            return
        n = row["visits"] or 1
        vals = [m[k] if row[k] is None else (row[k] * n + m[k]) / (n + 1) for k in MEASURE_KEYS]
        self.db.execute(
            "UPDATE profiles SET height=?,shoulder_w=?,torso=?,leg=?,arm=?,visits=?,last_seen=?,"
            "color=COALESCE(?,color),color_at=COALESCE(?,color_at) WHERE id=?",
            (*vals, n + 1, now, json.dumps(list(color)) if color else None,
             now if color else None, pid))
        self.db.commit()

    def forget(self, pid):
        """Delete a profile and every score saved under it."""
        self.db.execute("DELETE FROM rounds WHERE profile_id=?", (pid,))
        self.db.execute("DELETE FROM skill WHERE profile_id=?", (pid,))
        from . import demo
        demo.forget(self.data_dir, pid)      # and the tapes that show their body
        self.db.execute("DELETE FROM profiles WHERE id=?", (pid,))
        self.db.commit()

    # ---- rounds and boards ---------------------------------------------
    def add_round(self, game, rules, mode, score, profile_id=None, name=None,
                  detail=None, title=None, duration=None, seed=None, now=None):
        cur = self.db.execute(
            "INSERT INTO rounds(game,rules,mode,profile_id,name,score,detail,title,played_at,duration,seed)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (game, rules, mode, profile_id, name, int(score),
             json.dumps(detail or {}, ensure_ascii=False), title, now or time.time(), duration, seed))
        self.db.commit()
        return cur.lastrowid

    def claim_round(self, round_id, profile_id, name):
        """A guest took a name: put their round on the board."""
        self.db.execute("UPDATE rounds SET profile_id=?, name=? WHERE id=?",
                        (profile_id, name, round_id))
        self.db.commit()

    def play_counts(self, since=None):
        """{game id: rounds played}, from since (epoch seconds) on if given."""
        rows = self.db.execute("SELECT game, COUNT(*) AS n FROM rounds WHERE played_at>=? GROUP BY game",
                               (since or 0,)).fetchall()
        return {r["game"]: r["n"] for r in rows}

    def board(self, game, rules, mode="1p", limit=10, since=None):
        """Top named scores, best first; ties go to the earlier score.
        since (epoch seconds) keeps only rounds played from then on, e.g. today."""
        return self.db.execute(
            "SELECT * FROM rounds WHERE game=? AND rules=? AND mode=? AND name IS NOT NULL"
            " AND played_at>=? ORDER BY score DESC, played_at ASC LIMIT ?",
            (game, rules, mode, since or 0, limit)).fetchall()

    def record(self, game, rules, mode="1p"):
        b = self.board(game, rules, mode, 1)
        return b[0]["score"] if b else None

    def personal_best(self, profile_id, game, rules, mode="1p"):
        if profile_id is None:
            return None
        r = self.db.execute(
            "SELECT MAX(score) AS s FROM rounds WHERE profile_id=? AND game=? AND rules=? AND mode=?",
            (profile_id, game, rules, mode)).fetchone()
        return r["s"]

    def place(self, round_id):
        """1-based place this round holds (or would hold) among named scores."""
        r = self.db.execute("SELECT * FROM rounds WHERE id=?", (round_id,)).fetchone()
        n = self.db.execute(
            "SELECT COUNT(*) AS n FROM rounds WHERE game=? AND rules=? AND mode=? AND name IS NOT NULL"
            " AND id<>? AND (score>? OR (score=? AND played_at<?))",
            (r["game"], r["rules"], r["mode"], round_id, r["score"], r["score"], r["played_at"])
        ).fetchone()["n"]
        return n + 1

    # ---- difficulty a player ended on (see flow.py) ----------------------
    def skill(self, profile_id, game, rules):
        if profile_id is None:
            return None
        r = self.db.execute("SELECT level FROM skill WHERE profile_id=? AND game=? AND rules=?",
                            (profile_id, game, rules)).fetchone()
        return r["level"] if r else None

    def set_skill(self, profile_id, game, rules, level, now=None):
        """Blend this round's ending level into what is remembered."""
        if profile_id is None:
            return
        old = self.skill(profile_id, game, rules)
        level = level if old is None else old * 0.4 + level * 0.6
        self.db.execute(
            "INSERT INTO skill(profile_id,game,rules,level,rounds,updated) VALUES(?,?,?,?,1,?)"
            " ON CONFLICT(profile_id,game,rules) DO UPDATE SET level=excluded.level,"
            " rounds=rounds+1, updated=excluded.updated",
            (profile_id, game, rules, float(level), now or time.time()))
        self.db.commit()
