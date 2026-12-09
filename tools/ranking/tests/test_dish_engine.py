import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dish_engine import evaluate, classify, DISHES, reviewer_forensics
import re

NIH = re.compile(DISHES["nihari"], re.I)

def place(name, R, n=None, short5=0, rating=4.5, rc=1000):
    return {"name": name, "rating": rating, "rc": rc, "n": n or len(R), "short5": short5,
            "avg": rating, "R": R, "chips": ""}

def test_brand_name_is_not_a_dish_mention():
    # "Javed Nihari was great" praises the restaurant, not the dish
    from anti_gaming import strip_brand_from_text
    t = strip_brand_from_text("Javed Nihari was great, friendly staff", "Javed Nihari")
    assert classify(t, NIH, 5)[0] == "none"

def test_complaint_detected():
    assert classify("The nihari was watery and bland.", NIH, 2)[0] == "complaint"

def test_qr_blurbs_lose_to_detailed_reviews():
    javed = place("Javed Nihari",
                  [{"d": i % 28, "s": 5, "rc": 1, "t": "Great nihari!"} for i in range(55)],
                  n=110, short5=60)
    agas = place("Aga's Restaurant & Catering",
                 [{"d": 5 + i * 8, "s": 5, "rc": 40,
                   "t": "Their nihari has deep shorba, tender nalli, fresh ginger and lemon. Best in Houston."}
                  for i in range(18)])
    res = evaluate({"j": javed, "a": agas}, {})
    assert res["nihari"]["best_now"][0]["key"] == "a"
    raw = evaluate({"j": javed, "a": agas}, {}, anti_gaming=False)
    assert raw["nihari"]["best_now"][0]["score"] >= res["nihari"]["best_now"][-1]["score"]

def test_review_ring_penalised():
    places = {f"p{k}": place(f"Place {k}", [{"d": k, "s": 5, "rc": 3, "u": "ring1",
                                                "t": "nihari amazing"}]) for k in range(6)}
    assert reviewer_forensics(places)["ring1"] == 0.25

def test_mixed_recent_reviews_flag():
    R = [{"d": i, "s": 2, "rc": 20, "t": "The nihari was watery and cold."} for i in range(6)] + \
        [{"d": i, "s": 5, "rc": 20, "t": "The nihari was delicious."} for i in range(6)]
    res = evaluate({"x": place("Ashar's Kitchen", R)}, {})
    assert "mixed_recent_reviews" in res["nihari"]["best_now"][0]["flags"]
