"""Board agenda items -> lines an anchor can read.

Same wording as prompter/js/board.js (tests/test_board.py checks they match),
so an item picked on the Story Desk reads the same as one picked in the
prompter's board panel.
"""
from __future__ import annotations

import re

PREFIXES = [
    (r"^consider and take (possible )?action (to|on) ", "whether to "),
    (r"^approval to ", "whether to "),
    (r"^approval of ", "whether to approve "),
    (r"^recognition of ", "a recognition of "),
    (r"^report on ", "a report on "),
    (r"^announcement of ", "an announcement of "),
    (r"^discussion (of|on) ", "a discussion of "),
    (r"^discuss ", "a discussion of "),
    (r"^update on ", "an update on "),
]

COMMON = set((
    "purchase purchases approval books book recommended library report reports renewal "
    "license licenses order change memorandum understanding project services service replacement renovation "
    "renovations field plan plans semester year exam textbooks program programs support professional development "
    "instructional additional district-wide districtwide exterior door doors gate numbering signage window film "
    "resistant quotation through purchasing cooperative cooperatives contract contracts agreement policy update "
    "budget transfer amendments open period tax collectors' recognition observance improvement campus targeted "
    "goals benchmark aligned action recommendations time use tracker self-assessment instrument architectural "
    "entry hardening key cores cooling tower crew cab passenger van sports complex baseball users user special "
    "education department's department appraiser called meeting recognitions student students school"
).split())

CAP = re.compile(r"^[A-Z][a-z'-]*$")


def _plain_case(s: str) -> str:
    words = s.split(" ")
    is_name = lambda w: bool(CAP.match(w)) and w.lower() not in COMMON
    out = []
    for i, w in enumerate(words):
        if w.lower() in COMMON and CAP.match(w) and not (i > 0 and is_name(words[i - 1])):
            out.append(w.lower())
        else:
            out.append(w)
    return " ".join(out)


def plain_item(text: str) -> str:
    t = re.sub(r",?\s*(presented by|item lead:).*", "", str(text), flags=re.I)
    t = re.sub(r"\s*\((texas )?government code[^)]*\)", "", t, flags=re.I)
    t = re.sub(r"\s*\([^)]*\)\s*$", "", t)
    t = re.sub(r"[\s.:-]+$", "", t).strip()
    for pat, lead in PREFIXES:
        if re.match(pat, t, re.I):
            rest = re.sub(pat, "", t, count=1, flags=re.I)
            if lead.endswith("approve ") and re.match(
                    r"(purchase|memorandum|change order|agreement|contract|report|renewal|policy|budget|donation)", rest, re.I):
                rest = "the " + rest
            return lead + _plain_case(rest)
    return "the " + _plain_case(re.sub(r"^the\s+", "", t, flags=re.I))


def _say_time(t: str) -> str:
    m = re.search(r"(\d{1,2}):(\d\d) ([AP])M", t or "", re.I)
    if not m:
        return t
    return f"{m.group(1)}{'' if m.group(2) == '00' else ':' + m.group(2)} {m.group(3).lower()}.m."


def meeting_when(when: str) -> tuple[str, str]:
    parts = str(when).split(",")
    return parts[0].strip(), _say_time(parts[-1].strip())


def _intro(meeting: dict) -> str:
    day, time = meeting_when(meeting["when"])
    end = "" if time.endswith(".") else "."
    title = str(meeting.get("title", "")).strip()
    if re.match(r"(regular|special|called)", title, re.I) or re.search(r"workshop", title, re.I):
        return f"The school board meets {day} at {time}{end}"
    name = re.sub(r"\s*meeting$", "", title, flags=re.I).lower()
    return f"The school board's {name} meets {day} at {time}{end}"


def board_line(meeting: dict, item: dict | None, first: bool) -> str:
    if item is None:
        return f"{_intro(meeting)} The agenda will be posted on BoardBook."
    phrase = plain_item(item["text"])
    long = " [SIMPLIFY: put this in your own words]" if len(phrase.split()) > 16 else ""
    if first:
        return f"{_intro(meeting)} One thing on the agenda is {phrase}.{long}"
    return f"The board will also look at {phrase}.{long}"


# ---------------------------------------------------------------- summary
# Several checked items from one meeting become one short paragraph that
# groups them by kind instead of one line per item (same as boardSummary in
# prompter/js/board.js).

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
NUMBERS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
KINDS = [
    ("recognize", re.compile(r"^recognition of ", re.I)),
    ("vote", re.compile(r"^(approval (of|to)|consider and take (possible )?action (to|on)) ", re.I)),
    ("report", re.compile(r"^report on |\breport$", re.I)),
]


def _clean_title(text: str) -> str:
    t = re.sub(r",?\s*(presented by|item lead:).*", "", str(text), count=1, flags=re.I)
    t = re.sub(r"\s*\((texas )?government code[^)]*\)", "", t, flags=re.I)
    t = re.sub(r"\s*\([^)]*\)\s*$", "", t, count=1)
    return re.sub(r"[\s.:-]+$", "", t, count=1).strip()


def _trim_tail(s: str) -> str:
    out = re.sub(rf"(\S)\s*[-–,]?\s+({MONTHS})\b.*$", r"\1", s, count=1, flags=re.I)
    out = re.sub(r"\s+in observance of .*$", "", out, count=1, flags=re.I)
    out = re.sub(r"\s+(through|via|by the) .*$", "", out, count=1, flags=re.I)
    out = re.sub(r"\s+for the (spring|fall|summer) \d{4} semester\b", "", out, count=1, flags=re.I)
    out = re.sub(r"\s+for the \d{4}[-–]\d{2,4} (school )?year.*$", "", out, count=1, flags=re.I)
    out = re.sub(r"\s+quotation\b.*$", "", out, count=1, flags=re.I)
    out = re.sub(r"[\s,.:-]+$", "", out, count=1).strip()
    return out or s


def _summary_part(item: dict) -> tuple[str, str]:
    t = _clean_title(item["text"])
    kind = next((k for k, rx in KINDS if rx.search(t)), "other")
    if kind == "recognize":
        return kind, _plain_case(_trim_tail(re.sub(r"^recognition of ", "", t, count=1, flags=re.I)))
    if kind == "report":
        rest = re.sub(r"\s*:.*$", "", _trim_tail(t), count=1)
        return kind, ("a " if re.match(r"report on ", rest, re.I) else "the ") + _plain_case(rest)
    if kind == "vote":
        rest = _trim_tail(KINDS[1][1].sub("", t, count=1))
        mou = re.match(r"memorandum of understanding (between .+? and (.+?)|with (.+?))( for .*)?$", rest, re.I)
        if mou:
            rest = "an agreement with " + (mou.group(2) or mou.group(3))
        elif re.match(r"memorandum of understanding ", rest, re.I):
            rest = re.sub(r"^memorandum of understanding ", "an agreement ", rest, count=1, flags=re.I)
        elif re.match(r"purchase (for|of) ", rest, re.I):
            rest = "buying " + re.sub(r"^purchase (for|of) ", "", rest, count=1, flags=re.I)
        elif re.search(r" purchase$", rest, re.I):
            return kind, "buying " + _plain_case(re.sub(r" purchase$", "", rest, count=1, flags=re.I)) + "s"
        elif re.match(r"change order ", rest, re.I):
            rest = "a " + rest
        return kind, _plain_case(rest)
    return kind, plain_item(item["text"])


def _join_and(items: list[str]) -> str:
    return "".join(items) if len(items) < 2 else f"{', '.join(items[:-1])} and {items[-1]}"


def _count_word(n: int) -> str:
    return NUMBERS[n] if n < len(NUMBERS) else str(n)


def _clause(kind: str, subjects: list[str]) -> str:
    n = len(subjects)
    most = 3 if kind == "recognize" else 2  # recognitions are short names
    named = subjects[:2] if n > most else list(subjects)
    if len(named) > 1 and all(s.startswith("buying ") for s in named):
        named = [s if i == 0 else s[7:] for i, s in enumerate(named)]
    if n <= most:
        more = _join_and(named)
    elif kind == "recognize":
        more = _join_and(named + [f"{_count_word(n - 2)} others"])
    else:
        more = f"{_count_word(n)} items, including {_join_and(named)}"
    verb = {"recognize": "recognize", "vote": "vote on", "report": "hear"}.get(kind, "look at")
    return f"{verb} {more}"


def board_summary(meeting: dict, items) -> str:
    """One paragraph for all checked items of one meeting, grouped by kind.
    None in `items` means "just mention the meeting" (agenda not posted)."""
    real = [it for it in items or [] if it]
    if not real:
        return f"{_intro(meeting)} The agenda will be posted on BoardBook."
    groups: dict[str, list[str]] = {}
    for it in real:
        kind, subject = _summary_part(it)
        if subject not in groups.setdefault(kind, []):
            groups[kind].append(subject)
    order = [k for k in ("recognize", "vote", "report", "other") if k in groups]
    starts = ["Board members will", "They'll also", "Plus, they'll", "And they'll"]
    sentences = [f"{starts[i]} {_clause(k, groups[k])}." for i, k in enumerate(order)]
    long = " [SIMPLIFY: put this in your own words]" if any(len(s.split()) > 24 for s in sentences) else ""
    return f"{_intro(meeting)} {' '.join(sentences)}{long}"


def item_key(meeting: dict, item: dict | None) -> str:
    return f"{meeting['url']}#{item['number'] if item else 'meeting'}"
