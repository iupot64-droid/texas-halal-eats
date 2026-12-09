"""North Indian and South Indian lists (Topu 2026-12-09: "missing North Indian, South Indian
restaurants... not done correctly"). Ranked by real popularity: Bayesian rating with m=1000
reviews at a 4.0 prior, so a place needs both a high rating and many reviews. One branch per brand.

Rules
- Hand-checked identity sets below (a South Indian place = dosa/idli/tiffin/Chettinad/Kongu kitchen).
- Never a Pakistani restaurant (tag or description).
- Halal: pure vegetarian places are fine (no meat); meat places need a halal claim
  (restaurant, certifier, Zabihah or HalalVouch). The add_places default note means no claim -> skipped.
- Needs a real photo and rating >= 3.8 with >= 150 reviews.

  python3 indian.py ../../data.json [--apply]
"""
import json, sys

SOUTH = {
 "dallas": ["kuppanna-plano", "a2b-indian-vegetarian-restaurant-little-elm", "simply-south-frisco",
            "sree-shankara-vilas-plano", "saravanaa-bhavan-irving", "chennai-cafe-frisco",
            "hyderabad-house-fort-worth-fort-worth", "pragathi-tiffins-irving"],
 "houston": ["nagas-south-indian-cuisine-houston", "bonsouth-missouri-city", "kuppanna-s-thiru-kuppusamy-katy",
             "trupthi-houston", "udipi-cafe-houston", "saravanaa-bhavan-houston", "shri-balaji-bhavan-houston",
             "flying-idlis-houston", "simply-south-katy", "kumar-s-houston", "thanjai-houston"],
}
NORTH = {
 "dallas": ["namak-indian-cuisine-dallas", "bikanervala-irving", "haldiram-s-frisco", "urban-tadka-irving",
            "hashtag-india-mckinney", "kashkan-dhaba-express-mckinney", "tabla-the-colony"],
 "houston": ["musaafer-houston", "tandoorish-houston", "turmeric-indian-cuisine-houston", "maharaja-bhog-houston",
             "tandoori-grill-houston", "persis-biryani-indian-grill-houston"],
}
BRAND = {"kuppanna": "kuppanna", "simply-south": "simply-south", "saravanaa": "saravanaa", "hashtag-india": "hashtag"}
NOCLAIM = "Halal status not yet confirmed"
M, PRIOR = 1000, 4.0  # conservative prior: few reviews pull a place toward 4.0, not up

def bayes(p): return (p["r"] * p["rc"] + PRIOR * M) / (p["rc"] + M)
def veg(p): return (p.get("h") or "").startswith("Pure vegetarian")
def brand(pid): return next((b for k, b in BRAND.items() if pid.startswith(k)), pid)

def build(site, sets, label):
    out = {}
    for m, ids in sets.items():
        rows = []
        for pid in ids:
            p = site.get(pid)
            if not p: print("missing", pid); continue
            if "pakistani" in p.get("t", []) or "pakistani" in (p.get("d") or "").lower(): print("skip Pakistani", pid); continue
            if (p.get("h") or "").startswith(NOCLAIM): print("skip no halal claim", pid); continue
            if not p.get("img"): print("skip no photo", pid); continue
            if not p.get("r") or p["r"] < 3.8 or (p.get("rc") or 0) < 150: print("skip rating", pid); continue
            rows.append((bayes(p), p))
        rows.sort(key=lambda x: -x[0]); seen = set(); top = []
        for s, p in rows:
            if brand(p["id"]) in seen: continue
            seen.add(brand(p["id"])); top.append(p)
        print(label, m, [(p["n"], round(bayes(p), 3)) for p in top])
        out[m] = [{"id": p["id"], "why": f"{p['r']} stars from {p['rc']:,} Google reviews, one of the most-reviewed {label} kitchens in {m.title()}."
                   + (" Pure vegetarian." if veg(p) else "")} for p in top[:3]]
    return out

if __name__ == "__main__":
    path = sys.argv[1]; d = json.load(open(path)); site = {p["id"]: p for p in d["places"]}
    south, north = build(site, SOUTH, "South Indian"), build(site, NORTH, "North Indian")
    if "--apply" in sys.argv:
        B = d["best"]["desi"]
        B.pop("Dosa & South Indian", None)
        B["South Indian"] = south; B["North Indian"] = north
        json.dump(d, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
        print("applied")
