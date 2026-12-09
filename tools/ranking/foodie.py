"""Rank the Desi foodie lists (paya & nashta, Karachi street food, fried fish, chops & sajji,
Desi Chinese) per city from data/foodie_agg_*.json (browser_sort_foodie.js output).
Same scoring as the dish lists (score_agg.rank, anti-gaming on). Rows from the Houston store
are keyed by Google place id, so they are matched to the site by name. Each pick needs >= 3 compliments
and at least twice as many compliments as complaints; a list needs 2 picks and one with >= 5
compliments, else it is held (too thin to call).

  python3 foodie.py data/foodie_agg_DATE.json ../../data.json > out.json
"""
import json, sys
from score_agg import rank
from photos import same_place

DISHES = {"paya": "paya", "streetfood": "street food", "fish": "fried fish", "chops": "chops & sajji", "desichinese": "Desi Chinese"}

def main(agg, sitep):
    A = json.load(open(agg)); P = json.load(open(sitep))["places"]
    site = {p["id"]: p for p in P}
    rows = {}
    for key, (name, rating, rc, n, s5, d) in A.items():
        store, k = key.split("|", 1)
        p = site.get(k)
        if p is None:  # Houston store: match by name
            c = [q for q in P if q["m"] == "houston" and same_place(q["n"], name)]
            c = [q for q in c if q.get("rc") and abs(q["rc"] - rc) <= 0.15 * max(rc, 1)]  # same listing: review count close
            p = min(c, key=lambda q: abs(q["rc"] - rc)) if c else None
        if p is None or not same_place(p["n"], name):
            print("skip", key, name, file=sys.stderr); continue
        rows[p["id"]] = (p, dict(name=p["n"], rating=rating, rc=rc, n=n, short5=s5,
                         d={x: dict(pr=v[0], co=v[1], P=v[2], N=v[3], allm=v[4]) for x, v in d.items()}))
    out = {}
    for dish, label in DISHES.items():
        out[dish] = {}
        for m in ("dallas", "houston"):
            D = {k: r for k, (p, r) in rows.items() if p["m"] == m}
            if not any(dish in r["d"] for r in D.values()):
                continue
            R, _, _ = rank(D, dish, True)
            R = [r for r in R if r["pr"] >= 3 and r["pr"] >= 2 * r["co"] and "mixed recent" not in r["flags"]][:3]
            ids = {r["name"]: k for k, r in D.items()}
            print(dish, m, [(r["name"], r["pr"], r["co"], round(r["score"], 3)) for r in R], file=sys.stderr)
            if len(R) >= 2 and max(r["pr"] for r in R) >= 5:
                out[dish][m] = [{"id": ids[r["name"]], "why": f"{r['pr']} {label} compliment{'s' if r['pr'] != 1 else ''}, {r['co']} complaint{'s' if r['co'] != 1 else ''} in recent reviews."} for r in R]
    return out

if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3]), indent=1, ensure_ascii=False))
