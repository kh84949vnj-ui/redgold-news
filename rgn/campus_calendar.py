"""Jimmy Carter ECHS campus calendar (ParentSquare's public .ics feed).

ParentSquare publishes each school's public calendar events as iCalendar:
  https://www.parentsquare.com/schools/50651/calendar.ics
No key needed. Only events the school marks public are in it. The calendar
page itself needs a ParentSquare sign-in, so events have no link of their own.

  python -m rgn.campus_calendar [--week 2026-11-30]
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
from zoneinfo import ZoneInfo

from . import common as c
from .district_calendar import Event, merge_repeats

# A bare campus tag in DESCRIPTION adds nothing ("JCECHS"); anything else is kept.
CAMPUS_TAGS = re.compile(r"^(jcechs|jimmy carter( early college( high school| hs)?)?( echs)?)$", re.I)


def _unfold(text: str) -> list[str]:
    """iCalendar folds long lines: a line starting with a space or tab continues the one before."""
    out: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and out:
            out[-1] += line[1:]
        else:
            out.append(line)
    return out


def _unescape(v: str) -> str:
    return re.sub(r"\\([nN,;\\])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), v).strip()


def _when(params: dict[str, str], value: str) -> tuple[dt.date, dt.datetime | None]:
    """(date, local time or None for all-day) from a DTSTART/DTEND value."""
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        return dt.datetime.strptime(value[:8], "%Y%m%d").date(), None
    t = dt.datetime.strptime(value.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        t = t.replace(tzinfo=dt.timezone.utc)
    else:
        try:
            t = t.replace(tzinfo=ZoneInfo(params.get("TZID", "America/Chicago")))
        except Exception:
            t = t.replace(tzinfo=c.TZ)
    t = t.astimezone(c.TZ)
    return t.date(), t


def parse_ics(text: str) -> list[Event]:
    """All VEVENTs in an .ics file. Repeating events (RRULE) keep only their first date."""
    events: list[Event] = []
    cur: dict | None = None
    for line in _unfold(text):
        if line == "BEGIN:VEVENT":
            cur = {}
            continue
        if line == "END:VEVENT":
            if cur is not None and "DTSTART" in cur and cur.get("SUMMARY"):
                start, t = _when(*cur["DTSTART"])
                if "DTEND" in cur:
                    end, t_end = _when(*cur["DTEND"])
                    if t is None and end > start:
                        end -= dt.timedelta(days=1)  # all-day end dates are exclusive
                    elif t is not None:
                        end = start  # a timed event is listed on its start day
                else:
                    end = start
                desc = _unescape(cur.get("DESCRIPTION", ("", ""))[1])
                if CAMPUS_TAGS.match(desc):
                    desc = ""
                loc = _unescape(cur.get("LOCATION", ("", ""))[1])
                if loc and loc.lower() not in desc.lower() and not CAMPUS_TAGS.match(loc):
                    desc = f"{desc} Location: {loc}".strip()
                url = _unescape(cur.get("URL", ("", ""))[1])
                events.append(Event(
                    id=_unescape(cur.get("UID", ("", ""))[1]),
                    title=re.sub(r"\s+", " ", _unescape(cur["SUMMARY"][1])),
                    start=start, end=end, time=t, all_day=t is None,
                    description=re.sub(r"\s+", " ", desc),
                    url=url if url.startswith("https://") else "",
                ))
            cur = None
            continue
        if cur is None or ":" not in line:
            continue
        head, value = line.split(":", 1)
        name, *rest = head.split(";")
        params = dict(p.split("=", 1) for p in rest if "=" in p)
        if name in ("DTSTART", "DTEND"):
            cur[name] = (params, value.strip())
        elif name in ("SUMMARY", "DESCRIPTION", "LOCATION", "URL", "UID"):
            cur[name] = (params, value)
    return events


def fetch_events(start: dt.date, end: dt.date, url: str = c.CAMPUS_CALENDAR_ICS) -> list[Event]:
    """Campus events overlapping start..end (inclusive), oldest first, repeats merged."""
    r = c.get(url, headers={"Accept": "text/calendar"})
    events = [e for e in parse_ics(r.text) if not (e.end < start or e.start > end)]
    return merge_repeats(sorted(events, key=lambda x: (x.start, x.time or dt.datetime.min.replace(tzinfo=c.TZ), x.title)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--week", help="any date in the target week (default: the episode week)")
    args = ap.parse_args()
    monday = c.parse_week(args.week)
    events = fetch_events(monday, monday + dt.timedelta(days=6))
    for e in events:
        print(f"{e.when}: {e.title}" + (f" ({e.description})" if e.description else ""))
    if not events:
        print("No public campus events this week.")


if __name__ == "__main__":
    main()
