"""Jimmy Carter ParentSquare calendar: python -m unittest discover tests"""
import datetime as dt
import unittest
from pathlib import Path

from rgn import events as ev
from rgn.campus_calendar import parse_ics
from rgn.common import SchoolWeek
from rgn.district_calendar import Event, merge_repeats

ICS = (Path(__file__).parent / "fixtures" / "campus.ics").read_text()


class CampusCalendar(unittest.TestCase):
    def setUp(self):
        self.events = parse_ics(ICS)

    def test_reads_every_event(self):
        self.assertEqual([e.title for e in self.events][:3],
                         ["TELPAS Benchmark", "TELPAS Benchmark", "Texas A&M–Kingsville Senior Presentation"])
        self.assertEqual(len(self.events), 6)

    def test_all_day_end_is_inclusive(self):
        e = self.events[0]
        self.assertTrue(e.all_day)
        self.assertEqual((e.start, e.end), (dt.date(2026, 12, 2), dt.date(2026, 12, 2)))

    def test_repeats_merge_into_a_range(self):
        merged = merge_repeats(self.events[:2])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].end, dt.date(2026, 12, 3))

    def test_times_are_central(self):
        self.assertEqual(self.events[2].time.strftime("%H:%M"), "12:00")
        self.assertEqual(self.events[3].time.strftime("%Y-%m-%d %H:%M"), "2026-12-05 09:00")  # 15:00 UTC

    def test_details(self):
        self.assertEqual(self.events[0].description, "")  # bare campus tag dropped
        self.assertEqual(self.events[2].description,
                         "CCMR Event. Students may attend with a teacher-approved pass, and must sign in. Location: Library")
        self.assertEqual(self.events[3].description, "Juarez-Lincoln HS")

    def test_tip_sheet_flags_and_skips_district_repeats(self):
        monday = dt.date(2026, 11, 30)
        week = SchoolWeek(monday=monday)
        district = [Event(id="x", title="Education Support Professionals Day", start=monday, end=monday,
                          time=None, all_day=True, description="", url="https://example.org")]
        orig = ev.board_meetings
        ev.board_meetings = lambda: []  # no network: no board meetings this week
        try:
            t = ev.build(week, district, self.events)
        finally:
            ev.board_meetings = orig
        titles = [l.title for l in t.campus_leads]
        self.assertNotIn("Education Support Professionals Day", titles)
        self.assertTrue(next(l for l in t.campus_leads if l.title == "Lockdown drill").flagged)
        self.assertFalse(next(l for l in t.campus_leads if l.title == "TELPAS Benchmark").flagged)


if __name__ == "__main__":
    unittest.main()
