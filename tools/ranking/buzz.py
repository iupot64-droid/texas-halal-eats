"""Weekly "Buzz" for Texas Halal Eats: which places are the talk of the town.

Runs twice a week (Thursday 5 PM Central for weekend plans, Monday 8 AM to
catch the weekend). For each restaurant it compares the last 7 days of Google
reviews with that same restaurant's own previous 8 weeks, so a small new spot
that suddenly gets attention can beat a big famous one that is just steady.

Input: places.json {key: {name, city, opened_days, R: [{d, s, rc, t}]}}
       R = newest reviews (d = days ago), at least the last 63 days.
       news.json (optional) {key: number of news/guide/social mentions this week}
Output: buzz.json {city: [{key, name, score, why}]} top 5 per city.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter

from datetime import datetime, timedelta

from anti_gaming import CHICAGO, score_review_authenticity, strip_brand_from_text

NOW = datetime.now(CHICAGO)

DISH_WORDS = re.compile(
    r"chapli kabab|bun kabab|seekh kabab|goat chops|lamb chops|halwa puri|pani puri|nihari|biry?ani|karahi|haleem|chaat|kabab|kebab|kabob|seekh|tikka|boti|chapli|paya|"
    r"brisket|shawarma|mandi|kunafa|chai|karak|paratha|bun kabab|goat chops|lamb chops|"
    r"falafel|gyro|burger|wings|biryani|samosa|pani puri|golgappa|halwa puri|dosa|momo", re.I)
POSITIVE = re.compile(r"\b(best|amazing|delicious|great|love|must try|fire|incredible|awesome|new favou?rite)\b", re.I)

MIN_WEEK_REVIEWS = 8
MAX_PER_CITY = 5


def buzz_score(p: dict, news_mentions: int = 0) -> dict | None:
    R = p.get("R") or []
    week = [r for r in R if r["d"] < 7]
    base = [r for r in R if 7 <= r["d"] < 63]
    # trust-weight each review so QR-code blurbs and burner accounts count less
    w = lambda r: score_review_authenticity({"text": r["t"], "rating": r["s"],
                                             "author_review_count": r.get("rc"), "photos": 0,
                                             "time_known": False}, [])
    weights = [w(r) for r in week]
    week_w = sum(weights)
    real = sum(1 for x in weights if x >= 0.5)  # reviews that look like real visits
    base_w = sum(w(r) for r in base) / 8  # per week
    if real < MIN_WEEK_REVIEWS:
        return None
    lift = (week_w + 1) / (base_w + 1)
    pos = sum(1 for r in week if r["s"] >= 4) / len(week)
    if pos < 0.8 or lift < 1.5:
        return None
    is_new = (p.get("opened_days") or 9999) <= 120
    score = math.log2(lift) * 2 + math.log1p(week_w) + pos * 2 + (1.5 if is_new else 0) \
        + math.log1p(news_mentions) * 1.5
    dishes = Counter(m.group(0).lower() for r in week
                     for m in DISH_WORDS.finditer(strip_brand_from_text(r["t"], p["name"]))
                     if r["s"] >= 4)
    why = []
    if is_new:
        why.append("Just opened")
    why.append(f"{len(week)} reviews this week, {lift:.1f}x its usual")
    if dishes:
        why.append(f"people are raving about the {dishes.most_common(1)[0][0]}")
    if news_mentions:
        why.append("in the news this week")
    return {"score": round(score, 3), "why": "; ".join(why), "lift": round(lift, 2),
            "week": len(week), "positive": round(pos, 2)}


def weekly_buzz(places: dict, news: dict | None = None) -> dict:
    news = news or {}
    out: dict = {}
    for key, p in places.items():
        b = buzz_score(p, news.get(key, 0))
        if b:
            out.setdefault(p.get("city", "?"), []).append({"key": key, "name": p["name"], **b})
    for city in out:
        out[city].sort(key=lambda x: -x["score"])
        out[city] = out[city][:MAX_PER_CITY]
    return out


if __name__ == "__main__":
    places = json.load(open(sys.argv[1]))
    news = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
    print(json.dumps(weekly_buzz(places, news), indent=1))


def new_and_legit(places: dict, max_age_days: int = 180) -> dict:
    """"New & worth the hype": places opened in the last 6 months that pass
    every legitimacy check, so the hype on the site is earned:
      - at least 15 trusted reviews (QR blurbs and burner accounts discounted)
      - trusted average of 4.3+ stars and under 15% 1-2 star reviews
      - reviews keep coming (some in the last 14 days, not one opening burst)
      - no review-burst / prompted-review flag from anti_gaming
    Returns {city: [{key, name, why, score}]} top 5 per city."""
    from anti_gaming import audit_restaurant_integrity
    out: dict = {}
    for key, p in places.items():
        age = p.get("opened_days")
        R = p.get("R") or []
        if age is None or age > max_age_days or not R:
            continue
        ws = [score_review_authenticity({"text": r["t"], "rating": r["s"],
                                         "author_review_count": r.get("rc"), "photos": 0,
                                         "time_known": False}, []) for r in R]
        trusted = sum(ws)
        if trusted < 15:
            continue
        avg = sum(w * r["s"] for w, r in zip(ws, R)) / trusted
        low = sum(1 for r in R if r["s"] <= 2) / len(R)
        recent = sum(1 for r in R if r["d"] < 14)
        audit = audit_restaurant_integrity([{"text": r["t"], "rating": r["s"],
                                             "author_review_count": r.get("rc"),
                                             "timestamp": NOW - timedelta(days=r["d"])} for r in R])
        if avg < 4.3 or low >= 0.15 or recent < 3 or audit["multiplier"] < 0.9:
            continue
        dishes = Counter(m.group(0).lower() for r in R if r["s"] >= 4
                         for m in DISH_WORDS.finditer(strip_brand_from_text(r["t"], p["name"])))
        why = [f"Opened {max(1, age // 30)} month{'s' if age >= 60 else ''} ago",
               f"{len(R)} reviews, {avg:.1f} stars from real diners"]
        if dishes:
            why.append(f"try the {dishes.most_common(1)[0][0]}")
        score = avg * math.log1p(trusted) * (1 + recent / 30)
        out.setdefault(p.get("city", "?"), []).append(
            {"key": key, "name": p["name"], "why": "; ".join(why), "score": round(score, 3)})
    for city in out:
        out[city] = sorted(out[city], key=lambda x: -x["score"])[:MAX_PER_CITY]
    return out
