"""Score Buzz from the per-place summary made in the browser (browser_buzz_features.js).

Same rules as buzz.py, applied to summary numbers:
  Trending this week: >= 8 real reviews this week, >= 80% of them 4-5 stars,
    trusted review weight this week >= 1.5x the place's own average week of the
    previous 8 weeks. Score favours lift, volume, positivity, newness.
  Busiest this week (shown only where nothing trends): >= 5 real reviews this
    week, >= 80% 4-5 stars, trusted average >= 4.3, < 15% 1-2 star, no burst.
  New & worth the hype: opened <= 180 days ago, >= 15 trusted reviews in the last
    9 weeks, trusted average >= 4.3, < 15% 1-2 star, >= 3 reviews in the last
    14 days, and no burst of short five-star reviews on one day.
A place is used only if the Google listing name matches the site's name.

  python3 buzz_features.py data/buzz_features_DATE.jsonl ../../data.json opened.json out.json
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date

from buzz_input import opened_days
from photos import same_place

MAX_PER_LIST = 5


def trending(f: dict, age: int | None) -> dict | None:
    if f["real"] < 8 or f["pos"] < 0.8:
        return None
    lift = (f["wkw"] + 1) / (f["basew"] + 1)
    if lift < 1.5 or f["burst"] >= 5 and f["burst"] > f["wk"] / 2:
        return None
    is_new = age is not None and age <= 120
    score = math.log2(lift) * 2 + math.log1p(f["wkw"]) + f["pos"] * 2 + (1.5 if is_new else 0)
    why = (["Just opened"] if is_new else []) + [f"{f['wk']} reviews this week, {lift:.1f}x its usual"]
    if f["dish"]:
        why.append(f"people are raving about the {f['dish']}")
    return {"score": round(score, 3), "why": "; ".join(why), "tag": f"{lift:.1f}x its usual week"}


def hype(f: dict, age: int | None) -> dict | None:
    if age is None or age > 180:
        return None
    if f["tw"] < 15 or f["tavg"] < 4.3 or f["low"] >= 0.15 or f["r14"] < 3 or f["burst"] >= 5 and f["burst"] > f["r14"] / 2:
        return None
    months = max(1, age // 30)
    why = [f"Opened {months} month{'s' if months > 1 else ''} ago",
           f"{f['n63']} reviews in 9 weeks, {f['tavg']:.1f} stars from real diners"]
    if f["dish"]:
        why.append(f"try the {f['dish']}")
    score = f["tavg"] * math.log1p(f["tw"]) * (1 + f["r14"] / 30)
    return {"score": round(score, 3), "why": "; ".join(why), "tag": "New"}


def busy(f: dict, age: int | None) -> dict | None:
    """Busiest this week: shown only where nothing trends. Most real reviews this week, well liked."""
    if f["real"] < 5 or f["pos"] < 0.8 or f["tavg"] < 4.3 or f["low"] >= 0.15:
        return None
    if f["burst"] >= 5 and f["burst"] > f["wk"] / 2:
        return None
    why = f"{f['wk']} reviews this week, {f['tavg']:.1f} stars from real diners"
    if f["dish"]:
        why += f"; people mention the {f['dish']}"
    return {"score": round(f["wkw"] * f["pos"], 3), "why": why, "tag": f"{f['wk']} reviews this week"}


def build(feats: dict, site: dict, opened: dict) -> tuple[dict, list]:
    meta = {p["id"]: p for p in site["places"]}
    out = {"updated": date.today().isoformat(), "trending": {}, "hype": {}, "busy": {}}
    skipped = []
    for key, f in feats.items():
        p = meta.get(key)
        if not p or not f:
            continue
        if not same_place(p["n"], f.get("g") or ""):
            skipped.append((p["n"], f.get("g")))
            continue
        age = opened_days(p, opened)
        for kind, fn in (("trending", trending), ("hype", hype), ("busy", busy)):
            r = fn(f, age)
            if r:
                out[kind].setdefault(p["m"], []).append({"id": key, **r})
    for kind in ("trending", "hype", "busy"):
        for m, L in out[kind].items():
            L.sort(key=lambda x: -x["score"])
            out[kind][m] = [{k: x[k] for k in ("id", "why", "tag")} for x in L[:MAX_PER_LIST * 2]]
    shown = {x["id"] for k in ("trending", "hype") for L in out[k].values() for x in L}
    out["busy"] = {m: [x for x in L if x["id"] not in shown] for m, L in out["busy"].items()}
    return out, skipped


if __name__ == "__main__":
    feats = {}
    for line in open(sys.argv[1]):
        if line.strip():
            k, v = json.loads(line)
            feats[k] = v
    site, opened = (json.load(open(f)) for f in sys.argv[2:4])
    res, skipped = build(feats, site, opened)
    json.dump(res, open(sys.argv[4], "w"), indent=1, ensure_ascii=False)
    names = {p["id"]: p["n"] for p in site["places"]}
    for kind in ("trending", "hype", "busy"):
        for m, L in res[kind].items():
            print(kind, m, [(names[x["id"]], x["tag"]) for x in L])
    print("name mismatch skipped:", len(skipped))
