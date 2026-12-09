import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from buzz import weekly_buzz

def revs(week, base_per_week, text="The chapli kabab was amazing, juicy and well spiced with fresh naan.", s=5):
    R = [{"d": i % 7, "s": s, "rc": 25, "t": text} for i in range(week)]
    R += [{"d": 7 + (i % 56), "s": 5, "rc": 25, "t": text} for i in range(base_per_week * 8)]
    return R

def test_small_spot_spiking_beats_steady_giant():
    places = {
        "new": {"name": "Peshawar Grill", "city": "Houston", "R": revs(15, 2)},
        "big": {"name": "Big Famous Place", "city": "Houston", "R": revs(30, 30)},
    }
    b = weekly_buzz(places)["Houston"]
    assert [x["key"] for x in b] == ["new"]
    assert "chapli kabab" in b[0]["why"]

def test_qr_blurb_spike_ignored():
    places = {"qr": {"name": "Promo Spot", "city": "Houston",
                     "R": [{"d": i % 7, "s": 5, "rc": 1, "t": "Great!"} for i in range(40)]
                          + [{"d": 7 + i, "s": 5, "rc": 20, "t": "Good biryani and kind staff here, we come back every month for it."} for i in range(16)]}}
    assert weekly_buzz(places) == {}

def test_bad_week_is_not_buzz():
    places = {"x": {"name": "Angry Place", "city": "Dallas",
                    "R": revs(12, 1, text="The biryani was cold and bland, worst service.", s=1)}}
    assert weekly_buzz(places) == {}

from buzz import new_and_legit

def test_new_place_with_real_reviews_is_hyped():
    R = [{"d": i * 3, "s": 5 if i % 6 else 4, "rc": 30,
          "t": "Fresh chapli kabab, crispy edges and juicy inside, naan was soft and hot."} for i in range(30)]
    out = new_and_legit({"n": {"name": "Peshawar Grill", "city": "Houston", "opened_days": 90, "R": R}})
    assert out["Houston"][0]["key"] == "n" and "chapli kabab" in out["Houston"][0]["why"]

def test_new_place_with_qr_opening_burst_is_not_hyped():
    R = [{"d": 60 + i % 3, "s": 5, "rc": 1, "t": "Great!"} for i in range(80)]
    assert new_and_legit({"q": {"name": "Hype Spot", "city": "Dallas", "opened_days": 70, "R": R}}) == {}

def test_old_place_not_new():
    R = [{"d": i, "s": 5, "rc": 30, "t": "Lovely biryani, fragrant rice and tender goat pieces."} for i in range(30)]
    assert new_and_legit({"o": {"name": "Old", "city": "Dallas", "opened_days": 900, "R": R}}) == {}
