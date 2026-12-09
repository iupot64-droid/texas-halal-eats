"""Anti-gaming checks for the Texas Halal Eats ranking engine.

Runs before dish scores are calculated. Three jobs:

1. strip_brand_from_text: stop a restaurant's own name ("Javed Nihari",
   "Karahi Boys") from counting as a dish mention.
2. score_review_authenticity: give each review a weight (0.05 to 2.0) so
   prompted or low-effort reviews count less and detailed ones count more.
3. audit_restaurant_integrity: restaurant-level checks (review bursts,
   review gating, cuisine pivot) that return a 0.50 to 1.0 multiplier,
   plus flags and a cutoff date for legacy reviews.

Review dict fields (all optional except text and rating):
    text: str
    rating: int (1-5)
    author_review_count: int   total reviews the reviewer has written
    local_guide: bool
    photos: int
    timestamp: datetime        timezone-aware preferred; naive is read as
                               America/Chicago
    time_known: bool           False when only the date is known (Google
                               Maps shows "3 weeks ago", so scraped reviews
                               have no reliable hour). Dead-hour checks are
                               skipped when False.

Pure Python standard library only, so it runs in the GitHub Action and in
the cloud job without installing anything.
"""

from __future__ import annotations

import math
import re
import statistics
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from zoneinfo import ZoneInfo

CHICAGO = ZoneInfo("America/Chicago")

# Words that describe the business, not the brand. Trimmed from the end of a
# name to get its core ("Javed Nihari Restaurant" -> "javed nihari").
GENERIC_SUFFIX = {
    "restaurant", "restaurants", "catering", "caterers", "and", "&", "llc",
    "inc", "co", "grill", "cafe", "café", "kitchen", "food", "truck",
    "houston", "tx", "sugar", "land", "katy", "the",
}

FOOD_NOUNS = {
    "nihari", "nehari", "nalli", "biryani", "biriyani", "karahi", "karhai",
    "kabab", "kebab", "kabob", "haleem", "chaat", "naan", "paratha", "roti",
    "gravy", "meat", "beef", "goat", "chicken", "lamb", "mutton", "marrow",
    "rice", "curry", "chops", "tikka", "boti", "seekh", "paya", "daal",
    "dal", "salan", "raita", "chutney", "masala", "ginger", "bone", "broth",
    "spice", "spices", "spicy", "bun", "puri", "halwa", "korma", "qorma",
    "pulao", "shawarma", "falafel", "hummus", "mandi", "kunafa", "chai",
    "samosa", "pakora", "keema", "qeema", "lassi", "kheer", "fries",
}

TEXTURE_TERMS = {
    "tender", "juicy", "crispy", "crisp", "rich", "smoky", "smoked", "spicy",
    "gravy", "marrow", "soft", "charred", "oily", "greasy", "salty", "bland",
    "flavor", "flavour", "flavorful", "flavourful", "aroma", "aromatic",
    "texture", "broth", "masala", "chewy", "dry", "moist", "fluffy",
    "creamy", "thick", "thin", "fresh", "sour", "tangy", "sweet", "heat",
    "melt", "fall-off-the-bone", "seasoned", "seasoning",
}

LLM_CLICHES = [
    "hidden gem", "culinary masterpiece", "bursting with flavor",
    "bursting with flavour", "10/10 recommend", "10/10 would recommend",
    "symphony of flavors", "a must-visit", "must visit", "explosion of flavor",
    "culinary journey", "delightful experience", "exceeded my expectations",
    "taste buds dancing", "elevate", "impeccable service",
]

STAFF_PRAISE = re.compile(
    r"\b(?i:ask for|shout ?out to|thanks to|thank you)\s+[A-Z][a-z]+"
    r"|\b[A-Z][a-z]{2,}\s+(was|is|were)\s+(so\s+|very\s+|super\s+)?"
    r"(great|amazing|awesome|nice|helpful|friendly|the best|wonderful|sweet|kind)",
)
STAFF_EXCLUDE = {  # capitalised words that are not staff names
    "The", "Food", "Service", "It", "This", "Everything", "Nihari", "Biryani",
    "Karahi", "Haleem", "Chaat", "Naan", "Staff", "Owner", "Place", "Price",
    "Ambiance", "Atmosphere", "Wait", "Order", "Delivery", "Everyone", "He",
    "She", "They", "We", "Our", "My", "Their", "Portion", "Meat", "Chicken",
}

STOPWORDS = set("""
a an the and or but if then so to of in on at for with from by as is are was
were be been being it its this that these those i me my we our you your he she
they them their his her not no very really just also too here there what when
where which who how all any some more most much many can could would should will
had has have do did does get got go went come came one two great good food place
best amazing nice love loved delicious tasty definitely back again try order
ordered service time staff restaurant visit friendly highly recommend
""".split())

_WORD = re.compile(r"[a-z0-9']+")


def _fold(s: str) -> str:
    """Lowercase, strip accents, unify apostrophes."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.replace("’", "'").replace("‘", "'").lower()


def _tokens_with_spans(text: str):
    return [(m.group(0), m.start(), m.end()) for m in _WORD.finditer(text)]


def _brand_core(restaurant_name: str) -> list[str]:
    toks = [t.strip("'") for t in _WORD.findall(_fold(restaurant_name))]
    toks = [re.sub(r"'s$", "", t) for t in toks if t]
    while len(toks) > 1 and toks[-1] in GENERIC_SUFFIX:
        toks.pop()
    while len(toks) > 1 and toks[0] in {"the"}:
        toks.pop(0)
    return toks


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


# --------------------------------------------------------------------------
# 1. Brand stripping
# --------------------------------------------------------------------------

def strip_brand_from_text(review_text: str, restaurant_name: str) -> str:
    """Remove the restaurant's name, exact or fuzzy, from a review.

    Brand words ("Javed", "Nihari") are removed only where they sit next to
    each other as the brand, so "the nihari at Javed Nihari was rich" keeps
    the first "nihari" and loses the name. Handles spacing ("JavedNihari"),
    possessives ("Javed's Nihari"), common misspellings ("Javed Nehari") and
    the full name with suffixes ("Javed Nihari Restaurant").
    """
    if not review_text or not restaurant_name:
        return review_text or ""
    core = _brand_core(restaurant_name)
    if not core:
        return review_text
    core_joined = "".join(core)
    folded = _fold(review_text)
    toks = _tokens_with_spans(folded)
    norm = [re.sub(r"'s$", "", t[0]).strip("'") for t in toks]
    k = len(core)
    cut: list[tuple[int, int]] = []
    i = 0
    while i < len(toks):
        hit = 0
        # Window of the brand's length, plus one shorter and one longer to
        # absorb a dropped or extra word ("Javed Nihari House").
        for w in (k, k - 1, k + 1):
            if w < 1 or i + w > len(toks):
                continue
            # A one-word window only counts for one-word brands, or as the
            # glued spelling of a multi-word brand ("javednihari").
            if w == 1 and k > 1 and len(norm[i]) < len(core_joined) - 2:
                continue
            cand = "".join(norm[i:i + w])
            threshold = 0.86 if len(core_joined) >= 8 else 0.92
            if _similar(cand, core_joined) >= threshold:
                hit = w
                break
        if hit:
            end = i + hit
            # Swallow generic suffix words that follow the brand.
            while end < len(toks) and norm[end] in GENERIC_SUFFIX - {"and", "the"}:
                end += 1
            cut.append((toks[i][1], toks[end - 1][2]))
            i = end
        else:
            i += 1
    if not cut:
        return review_text
    out, last = [], 0
    for a, b in cut:
        out.append(review_text[last:a])
        out.append(" ")
        last = b
    out.append(review_text[last:])
    return re.sub(r"\s{2,}", " ", "".join(out)).strip()


# --------------------------------------------------------------------------
# 2. Per-review authenticity weight
# --------------------------------------------------------------------------

def _to_chicago(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=CHICAGO)
    return ts.astimezone(CHICAGO)


def _words(text: str) -> list[str]:
    return [re.sub(r"'s$", "", w) for w in _WORD.findall(_fold(text))]


def _food_count(text: str) -> int:
    return sum(1 for w in _words(text) if w in FOOD_NOUNS)


def _texture_count(text: str) -> int:
    ws = _words(text)
    return sum(1 for w in ws if w in TEXTURE_TERMS) + (
        1 if "fall off the bone" in _fold(text) else 0
    )


def score_review_authenticity(review: dict, recent_negative_timestamps: list[datetime]) -> float:
    """Weight one review between 0.05 and 2.0. 1.0 is a normal review."""
    text = review.get("text") or ""
    rating = int(review.get("rating") or 0)
    count = review.get("author_review_count")
    guide = bool(review.get("local_guide"))
    photos = int(review.get("photos") or 0)
    ts = review.get("timestamp")
    time_known = review.get("time_known", True)
    length = len(text.strip())
    foods = _food_count(text)

    w = 1.0
    # Short 5-star blurb with no photo.
    if rating == 5 and length < 45 and photos == 0:
        w *= 0.20
    # Burner account.
    if count is not None and count <= 2 and not guide:
        w *= 0.35
    # Damage control: short 5-star within 72h after a 1-2 star review.
    if rating == 5 and length < 80 and ts is not None and recent_negative_timestamps:
        t = _to_chicago(ts)
        for neg in recent_negative_timestamps:
            gap = t - _to_chicago(neg)
            if timedelta(0) <= gap <= timedelta(hours=72):
                w *= 0.25
                break
    # Staff name-drop without food content.
    if foods == 0:
        for m in STAFF_PRAISE.finditer(text):
            name = m.group(0).split()[-1] if m.group(0).lower().startswith(("ask", "shout", "thank")) else m.group(0).split()[0]
            if name not in STAFF_EXCLUDE:
                w *= 0.30
                break
    # LLM-style cliches without concrete food words.
    low = _fold(text)
    if foods == 0 and any(c in low for c in LLM_CLICHES):
        w *= 0.30
    # Posted between 2 and 6 AM Chicago time (only when the hour is real).
    if ts is not None and time_known:
        h = _to_chicago(ts).hour
        if 2 <= h < 6:
            w *= 0.40
    # High-effort organic review.
    if length >= 150 and (count or 0) >= 15 and (_texture_count(text) + foods) >= 2:
        w *= 1.50
    # Photo attached.
    if photos >= 1:
        w *= 1.35
    return max(0.05, min(2.0, w))


# --------------------------------------------------------------------------
# 3. Restaurant-level integrity audit
# --------------------------------------------------------------------------

def _mad_z(values: list[float]) -> list[float]:
    med = statistics.median(values)
    mad = statistics.median([abs(v - med) for v in values])
    if mad == 0:
        mean_abs = statistics.mean([abs(v - med) for v in values]) or 1.0
        return [(v - med) / (1.253314 * mean_abs) for v in values]
    return [0.6745 * (v - med) / mad for v in values]


def _detect_bursts(reviews: list[dict]) -> list[dict]:
    dated = sorted(((_to_chicago(r["timestamp"]).date(), r) for r in reviews if r.get("timestamp")), key=lambda x: x[0])
    if len(dated) < 20:
        return []
    start, end = dated[0][0], dated[-1][0]
    days = (end - start).days + 1
    if days < 28:
        return []
    daily = Counter(d for d, _ in dated)
    short_daily = Counter(
        d for d, r in dated
        if int(r.get("rating") or 0) == 5 and len((r.get("text") or "").strip()) < 45
    )
    roll, short_roll, labels = [], [], []
    for i in range(days - 6):
        d0 = start + timedelta(days=i)
        window = [d0 + timedelta(days=j) for j in range(7)]
        roll.append(sum(daily[d] for d in window))
        short_roll.append(sum(short_daily[d] for d in window))
        labels.append(d0)
    z = _mad_z([float(x) for x in roll])
    bursts, i = [], 0
    while i < len(roll):
        if z[i] > 3.5 and roll[i] >= 5 and short_roll[i] / roll[i] >= 0.5:
            j = i
            while j + 1 < len(roll) and z[j + 1] > 3.5:
                j += 1
            peak = max(range(i, j + 1), key=lambda k: roll[k])
            bursts.append({
                "start": labels[i].isoformat(),
                "end": (labels[j] + timedelta(days=6)).isoformat(),
                "reviews": roll[peak],
                "short_share": round(short_roll[peak] / roll[peak], 2),
                "z": round(z[peak], 1),
            })
            i = j + 7
        else:
            i += 1
    return bursts


def _tfidf_cosine(doc_a: list[str], doc_b: list[str]) -> float:
    ca, cb = Counter(doc_a), Counter(doc_b)
    vocab = set(ca) | set(cb)
    idf = {t: math.log(3 / (1 + (t in ca) + (t in cb))) + 1 for t in vocab}
    va = {t: (ca[t] / max(1, len(doc_a))) * idf[t] for t in ca}
    vb = {t: (cb[t] / max(1, len(doc_b))) * idf[t] for t in cb}
    dot = sum(va[t] * vb.get(t, 0) for t in va)
    na = math.sqrt(sum(v * v for v in va.values()))
    nb = math.sqrt(sum(v * v for v in vb.values()))
    return dot / (na * nb) if na and nb else 0.0


def _content_words(text: str) -> list[str]:
    return [w for w in _words(text) if len(w) >= 3 and w.isalpha() and w not in STOPWORDS]


def audit_restaurant_integrity(reviews: list[dict]) -> dict:
    """Restaurant-level checks. Returns multiplier (0.50-1.0), flags, details."""
    flags: list[str] = []
    details: dict = {}
    mult = 1.0
    n = len(reviews)
    if n == 0:
        return {"multiplier": 1.0, "flags": ["no_reviews"], "details": {}, "cutoff_date": None}

    ratings = [int(r.get("rating") or 0) for r in reviews]
    short5 = sum(1 for r in reviews if int(r.get("rating") or 0) == 5 and len((r.get("text") or "").strip()) < 45)
    short_share = short5 / n
    details["short_5star_share"] = round(short_share, 3)

    # Weekly bursts.
    bursts = _detect_bursts(reviews)
    if bursts:
        flags.append("review_burst")
        details["bursts"] = bursts
        mult *= max(0.7, 1 - 0.1 * len(bursts))

    # Review gating: J-curve with almost no middle ratings.
    avg = sum(ratings) / n
    mid = sum(1 for x in ratings if x in (2, 3)) / n
    details["avg_rating"] = round(avg, 2)
    details["mid_rating_share"] = round(mid, 3)
    if n >= 50 and avg >= 4.6 and mid < 0.025:
        flags.append("review_gating_suspected")
        mult *= 0.8

    # Heavy short-5-star profile (prompted reviews at the counter or by QR).
    if n >= 30 and short_share >= 0.45:
        flags.append("prompted_reviews_suspected")
        mult *= 0.85

    # Cuisine pivot / zombie listing: old and new reviews talk about
    # different food.
    cutoff = None
    dated = [r for r in reviews if r.get("timestamp")]
    if dated:
        latest = max(_to_chicago(r["timestamp"]) for r in dated)
        old = [r for r in dated if _to_chicago(r["timestamp"]) < latest - timedelta(days=548)]
        new = [r for r in dated if _to_chicago(r["timestamp"]) >= latest - timedelta(days=365)]
        if len(old) >= 15 and len(new) >= 15:
            words_old = [w for r in old for w in _content_words(r.get("text") or "")]
            words_new = [w for r in new for w in _content_words(r.get("text") or "")]
            sim = _tfidf_cosine(words_old, words_new)
            details["old_vs_new_similarity"] = round(sim, 3)
            if sim < 0.25:
                flags.append("cuisine_pivot")
                cutoff = min(_to_chicago(r["timestamp"]) for r in new).date().isoformat()

    mult = max(0.5, min(1.0, mult))
    return {"multiplier": round(mult, 3), "flags": flags, "details": details, "cutoff_date": cutoff}
