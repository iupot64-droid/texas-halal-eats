"""Tests for anti_gaming.py. Run: python3 -m pytest tools/ranking/tests -q"""
import os
import random
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from anti_gaming import (  # noqa: E402
    CHICAGO, audit_restaurant_integrity, score_review_authenticity, strip_brand_from_text,
)

NOW = datetime(2026, 12, 8, 13, 0, tzinfo=CHICAGO)
NIHARI = "nihari"


def rv(text, rating=5, days=0, count=20, guide=False, photos=0, hour=13, time_known=True):
    ts = (NOW - timedelta(days=days)).replace(hour=hour)
    return dict(text=text, rating=rating, author_review_count=count, local_guide=guide,
                photos=photos, timestamp=ts, time_known=time_known)


# ---------------------------------------------------------------- brand strip
class TestStripBrand:
    def test_javed_name_gives_no_dish_credit(self):
        out = strip_brand_from_text("Loved Javed Nihari, best service!", "Javed Nihari Restaurant")
        assert NIHARI not in out.lower()

    def test_dish_word_outside_brand_is_kept(self):
        out = strip_brand_from_text("The nihari at Javed Nihari was rich and spicy", "Javed Nihari Restaurant")
        assert out.lower().count(NIHARI) == 1
        assert "javed" not in out.lower()

    def test_fuzzy_variants(self):
        for t in ["JavedNihari is great", "Javed's Nihari is great", "javed nehari is great",
                  "Javed Nihari Restaurant is great", "JAVED NIHARI!!"]:
            out = strip_brand_from_text(t, "Javed Nihari Restaurant")
            assert "javed" not in out.lower() and "nihari" not in out.lower() and "nehari" not in out.lower(), t

    def test_signature_word_alone_is_kept(self):
        out = strip_brand_from_text("Javed recommended the nihari", "Javed Nihari Restaurant")
        assert "javed" in out.lower() and NIHARI in out.lower()

    def test_other_brands(self):
        assert "karahi" not in strip_brand_from_text("Karahi Boys never disappoints", "Karahi Boys").lower()
        out = strip_brand_from_text("Goat karahi at Karahi Point was tender", "Karahi Point Houston")
        assert out.lower().count("karahi") == 1
        assert "ashar" not in strip_brand_from_text("Ashar's Kitchen nihari night", "Ashar's Kitchen").lower()

    def test_unrelated_text_untouched(self):
        t = "Great biryani and friendly staff."
        assert strip_brand_from_text(t, "Javed Nihari Restaurant") == t


# ---------------------------------------------------------- review weighting
class TestAuthenticity:
    def test_short_five_star_deal_blurb(self):
        assert score_review_authenticity(rv("Great nihari deal!", count=3), []) == 0.2

    def test_burner_account(self):
        w = score_review_authenticity(rv("Great nihari deal!", count=1), [])
        assert abs(w - 0.2 * 0.35) < 1e-9

    def test_local_guide_not_burner(self):
        w = score_review_authenticity(rv("Solid food here, will come back for sure with the family.", count=1, guide=True), [])
        assert w == 1.0

    def test_damage_control_burst(self):
        neg = NOW - timedelta(days=2)
        w = score_review_authenticity(rv("Best place in town, love it", days=1), [neg])
        assert w <= 0.25 * 1.0 + 1e-9

    def test_damage_control_needs_order(self):
        later_neg = NOW + timedelta(days=1)
        assert score_review_authenticity(rv("Best place in town, love it so much, coming back soon!!", days=0), [later_neg]) == 1.0

    def test_staff_name_drop(self):
        w = score_review_authenticity(rv("Ask for Bilal, he was so helpful and kind to us today!!"), [])
        assert w == 0.3

    def test_staff_name_with_food_is_fine(self):
        w = score_review_authenticity(rv("Bilal was great and the goat karahi was tender with fresh ginger."), [])
        assert w == 1.0

    def test_llm_cliche_without_food(self):
        w = score_review_authenticity(rv("A true hidden gem, a culinary masterpiece. 10/10 recommend to everyone!"), [])
        assert w == 0.3

    def test_dead_hours_only_when_time_known(self):
        text = "Decent spot overall, parking was easy and they were quick."
        assert score_review_authenticity(rv(text, hour=3), []) == 0.4
        assert score_review_authenticity(rv(text, hour=3, time_known=False), []) == 1.0

    def test_high_effort_and_photo_bonus_clamped(self):
        text = ("The nalli nihari had a rich, thick gravy and the beef was tender enough to fall off the bone. "
                "Fresh ginger and green chili on top, and the naan was soft. Best in Houston for me.")
        w = score_review_authenticity(rv(text, count=40, photos=2), [])
        assert w == 2.0  # 1.5 x 1.35 = 2.025, clamped to 2.0

    def test_floor(self):
        w = score_review_authenticity(rv("hidden gem", count=1, hour=3), [NOW - timedelta(hours=10)])
        assert w == 0.05


# ------------------------------------------------------- restaurant audits
def _quiet_background(days=365, per_week=6, seed=1, texts=None, rating_pool=(5, 5, 4, 4, 3, 2, 1)):
    rnd = random.Random(seed)
    texts = texts or ["The nihari gravy was rich and the beef tender, naan was fresh too.",
                      "Biryani was flavorful, spice level just right, will come back.",
                      "Service was slow but the karahi had good heat and fresh ginger."]
    out = []
    for d in range(days):
        if rnd.random() < per_week / 7:
            out.append(rv(rnd.choice(texts), rating=rnd.choice(rating_pool), days=d, count=rnd.randint(3, 80)))
    return out


class TestJaved:
    """Brand-name collision + short 5-star deal reviews in a burst."""

    def setup_method(self):
        self.reviews = _quiet_background(seed=2)
        for i in range(40):  # Wednesday-deal week, QR prompted
            self.reviews.append(rv(random.Random(i).choice(["Great nihari!", "Javed Nihari best", "Awesome food",
                                                             "Good deal", "Love it"]),
                                   days=20 + (i % 5), count=1))

    def test_burst_and_prompted_flags(self):
        res = audit_restaurant_integrity(self.reviews)
        assert "review_burst" in res["flags"]
        assert res["multiplier"] < 1.0
        assert res["details"]["bursts"][0]["short_share"] >= 0.5

    def test_brand_only_reviews_lose_dish_credit(self):
        brand_only = [r for r in self.reviews if r["text"] == "Javed Nihari best"]
        assert brand_only
        for r in brand_only:
            assert NIHARI not in strip_brand_from_text(r["text"], "Javed Nihari Restaurant").lower()

    def test_prompted_reviews_weigh_little(self):
        prompted = [r for r in self.reviews if r["author_review_count"] == 1]
        assert max(score_review_authenticity(r, []) for r in prompted) <= 0.2 * 0.35 + 1e-9


class TestAshars:
    """Big legacy volume + recent collapse. Decline is not gaming: no penalty,
    and detailed complaints keep full weight so the dish score can fall."""

    def setup_method(self):
        old_texts = ["Best nihari in Houston, gravy is rich and the nalli is amazing.",
                     "Nihari night is a must, tender beef and fresh naan."]
        self.reviews = []
        for d in range(200, 1500, 2):
            self.reviews.append(rv(random.Random(d).choice(old_texts), rating=5, days=d, count=30))
        bad = ["The nihari was watery and the beef was tough and chewy this time, very disappointed.",
               "Nihari tasted old, oily gravy, meat was dry. Not like it used to be."]
        for d in range(0, 180, 3):
            self.reviews.append(rv(random.Random(d).choice(bad), rating=random.Random(d).choice([1, 2, 3]),
                                   days=d, count=25))

    def test_no_gaming_flags(self):
        res = audit_restaurant_integrity(self.reviews)
        assert "review_gating_suspected" not in res["flags"]
        assert "prompted_reviews_suspected" not in res["flags"]
        assert "cuisine_pivot" not in res["flags"]  # still a nihari place
        assert res["multiplier"] == 1.0

    def test_detailed_complaints_keep_weight(self):
        recent_bad = [r for r in self.reviews if r["rating"] <= 2]
        assert all(score_review_authenticity(r, []) >= 1.0 for r in recent_bad)


class TestAgas:
    """Huge, organic, detailed: no flags, bonuses for effort and photos."""

    def setup_method(self):
        rnd = random.Random(7)
        texts = ["Goat chops were charred and juicy, the nihari gravy rich with fresh ginger and the naan soft.",
                 "Chicken karahi had real heat, tender meat and the biryani rice was fluffy and aromatic.",
                 "Waited 30 minutes on a Friday, but the goat chops and seekh kabab were worth it, smoky and tender.",
                 "Service was a bit rushed. Nihari was good, a little salty. Chaat was fresh."]
        self.reviews = [rv(rnd.choice(texts), rating=rnd.choice([5, 5, 5, 4, 4, 3, 2]), days=d % 365,
                           count=rnd.randint(10, 300), photos=rnd.choice([0, 0, 1]))
                        for d in range(0, 1800)]

    def test_clean_audit(self):
        res = audit_restaurant_integrity(self.reviews)
        assert res["flags"] == []
        assert res["multiplier"] == 1.0

    def test_detailed_reviews_get_bonus(self):
        ws = [score_review_authenticity(r, []) for r in self.reviews[:200]]
        assert sum(ws) / len(ws) > 1.0


class TestReviewGated:
    def test_j_curve_flagged(self):
        reviews = [rv("Great place, nice food and quick service.", rating=5, days=d, count=12) for d in range(0, 300, 3)]
        reviews += [rv("Terrible, never again.", rating=1, days=d, count=12) for d in range(1, 300, 60)]
        res = audit_restaurant_integrity(reviews)
        assert "review_gating_suspected" in res["flags"]
        assert res["details"]["mid_rating_share"] < 0.025
        assert 0.5 <= res["multiplier"] < 1.0


class TestZombieListing:
    """An old pizza shop's listing taken over by a biryani place."""

    def test_cuisine_pivot_and_cutoff(self):
        old_t = ["Pepperoni pizza with extra cheese, crust was crispy, wings and ranch were good.",
                 "Pizza slices and garlic knots, buffalo wings, pasta alfredo was creamy."]
        new_t = ["Chicken biryani with raita and salan, goat karahi with naan, haleem was thick.",
                 "Seekh kabab and nihari with paratha, chai was strong, biryani spicy."]
        reviews = [rv(old_t[d % 2], days=600 + d * 3, count=20) for d in range(60)]
        reviews += [rv(new_t[d % 2], days=d * 4, count=20) for d in range(60)]
        res = audit_restaurant_integrity(reviews)
        assert "cuisine_pivot" in res["flags"]
        assert res["cutoff_date"] is not None
        assert res["cutoff_date"] <= NOW.date().isoformat()
        assert res["details"]["old_vs_new_similarity"] < 0.25


def test_empty():
    assert audit_restaurant_integrity([])["multiplier"] == 1.0
