"""Late-night list: places open past midnight (Topu 2026-12-09).

Hours come from Google Maps (data/latenight_DATE.json, collected in Topu's
Chrome). A place qualifies if it's open until at least 12 AM on 5+ nights
and until at least 1 AM on both Friday and Saturday. Rating >= 4.2.
Ranked by Bayesian rating (m=300, prior 4.4). Top 3 per city; a list needs 2.

  python3 tools/ranking/latenight.py data/latenight_2026-12-09.json data.json [--apply]
"""
import json, sys

def fmt(h):
    if h >= 4: return "4 AM or later"
    hh, mm = int(h), round((h % 1) * 60)
    return f"{hh or 12}{':%02d' % mm if mm else ''} AM"

def build(rows, d):
    P = {p["id"]: p for p in d["places"]}
    c = {}
    for pid, _ph, s in rows:
        p = P.get(pid)
        if not p or not p.get("r") or p["r"] < 4.2: continue
        v = [None if x in "-e" else float(x) for x in s.split(",")]
        late = [x for x in v if x is not None]
        if len(late) < 5 or (v[4] or 0) < 1 or (v[5] or 0) < 1: continue
        b = (p["r"] * p["rc"] + 4.4 * 300) / (p["rc"] + 300)
        c.setdefault((p["g"], p["m"]), []).append((b, p, v))
    out = {}
    for (g, m), L in c.items():
        L.sort(key=lambda x: -x[0])
        if len(L) < 2: continue
        out.setdefault(g, {})[m] = [{"id": p["id"], "why": f"Open until {fmt(min(x for x in v if x is not None))} most nights, {fmt(max(v[4], v[5]))} on weekends; {p['r']} stars from {p['rc']} Google reviews."
                                     if min(x for x in v if x is not None) != max(v[4], v[5]) else
                                     f"Open until {fmt(v[4])} every night it's open; {p['r']} stars from {p['rc']} Google reviews."} for _, p, v in L[:3]]
    return out

if __name__ == "__main__":
    rows = json.load(open(sys.argv[1]))["rows"]
    d = json.load(open(sys.argv[2]))
    out = build(rows, d)
    print(json.dumps(out, indent=1, ensure_ascii=False))
    if "--apply" in sys.argv:
        for g, L in out.items():
            d["best"].setdefault(g, {})["Late-night eats"] = L
        json.dump(d, open(sys.argv[2], "w"), ensure_ascii=False, separators=(",", ":"))
