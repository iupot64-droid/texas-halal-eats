"""Score Houston dishes from browser-side aggregates (data/houston_agg_*.json).
Two runs: with anti-gaming (trust-weighted P/N, organic share, prompted flag)
and without (raw counts). Plus a +-5% weight sensitivity check."""
import json, math, sys, itertools

W0 = {"volume": .30, "sentiment": .25, "organic": .15, "fame": .15, "overall": .15}
LOCALS = {"bbq": ["meerut"], "nihari": ["aga's", "ashar"], "biryani": ["aga's", "ashar"],
          "karahi": ["aga's"], "chaat": ["bismillah"], "haleem": ["karachi haleem"]}

def rank(D, dish, ag=True, W=W0):
    rows, thin = [], []
    for k, p in D.items():
        a = p["d"].get(dish)
        if not a:
            continue
        ev = a["pr"] + a["co"]
        if ev < 3:
            if a["allm"] >= 100:
                thin.append(p["name"])
            continue
        P, N = (a["P"], a["N"]) if ag else (a["Pr"], a["Nr"])
        n = p.get("n") or 1
        s5 = (p.get("short5") or 0) / n
        bayes = (p["rc"] * p["rating"] + 300 * 4.4) / (p["rc"] + 300)
        r = dict(name=p["name"], pr=a["pr"], co=a["co"], P=P, N=N, allm=a["allm"],
                 sent=(P + 4) / (P + N + 5), raw=a["pr"] / ev,
                 organic=(1 - s5) if ag else 0.5, overall=max(0, min(1, (bayes - 3.5) / 1.5)),
                 mult=1.0, flags=[], ev=ev, s5=round(s5, 2))
        if ag and n >= 30 and s5 >= 0.45:
            r["mult"] *= 0.85; r["flags"].append("prompted?")
        if ev >= 8 and r["raw"] < 0.70:
            r["mult"] *= 0.65; r["flags"].append("mixed recent")
        if ev < 5:
            r["mult"] *= 0.5; r["flags"].append("thin")
        rows.append(r)
    mP = max(math.log1p(r["P"]) for r in rows); mA = max(math.log1p(r["allm"]) for r in rows) or 1
    for r in rows:
        r["score"] = r["mult"] * (W["volume"] * math.log1p(r["P"]) / mP + W["sentiment"] * r["sent"]
                     + W["organic"] * r["organic"] + W["fame"] * math.log1p(r["allm"]) / mA
                     + W["overall"] * r["overall"])
    rows.sort(key=lambda r: -r["score"])
    inst = max(rows + [dict(name=t, allm=0) for t in []], key=lambda r: r["allm"])
    return rows, inst, thin

def pos_of(rows, keys):
    out = []
    for key in keys:
        i = next((i for i, r in enumerate(rows) if key in r["name"].lower()), None)
        out.append(f"{key}:{'#'+str(i+1) if i is not None else 'n/a'}")
    return " ".join(out)

def main(path):
    global LOCALS
    D = json.load(open(path))
    if "dallas" in path:
        LOCALS = {"bbq": ["al-mueed"], "nihari": [], "biryani": [], "karahi": [], "chaat": [], "haleem": []}
    for dish in ["nihari", "biryani", "karahi", "bbq", "chaat", "haleem"]:
        print(f"\n===== {dish.upper()}")
        for ag in (True, False):
            rows, inst, thin = rank(D, dish, ag)
            print(f" [{'WITH' if ag else 'WITHOUT'} anti-gaming]  locals -> {pos_of(rows, LOCALS[dish])}")
            for i, r in enumerate(rows[:5]):
                print(f"  {i+1}. {r['name'][:30]:30} {r['score']:.3f} +{r['pr']}/-{r['co']} "
                      f"short5={r['s5']} allm={r['allm']} {','.join(r['flags'])}")
            if ag:
                print(f"  Institution (most all-time mentions): {inst['name']} ({inst['allm']})")
                if thin: print(f"  Not enough recent review data: {', '.join(thin)}")
        # sensitivity
        tops = set()
        for kk, sgn in itertools.product(W0, (-1, 1)):
            W = dict(W0); W[kk] = max(0, W[kk] + 0.05 * sgn); s = sum(W.values()); W = {a: b / s for a, b in W.items()}
            tops.add(rank(D, dish, True, W)[0][0]["name"])
        print(f"  Sensitivity (+-5% each weight): #1 is {' / '.join(sorted(tops))}")

if __name__ == "__main__":
    main(sys.argv[1])
