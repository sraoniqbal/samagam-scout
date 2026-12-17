import datetime as dt
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import fares
import schedule

PAGE = """All
2
Next Samagam · 2026
Dec 19
-
Dec 20
Marysville, WA
Nearest airports:
SEA
Someone Singh
2026
Dec 19
-
Dec 20
Marysville, WA
Nearest airports:
SEA
Dec 30
-
Jan 02
Dodra, Punjab
Nearest airports:
DEL
Add to Calendar
2027
Apr 09
-
Apr 11
Southington, CT
Nearest airports:
BDL
Apr 09
-
Apr 11
Porterville, CA
Nearest airports:
LAX
FAT
Apr 23
-
Apr 25
Detroit, MI
Nearest airports:
DTW
Apr 23
-
Apr 25
Saskatoon, SK
Nearest airports:
YXE
"""
TODAY = dt.date(2026, 12, 1)


def offer(price, *airlines):
    end = lambda a: {"id": a, "time": "2027-04-08 09:00"}
    return {"price": price, "flights": [{"airline": a, "departure_airport": end("SEA"), "arrival_airport": end("FAT")} for a in airlines]}


class Scout(unittest.TestCase):
    def setUp(self):
        self.samagams = schedule.parse(PAGE)
        self.ahead = fares.trips(self.samagams, TODAY)
        self.by = {s["city"]: s for s in self.ahead}

    def test_page(self):
        self.assertEqual(len(self.samagams), 6)
        self.assertEqual(self.by["Dodra, Punjab"]["last"], "2027-01-02")
        self.assertEqual(self.by["Porterville, CA"]["airports"], ["LAX", "FAT"])
        self.assertNotIn("Someone", str(self.samagams))

    def test_rules(self):
        self.assertTrue(self.by["Marysville, WA"]["car"])
        self.assertTrue(self.by["Southington, CT"]["skip"])
        self.assertEqual([c for c, s in self.by.items() if s["skip"]], ["Southington, CT"])  # Detroit and Saskatoon are compared
        self.assertEqual(len(fares.plan(self.by["Dodra, Punjab"])), 12)
        self.assertEqual(fares.plan(self.by["Saskatoon, SK"])[0], ("YVR,YXX", "YXE", "2027-04-22", "2027-04-25"))
        self.assertEqual(len(fares.plan(self.by["Porterville, CA"])), 4)

    def test_due(self):
        todo = fares.due(self.ahead, {}, TODAY)
        self.assertEqual(len(todo), 24)
        fresh = {"|".join(t): {"checked": str(TODAY)} for _, t in todo}
        self.assertEqual(fares.due(self.ahead, fresh, TODAY), [])

    def test_allowance(self):
        left = lambda n: {"total_searches_left": n, "plan_renewal_date": "2026-12-31"}
        self.assertEqual(fares.allowance(left(250), TODAY, 92), 45)
        self.assertEqual(fares.allowance(left(160), TODAY, 0), 5)
        self.assertEqual(fares.allowance(left(10), TODAY, 50), 0)
        self.assertEqual(fares.allowance({"total_searches_left": 250, "plan_renewal_date": None}, TODAY, 0), 8)

        used = {"total_searches_left": 205, "plan_renewal_date": "2026-12-31", "last_hour_searches": 45}
        self.assertEqual(fares.allowance(used, TODAY, 47), 5)

    def test_late_flight(self):
        flight = fares.flight(offer(343, "A"))  # lands on April 8
        self.assertTrue(fares.in_time(flight, "2027-04-08"))
        self.assertFalse(fares.in_time(flight, "2027-04-07"))

    def test_choice(self):
        pick = lambda *o: [x["price"] for x in fares.choose([fares.flight(a) for a in o])]
        self.assertEqual(pick(offer(254, "A", "A"), offer(297, "B")), [254, 297])
        self.assertEqual(pick(offer(254, "A", "A"), offer(400, "B")), [254, 254])
        self.assertEqual(fares.choose([]), (None, None))


if __name__ == "__main__":
    unittest.main()
