"""Checks on the drafted episode script: python -m unittest discover tests"""
import json
import re
import unittest
from pathlib import Path

from rgn.episode import build_script

WEEK = json.loads((Path(__file__).parent / "fixtures" / "week-2026-11-16.json").read_text())


def spoken_sentences(script: str) -> list[str]:
    """What the anchors actually say: no [tags], [cues] or [notes]."""
    text = re.sub(r"\[[^\]]*\]", " ", script)
    text = re.sub(r"\b([ap])\.m\.", r"\1m", text)  # don't split on p.m.
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if re.search(r"[A-Za-z]", s)]


def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def grade_level(sentences: list[str]) -> float:
    words = [w for s in sentences for w in re.findall(r"[A-Za-z0-9']+", s)]
    syl = sum(syllables(w) for w in words)
    return 0.39 * len(words) / len(sentences) + 11.8 * syl / len(words) - 15.59


class EpisodeScript(unittest.TestCase):
    def setUp(self):
        self.script = build_script(WEEK)
        self.sentences = spoken_sentences(self.script)

    def test_reads_at_middle_school_level(self):
        g = grade_level(self.sentences)
        self.assertLessEqual(g, 7.0, f"reading grade {g:.1f}")

    def test_sentences_are_short(self):
        lengths = [len(s.split()) for s in self.sentences]
        self.assertLessEqual(sum(lengths) / len(lengths), 14, "average sentence length")
        too_long = [s for s in self.sentences if len(s.split()) > 24]
        self.assertEqual(too_long, [], "sentences over 24 words")

    def test_same_week_gives_same_words(self):
        self.assertEqual(build_script(WEEK), build_script(WEEK))

    def test_no_made_up_details(self):
        # Every calendar event title appears, and nothing names a place or
        # person the calendar didn't give (locations stay as VERIFY notes).
        for lead in WEEK["news"]["leads"]:
            self.assertIn(lead["title"].split(" Public")[0], self.script)
        self.assertIn("[VERIFY: location]", self.script)
        self.assertNotIn("Board", self.script)

    def test_campus_calendar_is_notes_only(self):
        import copy
        week = copy.deepcopy(WEEK)
        week["news"]["campus_leads"] = [
            {"when": "Wednesday, November 18 (all day)", "title": "TELPAS Benchmark", "flagged": False},
            {"when": "Friday, November 20 (all day)", "title": "Lockdown drill", "flagged": True},
        ]
        script = build_script(week)
        self.assertIn("[CAMPUS CALENDAR: Wednesday, November 18 (all day): TELPAS Benchmark.", script)
        self.assertIn("[FLAGGED: Lockdown drill on the Jimmy Carter calendar.", script)
        self.assertNotIn("TELPAS", " ".join(spoken_sentences(script)))

    def test_pasted_posts_are_notes_only(self):
        from rgn.episode import pasted_leads
        posts = [
            {"text": "Congrats to our [band] on a 1st division rating! More photos below.", "url": "https://www.facebook.com/x/posts/1", "source": "La Joya ISD Facebook"},
            {"text": "Campus was on lockdown this morning.", "url": "javascript:alert(1)", "source": "ParentSquare"},
            {"text": "   ", "url": "", "source": ""},
        ]
        leads = pasted_leads(posts, ["lockdown"])
        self.assertEqual(len(leads), 2)
        self.assertEqual(leads[1]["url"], "")
        script = build_script(WEEK, pasted=leads)
        self.assertIn('[PASTED LEAD from La Joya ISD Facebook: "Congrats to our (band) on a 1st division rating!" https://www.facebook.com/x/posts/1', script)
        self.assertIn("[FLAGGED: post from ParentSquare. See the adviser before covering this.]", script)
        spoken = " ".join(spoken_sentences(script))
        self.assertNotIn("band", spoken)
        self.assertNotIn("lockdown", script)

    def test_flagged_topics_are_notes_only(self):
        week = json.loads(json.dumps(WEEK))
        week["news"]["leads"].append({"date": "2026-11-18", "end": "2026-11-18", "time": "",
                                      "title": "Suicide Prevention Awareness Day", "flagged": True})
        script = build_script(week)
        self.assertIn("[FLAGGED: Suicide Prevention Awareness Day.", script)
        self.assertNotIn("Wednesday is Suicide", script)

    def test_no_time_of_day(self):
        # Episodes air at different times, so nothing says morning, today, etc.
        # ("a morning low of 65" in the forecast is a weather term and is fine).
        spoken = " ".join(spoken_sentences(self.script)).lower().replace("morning low", "")
        for phrase in ["good morning", "good afternoon", "good evening", "this morning", "this afternoon",
                       "tonight", "today", "morning", "afternoon"]:
            self.assertNotIn(phrase, spoken)

    def test_news_flows_in_runs(self):
        # Stories are read in two linked runs, not one short line per anchor.
        news = self.script.split("[CUE INTRO SEQUENCE]")[1].split("[CUE BUMPER]")[0]
        turns = news.count("[ANCHOR 1]\n") + news.count("[ANCHOR 2]\n")
        self.assertLessEqual(turns, 8, news)
        # A little co-anchor banter, but only one quick reaction.
        reactions = [p for p in news.split("\n\n") if p.strip().startswith("[ANCHOR") and len(p.split()) <= 12]
        self.assertGreaterEqual(len(reactions), 1, news)
        self.assertLessEqual(len(reactions), 1, news)
        self.assertIn("Then on Thursday", news)

    def test_has_the_rundown(self):
        for cue in ["[CUE INTRO SEQUENCE]", "[CUE BUMPER]", "[WEATHER]", "[CUE STUDENT VOICES]", "[MENU]", "[CUE OUTRO]"]:
            self.assertIn(cue, self.script)


if __name__ == "__main__":
    unittest.main()


class WeekOff(unittest.TestCase):
    """Thanksgiving week: no school, but there's still a show (mostly weather)."""
    def setUp(self):
        days = ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]
        self.week = {**WEEK, "episode_date": "2026-11-23", "school_days": [], "next_closures": [],
                     "closures": [{"date": d, "label": d, "reason": "Thanksgiving Break"} for d in days]}
        self.script = build_script(self.week)

    def test_says_no_school_all_week_once(self):
        self.assertIn("there's no school all week for Thanksgiving Break", self.script)
        self.assertNotIn("Monday, Tuesday, Wednesday", self.script)

    def test_no_menu_and_a_holiday_sign_off(self):
        self.assertIn("[NO MENU THIS WEEK", self.script)
        self.assertIn("Have a safe and happy Thanksgiving, RedWolves!", self.script)


class LastWeekRecap(unittest.TestCase):
    """Monday's script looks back at last week before this week's news."""
    RECAP = [
        {"title": "Smash Bros Tournament", "date": "2026-11-10", "time": "4:00 PM", "source": "Jimmy Carter calendar", "flagged": False},
        {"title": "Elementary District UIL Meet", "date": "2026-11-14", "time": "", "source": "district calendar", "flagged": False},
    ]

    def script(self, recap, last_pasted=None):
        week = json.loads(json.dumps(WEEK))
        week["news"]["recap"] = recap
        return build_script(week, last_pasted=last_pasted)

    def test_look_back_comes_before_this_weeks_news(self):
        s = self.script(self.RECAP)
        self.assertIn("First, a quick look back at last week. Last Tuesday was the Smash Bros Tournament, "
                      "and Saturday was the Elementary District UIL Meet.", s)
        self.assertIn("[ADD: how it went.", s)
        self.assertIn("Now, here's what's coming up this week.", s)
        self.assertLess(s.index("quick look back"), s.index("Now, here's what's coming up"))
        self.assertLess(s.index("[CUE INTRO SEQUENCE]"), s.index("quick look back"))

    def test_repeat_showings_are_one_story(self):
        shows = [{"title": "Palmview High School Musical Public Show", "date": d, "time": "7:00 PM", "flagged": False}
                 for d in ("2026-11-13", "2026-11-14", "2026-11-15")]
        self.assertIn("The Palmview High School Musical ran Friday through Sunday.", self.script(shows))

    def test_two_day_run_and_shows_continuing_this_week(self):
        shows = [{"title": "Juarez Lincoln Musical Public Show", "date": d, "time": "7:00 PM", "flagged": False}
                 for d in ("2026-11-13", "2026-11-14")]
        self.assertIn("ran Friday and Saturday", self.script(shows))
        ongoing = [{"title": "La Joya ISD Conjunto Showcase", "date": "2026-11-13", "time": "6:30 PM", "flagged": False}]
        self.assertNotIn("quick look back", self.script(ongoing), "still on this week: it's in the news, not the look back")

    def test_flagged_is_a_note_not_a_read(self):
        s = self.script([dict(self.RECAP[0], flagged=True)])
        self.assertIn("[FLAGGED: Smash Bros Tournament last week.", s)
        self.assertNotIn("quick look back", s)

    def test_look_back_stays_when_nothing_is_coming_up(self):
        week = json.loads(json.dumps(WEEK))
        week["news"]["recap"] = self.RECAP
        week["news"]["leads"] = []
        self.assertIn("quick look back at last week", build_script(week))

    def test_no_recap_keeps_the_usual_opener(self):
        self.assertNotIn("quick look back", self.script([]))

    def test_last_weeks_pasted_posts_become_notes(self):
        s = self.script([], [{"source": "Facebook", "headline": "Tree Lighting is Thursday!", "flagged": False}])
        self.assertIn('[LAST WEEK, pasted on the Story Desk: "Tree Lighting is Thursday!"', s)


class CarterHook(unittest.TestCase):
    """The open talks about Jimmy Carter, and only says "busy" when Carter's calendar is."""
    def script(self, campus):
        week = json.loads(json.dumps(WEEK))
        week["prior_break"] = None
        week["next_closures"] = []
        week["news"]["campus_leads"] = campus
        return build_script(week)

    def test_no_district_busy_line(self):
        self.assertNotIn("busy week in La Joya ISD", self.script([]))
        self.assertNotIn("busy week", self.script([]))

    def test_busy_only_from_carter_calendar(self):
        lead = {"when": "Monday, December 14, 4:00 PM", "title": "Club meeting"}
        self.assertIn("busy week here at Jimmy Carter", self.script([lead] * 3))
        self.assertIn("happening at Jimmy Carter", self.script([lead]))


class CarterNews(unittest.TestCase):
    def test_carter_reads_fill_the_campus_slot(self):
        from unittest import mock
        week = json.loads(json.dumps(WEEK))
        week["prior_break"] = None
        week["next_closures"] = []
        week["news"]["campus_leads"] = []
        with mock.patch("rgn.episode.carter_reads", return_value=["A.", "B.", "C."]):
            s = build_script(week)
        self.assertIn("A. B. C.", s)
        self.assertNotIn("[ADD CAMPUS STORY", s)
        self.assertIn("busy week here at Jimmy Carter", s)


class WeekSettings(unittest.TestCase):
    def test_short_episode_before_a_break(self):
        from unittest import mock
        week = json.loads(json.dumps(WEEK))
        week["prior_break"] = None
        week["next_closures"] = []
        with mock.patch("rgn.episode.week_settings", return_value={"district_news": False, "break_next_week": "Christmas Break"}), \
             mock.patch("rgn.episode.carter_reads", return_value=["Carter news."]):
            s = build_script(week)
        self.assertIn("It's the last week before Christmas Break!", s)
        self.assertIn("Carter news. And mark your calendars: this is the last week before Christmas Break.", s)
        self.assertIn("no school next week for Christmas Break", s)
        self.assertIn("Merry Christmas", s)
        self.assertNotIn("[VERIFY: location]", s)


class NoPlaceholders(unittest.TestCase):
    def test_verify_and_add_notes_come_out(self):
        from unittest import mock
        week = json.loads(json.dumps(WEEK))
        with mock.patch("rgn.episode.week_settings", return_value={"placeholders": False}):
            s = build_script(week)
        self.assertNotIn("[VERIFY", s)
        self.assertNotIn("[ADD", s)
        self.assertIn("[ANCHOR 1]", s)
        self.assertIn("[CUE OUTRO]", s)


class PlacesAndHandoffs(unittest.TestCase):
    def test_known_place_said_once_then_short(self):
        from unittest import mock
        week = json.loads(json.dumps(WEEK))
        names = [l["title"] for l in week["news"]["leads"] if l.get("time")][:2]
        place = {"name": "Big Arts Center", "short": "Arts Center"}
        with mock.patch("rgn.episode.week_settings", return_value={"event_locations": {n: place for n in names}}):
            s = build_script(week)
        if len(names) == 2:
            self.assertIn("It's at the Big Arts Center.", s)
            self.assertIn("at the Arts Center too.", s)

    def test_handoff_splits_campus_news(self):
        from unittest import mock
        week = json.loads(json.dumps(WEEK))
        with mock.patch("rgn.episode.carter_reads", return_value=["One.", "---", "Two."]):
            s = build_script(week)
        self.assertIn("One.\n\n[ANCHOR", s)
        self.assertIn("]\nTwo.", s)


class LookBackOff(unittest.TestCase):
    def test_listed_week_has_no_look_back(self):
        week = json.loads(json.dumps(WEEK))
        week["episode_date"] = "2026-12-14"
        week["news"]["recap"] = LastWeekRecap.RECAP
        s = build_script(week)
        self.assertNotIn("quick look back", s)
        self.assertNotIn("LAST WEEK", s)


class RecapSources(unittest.TestCase):
    def test_recap_keeps_last_weeks_news_only(self):
        import datetime as dt
        from rgn.district_calendar import Event
        from rgn.events import recap
        mon = dt.date(2026, 12, 7)
        def ev(title, d, end=None, time=True):
            day = dt.date.fromisoformat(d)
            t = dt.datetime.combine(day, dt.time(18)) if time else None
            return Event(id=title, title=title, start=day, end=end or day, time=t, all_day=not time, description="", url="")
        events = [ev("Winter Band Concert", "2026-12-01"),
                  ev("Thanksgiving Break", "2026-12-02", time=False),            # closure
                  ev("Substitute Appreciation Day", "2026-12-03", time=False),   # observance
                  ev("Regular Board Meeting", "2026-12-03"),                     # board section
                  ev("Art Show", "2026-12-04", end=dt.date(2026, 12, 8)),        # still on this week
                  ev("Robotics Expo", "2026-12-09")]                             # this week
        archived = {"news": {"campus_leads": [{"title": "Smash Bros Tournament", "date": "2026-12-01", "time": "4:00 PM"}],
                             "leads": [{"title": "Winter Band Concert", "date": "2026-12-01", "time": "6:00 PM"}]}}
        titles = [r["title"] for r in recap(mon, events, [], archived)]
        self.assertEqual(titles, ["Smash Bros Tournament", "Winter Band Concert"])
