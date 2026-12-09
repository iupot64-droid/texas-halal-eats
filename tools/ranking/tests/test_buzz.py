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
