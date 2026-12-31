from datetime import date, timedelta
import unittest
import xml.etree.ElementTree as ET

import activity


class ActivityTest(unittest.TestCase):
    def setUp(self):
        self.start = date(2023, 12, 31)  # Sunday, then a leap year
        self.days = [{"date": (self.start + timedelta(days=i)).isoformat(),
                      "contributionCount": i % 7} for i in range(365)]

    def test_rejects_missing_duplicate_or_invalid_counts(self):
        for rows in (self.days[:-1], self.days[1:] + [self.days[-1]],
                     [dict(self.days[0], contributionCount=-1)] + self.days[1:]):
            with self.assertRaises(ValueError):
                activity.calendar(rows, self.start)

    def test_each_day_once_in_both_layouts_across_new_year_and_leap_day(self):
        days = activity.calendar(self.days[::-1], self.start)
        for compact in (False, True):
            svg = ET.fromstring(activity.render(days, dark=False, compact=compact))
            cells = svg.findall(".//{*}rect[@data-date]")
            self.assertEqual([c.get("data-date") for c in cells], [r["date"] for r in self.days])
            self.assertEqual(cells[0].get("x"), cells[6].get("x"))
            self.assertEqual(cells[0].get("y"), cells[7].get("y"))
            self.assertIn("2024-02-29", [c.get("data-date") for c in cells])
            self.assertEqual(len({(c.get("x"), c.get("y")) for c in cells}), 365)

    def test_one_two_and_three_have_distinct_fills_and_five_starts_top_bin(self):
        days = activity.calendar(self.days, self.start)
        for dark in (False, True):
            svg = ET.fromstring(activity.render(days, dark=dark, compact=False))
            fills = [c.get("fill") for c in svg.findall(".//{*}rect[@data-date]")]
            self.assertEqual(len(set(fills[:6])), 5)
            self.assertEqual(fills[3], fills[4])
            self.assertEqual(fills[5], fills[6])
            self.assertNotEqual(fills[4], fills[5])

    def test_july_label_is_not_dropped_when_july_starts_in_last_mobile_column(self):
        first = date(2026, 1, 1)
        rows = [{"date": (first + timedelta(days=i)).isoformat(),
                 "contributionCount": 1} for i in range(365)]
        svg = ET.fromstring(activity.render(activity.calendar(rows, first), dark=False, compact=True))
        self.assertEqual([t.text for t in svg.findall(".//{*}text") if t.text == "Jul"], ["Jul"])


if __name__ == "__main__":
    unittest.main()
