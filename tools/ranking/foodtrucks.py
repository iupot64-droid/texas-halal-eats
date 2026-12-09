"""Food trucks list (Topu 2026-12-09: "an option for food trucks, desi and halal").

Trucks are hand-verified on Google Maps (name says food truck, Maps category is
mobile/food truck, or the place's own description says truck). Ranked by
Bayesian rating (m=300, prior 4.4) so a 5.0 with 60 reviews doesn't beat a 4.8
with 700. A truck needs rating >= 4.3. Top 3 per city; a list needs 2 trucks.

  python3 tools/ranking/foodtrucks.py data.json          # print
  python3 tools/ranking/foodtrucks.py data.json --apply  # write best.*["Food trucks"]
"""
import json, sys

TRUCKS = [
    # Dallas desi
    "lokal-eatz-irving", "halal-mother-truckers-dallas-area", "kashkan-dhaba-express-mckinney",
    # Houston desi
    "kafe-karachi-kafe-carachi-food-truck-richmond", "halal-fusionz-spring", "keamari-sea-food-sugar-land",
    "peshawar-grill-houston", "karachi-haleem-sugar-land",
    # Houston Middle Eastern
    "almankal-grill-food-truck-houston", "abutair-kunafa-houston", "gourmandize-houston", "loaded-pitas-richmond",
]
NOTE = {
    "karachi-haleem-sugar-land": "locals' pick for haleem",
    "gourmandize-houston": "locals' pick for beef kabob over rice",
    "loaded-pitas-richmond": "locals' pick for chargrilled chicken",
    "almankal-grill-food-truck-houston": "locals' pick for grilled skewers",
    "halal-mother-truckers-dallas-area": "Pakistani Tex-Mex tacos; check its socials for today's spot",
    "abutair-kunafa-houston": "kunafa made to order",
    "keamari-sea-food-sugar-land": "Karachi-style fried fish",
}
# Where the truck parks (verified on Google Maps / local guides, 2026-12-09).
SPOT = {
    # Named desi truck parks ("colonies"): Boat Basin (Beechnut, Houston), Moosa Colony (Hwy 6, Sugar Land).
    "peshawar-grill-houston": "Boat Basin truck park (Beechnut, Houston)",
    "karachi-haleem-sugar-land": "Moosa Colony truck park (Hwy 6, Sugar Land)",
    # Not in a named park: say where it parks.
    "keamari-sea-food-sugar-land": "FM 1464 truck lot, Sugar Land (no park name)",
    "almankal-grill-food-truck-houston": "Hwy 6 truck lot, Sugar Land (no park name)",
    "kafe-karachi-kafe-carachi-food-truck-richmond": "stand-alone on FM 1464, Richmond",
    "abutair-kunafa-houston": "stand-alone on Westheimer near Gessner",
    "gourmandize-houston": "stand-alone on Richmond Ave near Chimney Rock",
    "loaded-pitas-richmond": "stand-alone on W Bellfort, Richmond",
    "halal-fusionz-spring": "stand-alone on Spring Valley Rd, Farmers Branch",
    "lokal-eatz-irving": "stand-alone on N Belt Line Rd, Irving",
    "kashkan-dhaba-express-mckinney": "stand-alone on N Custer Rd, McKinney",
    "halal-mother-truckers-dallas-area": "no fixed spot; moves around DFW",
}

def bayes(p, m=300, prior=4.4):
    return (p["r"] * p["rc"] + prior * m) / (p["rc"] + m)

def build(d):
    P = {p["id"]: p for p in d["places"]}
    missing = [t for t in TRUCKS if t not in P]
    assert not missing, f"not in data.json: {missing}"
    out = {}
    for g in ("desi", "me"):
        for metro in ("dallas", "houston"):
            c = [P[t] for t in TRUCKS if P[t]["g"] == g and P[t]["m"] == metro and (P[t].get("r") or 0) >= 4.3 and P[t].get("rc")]
            c.sort(key=bayes, reverse=True)
            c = c[:3]
            if len(c) < 2:
                continue
            out.setdefault(g, {})[metro] = [
                {"id": p["id"], "why": f"Spot: {SPOT.get(p['id'], 'ask the truck')}. {p['r']} stars from {p['rc']} Google reviews" + (f"; {NOTE[p['id']]}." if p["id"] in NOTE else ".")}
                for p in c]
    return out

if __name__ == "__main__":
    d = json.load(open(sys.argv[1]))
    out = build(d)
    print(json.dumps(out, indent=1, ensure_ascii=False))
    if "--apply" in sys.argv:
        for g, L in out.items():
            d["best"].setdefault(g, {})["Food trucks"] = L
        json.dump(d, open(sys.argv[1], "w"), ensure_ascii=False, separators=(",", ":"))
