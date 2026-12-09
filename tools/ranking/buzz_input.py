"""Turn the Buzz baseline export from the browser into buzz.py input, then
write the site's buzz.json.

Browser export (one line per place, from browser_buzz_export.js):
  {key: {name, B: [[daysAgo, stars, reviewerCount, textLength], ...],
         T: [{d, s, rc, t}, ...]}}   # T = text of newest reviews from the last 14 days
Rows in B without text in T get a placeholder text of the same length, so the
trust weighting still sees short five-star blurbs and burner accounts.

  python3 buzz_input.py data/buzz_YYYY-MM-DD.jsonl ../../data.json opened.json ../../buzz.json
"""
from __future__ import annotations

import json
import sys
from datetime import date

from buzz import new_and_legit, weekly_buzz


def opened_days(p: dict, opened: dict) -> int | None:
    """opened.json: {id: {opened: "YYYY-MM"}} or _names {"Name|City" or "Name": "YYYY-MM"}."""
    ym = (opened.get(p["id"]) or {}).get("opened") if isinstance(opened.get(p["id"]), dict) else None
    if not ym:
        for k, v in (opened.get("_names") or {}).items():
            name, _, city = k.partition("|")
            if name.lower() in p["n"].lower() and (not city or city.lower() == p["city"].lower()):
                ym = v
                break
    if not ym:
        return None
    y, m = map(int, ym.split("-")[:2])
    return (date.today() - date(y, m, 15)).days


def to_places(export: dict, site: dict, opened: dict) -> dict:
    meta = {p["id"]: p for p in site["places"]}
    out = {}
    for key, v in export.items():
        p = meta.get(key)
        if not p or v.get("err") or not v.get("B"):
            continue
        texts: dict = {}
        for r in v.get("T") or []:
            texts.setdefault((r["d"], r["s"], r.get("rc")), []).append(r["t"])
        R = []
        for d, s, rc, ln in v["B"]:
            pool = texts.get((d, s, rc))
            t = pool.pop() if pool else "x" * ln
            R.append({"d": d, "s": s, "rc": rc, "t": t})
        out[key] = {"name": p["n"], "city": p["m"], "g": p.get("g") or "desi",
                    "opened_days": opened_days(p, opened), "R": R}
    return out


def build(export: dict, site: dict, opened: dict) -> dict:
    places = to_places(export, site, opened)
    trend = weekly_buzz(places)
    hype = new_and_legit(places)
    fmt = lambda L, tag: [{"id": x["key"], "why": x["why"], "tag": tag(x)} for x in L]
    return {
        "updated": date.today().isoformat(),
        "trending": {c: fmt(L, lambda x: f"{x['lift']:.1f}x its usual") for c, L in trend.items()},
        "hype": {c: fmt(L, lambda x: "New") for c, L in hype.items()},
    }


if __name__ == "__main__":
    export = {}
    for line in open(sys.argv[1]):  # JSON lines: [key, record or null]
        if line.strip():
            k, v = json.loads(line)
            export[k] = v or {"err": "not collected"}
    site, opened = (json.load(open(f)) for f in sys.argv[2:4])
    res = build(export, site, opened)
    json.dump(res, open(sys.argv[4], "w"), indent=1)
    for kind in ("trending", "hype"):
        for c, L in res[kind].items():
            print(kind, c, [x["id"] for x in L])
