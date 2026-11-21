#!/usr/bin/env python3
"""What happened at the cabinet: numbers from the play journal in data/log.

    uv run engine/tools/stats.py                 everything on record
    uv run engine/tools/stats.py --days 7        the last seven days with play
    uv run engine/tools/stats.py --data FOLDER

Which games are chosen, how long a round and a visit last, how many rounds end
early, how busy each hour is. Use it to decide which game to tune next.
"""
import argparse
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.dirname(HERE)
sys.path.insert(0, ENGINE)

from rbg.journal import read          # noqa: E402


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0.0


def summarize(lines):
    games = {}
    visits, visit_start, rounds_in_visit = [], None, 0
    per_visit = []
    hours = {}
    days = set()
    idle_outs = crashes = errors = 0
    for ln in lines:
        e = ln.get("e")
        when = dt.datetime.fromtimestamp(ln.get("at", 0))
        if e == "registered" and not ln.get("slot"):
            visit_start, rounds_in_visit = ln["at"], 0
        elif e == "released" and not ln.get("slot"):
            if visit_start is not None:
                visits.append(ln["at"] - visit_start)
                per_visit.append(rounds_in_visit)
            visit_start = None
        elif e == "round":
            g = games.setdefault(ln["game"], {"started": 0, "ended": 0, "early": 0, "dropped": 0,
                                              "secs": [], "scores": [], "two": 0, "child": 0,
                                              "crowd": [], "flow": []})
            g["started"] += 1
            rounds_in_visit += 1
            hours[when.hour] = hours.get(when.hour, 0) + 1
            days.add(when.date())
        elif e in ("result", "dropped") and ln.get("game") in games:
            g = games[ln["game"]]
            if e == "dropped":
                g["dropped"] += 1
                continue
            g["ended"] += 1
            g["early"] += bool(ln.get("early"))
            g["secs"].append(ln.get("t_round", 0.0))
            g["scores"].append(ln.get("score", 0))
            g["two"] += ln.get("mode") == "2p"
            g["child"] += bool(ln.get("child"))
            g["crowd"].append(ln.get("crowd", 0))
            if "flow" in ln:
                g["flow"].append(ln["flow"])
        elif e == "idle_out":
            idle_outs += 1
        elif e == "crash":
            crashes += 1
        elif e == "error":
            errors += 1
    return {"games": games, "visits": visits, "per_visit": per_visit, "hours": hours,
            "days": len(days), "idle_outs": idle_outs, "crashes": crashes, "errors": errors}


def report(s, out=print):
    total = sum(g["started"] for g in s["games"].values())
    out(f"{total} rounds on {s['days']} day(s), {len(s['visits'])} visits")
    if s["visits"]:
        out(f"a visit: {median(s['visits']) / 60:.1f} min usually, {mean(s['per_visit']):.1f} rounds; "
            f"{s['idle_outs']} ended by standing idle")
    if s["crashes"] or s["errors"]:
        out(f"trouble: {s['crashes']} crash(es), {s['errors']} game error(s). See data/crash.log")
    if not total:
        return
    out("")
    out(f"{'game':20} {'rounds':>6} {'share':>6} {'round s':>8} {'early':>6} {'two pl.':>7} "
        f"{'child':>6} {'crowd':>6} {'flow':>5} {'top score':>10}")
    for name, g in sorted(s["games"].items(), key=lambda x: -x[1]["started"]):
        n = max(1, g["ended"])
        early = g["early"] + g["dropped"]
        out(f"{name:20} {g['started']:>6} {100 * g['started'] / total:>5.0f}% {median(g['secs']):>8.0f} "
            f"{100 * early / max(1, g['started']):>5.0f}% {100 * g['two'] / n:>6.0f}% "
            f"{100 * g['child'] / n:>5.0f}% {mean(g['crowd']):>6.1f} "
            f"{mean(g['flow']):>5.2f} {max(g['scores'], default=0):>10}")
    out("")
    out("early: the player walked off before the end. flow: the difficulty rounds ended on")
    out("(0 gentle, 1 hard; blank columns mean the game does not use the dial).")
    if s["hours"]:
        top = max(s["hours"].values())
        out("")
        out("rounds by hour of the day:")
        for h in range(min(s["hours"]), max(s["hours"]) + 1):
            n = s["hours"].get(h, 0)
            out(f"  {h:02d}:00 {'#' * round(30 * n / top):30} {n}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=os.path.join(os.path.dirname(ENGINE), "data"))
    ap.add_argument("--days", type=int, default=None, help="only the newest N days on record")
    a = ap.parse_args(argv)
    lines = read(a.data, a.days)
    if not lines:
        print(f"no journal in {os.path.join(a.data, 'log')} yet: it fills as people play")
        return 0
    report(summarize(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
