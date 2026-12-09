"""Dish ranking engine v3 for Texas Halal Eats.

Input: reviews.json, one entry per restaurant:
    {key: {name, rating, rc, n, span, avg, short5,
           R: [{d: days_ago, s: stars, rc: reviewer_review_count, t: text}],
           chips: "nihari, mentioned in 497 reviews;..."}}
R holds the restaurant's reviews from the last ~6 months that mention any
dish word. n / short5 / avg describe all reviews in the same window.

For each dish and metro it produces three awards:
    best_now     strongest recent, trustworthy dish praise
    institution  long-time reputation (all-time mentions + guides)
    best_value   well-liked dish that reviewers call a good deal

Run:  python3 dish_engine.py reviews.json guides.json [--no-anti-gaming]
"""

from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime, timedelta

from anti_gaming import CHICAGO, score_review_authenticity, strip_brand_from_text

DISHES = {
    "nihari": r"ni+ha+ri|nehari|nalli|nali\b",
    "biryani": r"biry?ani|biriyani|briyani|biriani",
    "karahi": r"karahi|karhai|kadai|karai|kadhai",
    "bbq": r"\bbbq\b|barbe?cue|seekh|kabab|kebab|kabob|\bboti\b|tikka|gola|bihari|malai",
    "chaat": r"chaat|\bchat\b|pani ?puri|dahi puri|\bbhel|gappa|bhalla|papri|papdi",
    "haleem": r"haleem|daleem",
}

# Dish-specific detail words (from Gemini's lexicon idea). A review that talks
# about nalli, shorba or char is about the food, not a QR-code blurb.
DETAIL = {
    "nihari": r"nalli|marrow|shorba|gravy|shank|ginger|adrak|green chil|lemon|kulcha|naan|taftan|sheermal|masala|spice",
    "biryani": r"rice|chawal|aloo|potato|raita|masala|spice|basmati|layer|meat|boti|aroma|saffron",
    "karahi": r"gravy|tomato|ginger|green chil|ghee|masala|naan|mutton|goat|chicken|spice|butter",
    "bbq": r"char|smok|grill|marinat|juicy|tender|coal|seekh|boti|chutney|raita|naan|spice",
    "chaat": r"chutney|tamarind|imli|yogurt|dahi|crisp|crunch|chickpea|chana|sev|potato|spice|tangy",
    "haleem": r"lentil|daal|wheat|shredded|fried onion|ginger|lemon|thick|spice|naan|masala|garnish",
}

POS = re.compile(
    r"\b(best|amazing|delicious|excellent|great|good|love|loved|tender|flavou?rful|perfect|"
    r"fantastic|awesome|tasty|yummy|authentic|must try|on point|rich|juicy|soft|fresh|"
    r"recommend|favou?rite|incredible|outstanding|superb|bomb|fire|top notch|spot on|"
    r"well cooked|melt|phenomenal|legit|solid|wow|hit the spot|addictive)\b", re.I)
NEG = re.compile(
    r"\b(bland|tough|chewy|cold|too salty|salty|oily|greasy|bad|worst|disappoint\w*|"
    r"not good|wasn'?t good|not great|wasn'?t great|stale|overpriced|dry|watery|tasteless|"
    r"no flavou?r|lacked|lacking|rubbery|burnt|undercooked|sick|food poisoning|smell\w*|"
    r"not fresh|mediocre|average|meh|nothing special|not worth|small portion|hard|"
    r"not the same|used to be|went downhill|gone downhill|horrible|terrible|awful|"
    r"inedible|too much oil|too spicy|not like before)\b", re.I)
VALUE = re.compile(r"\b(deal|price[sd]?|cheap|affordable|value|worth it|budget|\$\d+|for \d+ dollars|2 for)\b", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?\n])\s+|\s+(?:but|however|though)\s+", re.I)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=CHICAGO)
HALF_LIFE_DAYS = 90


def classify(text: str, dish_rx: re.Pattern, stars: int) -> tuple[str, bool]:
    """Return (label, value_mention) for one review and one dish.

    label: praise | complaint | mention | none
    Only sentences that name the dish are read. A review naming several
    dishes in one sentence still counts, as most desi reviews do that.
    """
    hits = [s for s in SENT_SPLIT.split(text) if s and dish_rx.search(s)]
    if not hits:
        return "none", False
    pos = sum(len(POS.findall(s)) for s in hits)
    neg = sum(len(NEG.findall(s)) for s in hits)
    val = any(VALUE.search(s) for s in hits)
    if neg > pos:
        return "complaint", val
    if pos > neg:
        return "praise", val
    if stars >= 4:
        return "praise", val
    if stars and stars <= 2:
        return "complaint", val
    return "mention", val


def chip_count(chips: str, rx: re.Pattern) -> int:
    total = 0
    for c in (chips or "").split(";"):
        m = re.match(r"(.+), mentioned in ([\d,]+) review", c.strip())
        if m and rx.search(m.group(1)):
            total += int(m.group(2).replace(",", ""))
    return total


def reviewer_forensics(places: dict) -> dict:
    """Reviewers who post many reviews across our candidate restaurants inside
    14 days look like a review ring (Gemini idea). Needs reviewer id "u" on
    each review; returns {reviewer_id: multiplier}."""
    seen: dict = {}
    for p in places.values():
        for r in p.get("R") or []:
            if r.get("u"):
                seen.setdefault(r["u"], []).append(r["d"])
    out = {}
    for u, days in seen.items():
        days.sort()
        best = left = 0
        for right in range(len(days)):
            while days[right] - days[left] > 14:
                left += 1
            best = max(best, right - left + 1)
        out[u] = 0.25 if best >= 5 else 0.6 if best >= 3 else 1.0
    return out


def traffic_check(p: dict, recent30: int) -> tuple[float, list]:
    """Cross-check review pace against Google Popular Times when we have it
    (field "pt": {graph: bool, dwell_min: int}). Google often hides the graph,
    so a missing graph alone is never penalised."""
    pt = p.get("pt")
    if not pt:
        return 1.0, []
    if pt.get("dwell_min") is not None and pt["dwell_min"] < 15 and recent30 >= 40:
        return 0.85, ["short_visits_heavy_reviews"]
    return 1.0, []


def evaluate(places: dict, guides: dict, anti_gaming: bool = True,
             weights: dict | None = None) -> dict:
    reviewer_mult = reviewer_forensics(places) if anti_gaming else {}
    W = weights or {"volume": 0.30, "sentiment": 0.25, "organic": 0.15, "guides": 0.15, "overall": 0.15}
    results = {}
    for dish, pat in DISHES.items():
        rx = re.compile(pat, re.I)
        detail_rx = re.compile(DETAIL.get(dish, "$^"), re.I)
        rows = []
        for key, p in places.items():
            if p.get("err") or p.get("R") is None:
                continue
            name = p["name"]
            reviews = p.get("R") or []
            negatives = [NOW - timedelta(days=r["d"]) for r in reviews if r["s"] and r["s"] <= 2]
            praise = complaint = 0
            P = N = 0.0
            value_n = 0
            for r in reviews:
                text = strip_brand_from_text(r["t"], name)
                label, val = classify(text, rx, r["s"])
                if label in ("none", "mention"):
                    continue
                decay = 2 ** (-r["d"] / HALF_LIFE_DAYS)
                # culinary depth: up to +30% for reviews that describe the dish
                depth = 1 + 0.10 * min(3, len(set(m.lower() for m in detail_rx.findall(text))))
                auth = 1.0
                if anti_gaming:
                    auth = score_review_authenticity({
                        "text": r["t"], "rating": r["s"], "author_review_count": r.get("rc"),
                        "photos": 0, "timestamp": NOW - timedelta(days=r["d"]), "time_known": False,
                    }, negatives)
                    auth *= reviewer_mult.get(r.get("u"), 1.0)
                if label == "praise":
                    praise += 1
                    P += decay * auth * depth
                    value_n += 1 if val else 0
                else:
                    complaint += 1
                    N += 1.25 * decay * auth * depth  # complaints count a bit more
            g = sum(c for rxs, c in guides.get(dish, []) if re.search(rxs, name, re.I))
            if praise + complaint < 5 and g == 0:
                continue  # not enough evidence to rank
            rate = float(p.get("rating") or p.get("avg") or 0)
            rc = int(p.get("rc") or p.get("n") or 0)
            bayes = (rc * rate + 300 * 4.4) / (rc + 300) if rc else 4.4
            overall = 0.6 * bayes + 0.4 * float(p.get("avg") or rate)
            n = max(1, int(p.get("n") or 1))
            short_share = (p.get("short5") or 0) / n
            organic = 1 - short_share if anti_gaming else 0.5
            integrity = 1.0
            flags = []
            if anti_gaming and n >= 30 and short_share >= 0.45:
                integrity = 0.85
                flags.append("prompted_reviews_suspected")
            if anti_gaming:
                tm, tf = traffic_check(p, sum(1 for r in reviews if r["d"] <= 30))
                integrity *= tm
                flags += tf
            raw = praise / (praise + complaint) if praise + complaint else 0
            breaker = 1.0
            if praise + complaint >= 8 and raw < 0.70:
                breaker = 0.65
                flags.append("mixed_recent_reviews")
            rows.append(dict(key=key, name=name, praise=praise, complaint=complaint, P=P, N=N,
                             sent=(P + 4) / (P + N + 5), raw=raw, guides=g, overall=overall,
                             organic=organic, integrity=integrity, breaker=breaker, flags=flags,
                             value_n=value_n, rate=rate, rc=rc,
                             allm=chip_count(p.get("chips", ""), rx),
                             thin=praise + complaint < 5))
        if not rows:
            results[dish] = {"best_now": [], "institution": None, "best_value": None}
            continue
        maxP = max(math.log1p(r["P"]) for r in rows) or 1
        maxG = max(math.log1p(r["guides"]) for r in rows) or 1
        for r in rows:
            s = (W["volume"] * math.log1p(r["P"]) / maxP
                 + W["sentiment"] * r["sent"]
                 + W["organic"] * r["organic"]
                 + W["guides"] * math.log1p(r["guides"]) / maxG
                 + W["overall"] * max(0, min(1, (r["overall"] - 3.5) / 1.5)))
            r["score"] = round(s * r["integrity"] * r["breaker"] * (0.5 if r["thin"] else 1), 4)
        rows.sort(key=lambda r: -r["score"])
        maxA = max(math.log1p(r["allm"]) for r in rows) or 1
        inst = max(rows, key=lambda r: 0.6 * math.log1p(r["allm"]) / maxA + 0.4 * math.log1p(r["guides"]) / maxG)
        if not (inst["allm"] >= 200 or inst["guides"] >= 2):
            inst = None
        value = [r for r in rows if r["value_n"] >= 3 and r["raw"] >= 0.75]
        best_value = max(value, key=lambda r: r["value_n"] / max(1, r["praise"])) if value else None
        results[dish] = {"best_now": rows, "institution": inst, "best_value": best_value}
    return results


def main(argv):
    places = json.load(open(argv[1]))
    guides = json.load(open(argv[2]))
    ag = "--no-anti-gaming" not in argv
    res = evaluate(places, guides, anti_gaming=ag)
    for dish, r in res.items():
        print(f"\n== {dish}")
        for i, x in enumerate(r["best_now"][:5]):
            print(f"{i+1}. {x['name'][:28]:28} {x['score']:.3f} +{x['praise']}/-{x['complaint']} "
                  f"G{x['guides']} {x['rate']}/{x['rc']} {','.join(x['flags'])}")
        if r["institution"]:
            print("   Institution:", r["institution"]["name"])
        if r["best_value"]:
            print("   Best value:", r["best_value"]["name"])


if __name__ == "__main__":
    main(sys.argv)
