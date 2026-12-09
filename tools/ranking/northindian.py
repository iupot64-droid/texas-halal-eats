"""Rank 'North Indian' (butter chicken, tikka masala, paneer, dal makhani, naan...) per city.
Same scoring as the dish lists (score_agg.rank, with anti-gaming). Input: data/northindian_agg_*.json
made by browser_sort_northindian.js. Skips Google listings whose name doesn't match the site
(stale captures), places not tagged Indian, and places that serve alcohol without a halal claim.

  python3 northindian.py data/northindian_agg_DATE.json ../../data.json
"""
import json, re, sys
from score_agg import rank
from photos import same_place

# Google listing names verified by hand to be the same place as the site's entry.
SAME = {"kashkan-dhaba-express-mckinney": "Kashkan Dhaba - a Desi Punjabi Dhaba (Mckinney)"}

def main(agg_path, site_path):
    A = json.load(open(agg_path)); cols = A.pop("_cols")
    site = {p["id"]: p for p in json.load(open(site_path))["places"]}
    by = {"dallas": {}, "houston": {}}
    for k, row in A.items():
        r = dict(zip(cols, row)); p = site.get(k)
        if not p or not (same_place(p["n"], r["name"]) or SAME.get(k) == r["name"]):
            print("skip (name)", k, r["name"]); continue
        if "indian" not in p.get("t", []):
            print("skip (not tagged Indian)", p["n"]); continue
        # Topu 2026-12-09: North Indian = Indian restaurants only, never a Pakistani place.
        if "pakistani" in p.get("t", []) or "pakistani" in (p.get("d") or "").lower():
            print("skip (Pakistani)", p["n"]); continue
        txt = (p["n"] + " " + p.get("d", "")).lower()
        if p.get("b", "unv") == "unv" and re.search(r"\bbar\b|cocktail|wine|beer", txt):
            print("skip (alcohol, no halal claim)", p["n"]); continue
        by[p["m"]][k] = {"name": p["n"], "rating": r["rating"], "rc": r["rc"], "n": r["n"], "short5": r["short5"],
                         "d": {"ni": {"pr": r["pr"], "co": r["co"], "P": r["P"], "N": r["N"], "allm": r["allm"]}}}
    out = {}
    for m, D in by.items():
        rows, _, _ = rank(D, "ni", True)
        ids = {v["name"]: k for k, v in D.items()}
        out[m] = [{"id": ids[r["name"]], "why": f"{r['pr']} North Indian dish compliments, {r['co']} complaint{'s' if r['co'] != 1 else ''} in recent reviews."} for r in rows[:3]]
        print(m, [(r["name"], round(r["score"], 3), r["pr"], r["co"], r["flags"]) for r in rows[:6]])
    return out

if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3]), indent=1, ensure_ascii=False))
