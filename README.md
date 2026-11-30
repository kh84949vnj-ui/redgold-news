# Red Gold News prep scripts

Weekly prep for the Red Gold News program at Jimmy Carter Early College High
School (La Joya ISD). These scripts take over the repetitive prep work. Students
still do the reporting.

Phase 1 (this folder): one dated prep doc with the weather read and a news tip
sheet, generated the day before recording. The menu read (breakfast and lunch
for each school day) comes from the lajoya-menus project, which saves the
district's High School menu as `output/menus.csv` every day; set
`RGN_MENU_CSV` to read a different copy.

## Setup (once)

```bash
cd redgold-news
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then fill in .env (never commit it)
```

## Weekly run

```bash
python -m rgn.weekly
```

That makes `output/<monday>/`:

| File | What it is |
|---|---|
| `RGN Prep <monday>.docx` / `.txt` | The weekly doc: weather read and tip sheet |
| `RGN Script <monday>.txt` | Full episode script draft in the weekly doc format (also `prompter/scripts/current.json`) |
| `weather.csv` | Day, high, low, rain chance, conditions (for Canva Bulk Create or Phase 2 graphics) |
| `week.json` | Data for the student page (also copied to `site/week.json`) |
| `tip_sheet.txt` | Only when you run `python -m rgn.events` by itself |

Options:

- `--week 2026-11-30` targets the week with that date. The default is the episode week. Episodes are recorded on Friday or Monday and always air as Monday's episode for that Monday through Friday. Run on a Monday, the scripts use that same week. Run on any other day (for example Thursday before a Friday recording), they use the next Monday.
- `--board-picks FILE` adds school board agenda items to the news block (a JSON
  list of item keys). By default it reads `output/<monday>/board_picks.json`,
  which Claude saves from the items checked on the Story Desk
  (its `picks/<episode date>` record). The wording matches the prompter's board
  panel (`rgn/board.py`, checked against `prompter/js/board.js` by
  `tests/test_board.py`), and the prompter shows those items as checked.
- `--publish` commits and pushes the episode script so the live prompter loads it
  (run it on the `main` branch). The script only uses public sources: the
  district calendar and the NWS forecast, with anchor names as `[ANCHOR 1]` /
  `[ANCHOR 2]` placeholders. Flagged topics appear as adviser notes, never as reads.

Each piece also runs by itself: `python -m rgn.weather`, `python -m rgn.events`.

## Where the data comes from

- **School days.** The district calendar on lajoyaisd.com. It is a ParentSquare site fed from a Google Calendar, with a public JSON feed at `/api/calendars/145985/events`. All-day events with words like "Break", "Closed", "Student Holiday" or "Staff Development" count as no-school days. The weather read and tip sheet skip those days.
- **Campus calendar.** Jimmy Carter ECHS's public ParentSquare calendar feed (`https://www.parentsquare.com/schools/50651/calendar.ics`, set in `rgn/common.py`). Its events for the week go on the tip sheet and the Story Desk as "Jimmy Carter calendar leads", and into the script draft as bracketed `[CAMPUS CALENDAR ...]` notes next to the campus story, not as reads. Events already on the district calendar that day are skipped. Run `python -m rgn.campus_calendar` to see a week by itself.
- **Weather.** api.weather.gov for La Joya (the Brownsville office's grid point). The low is the overnight low before each school day. NWS forecasts only reach about 7 days out, so run this the day before recording. The read starts with "Welcome back from ___" when most of the previous week was a break, and it mentions any no-school days in the week.
- **Tip sheet.** Lists district calendar events for Monday through Sunday with links. The board section only appears when the board or a board committee meets that week. It pulls from BoardBook (org 3263), lists the agenda items with procedure removed, and tags some items "[student interest]". If a board meeting is on the district calendar but its agenda isn't posted yet, the sheet says so.
- **Pasted posts.** Facebook and ParentSquare aren't read automatically. Students paste a post into the Story Desk's "From Facebook and other posts" box (saved under `pasted/<episode date>/posts`). Claude saves those to `output/<monday>/pasted_posts.json` (or pass `--pasted FILE`); the tip sheet lists them and the script draft adds each as a bracketed `[PASTED LEAD ...]` note, never as a read. They are kept out of `week.json` because that file is public.
- **Sensitive topics.** Anything that matches `data/sensitive_keywords.txt` is marked FLAGGED with no lead text, so an adult decides how to cover it. Edit that list as needed.

## Student page

`site/index.html` is the shareable Story Desk page. It shows the week in episode
order: news leads (block 3) and weather (block 5). Each read has a
copy button. Flagged items show "See adviser" and have no copy button. The page
reads `site/week.json`, so updating it each week is a re-publish of that one file
after `python -m rgn.weekly`.

`site-script/index.html` was the Episode Script page; it now points to the prompter, where scripts are written and read.

Weather timing: NWS's 7-day text forecast often stops at Thursday when you prep
the week before. Friday then comes from NWS grid data (marked "Early outlook"),
which can still shift. If you prep on Thursday for a
Friday recording, next Thursday and Friday won't have forecasts yet. In that
case the read covers through the last day it has ("through Wednesday") instead
of leaving gaps. Rerun the morning of recording to get the most days.

## Scheduling

Recording is on Friday or Monday, so run it the morning of recording. For example,
every Friday at 7 AM covers a Friday recording. On a Monday recording, run it by hand
that morning to get fresher weather:

- Mac/Linux, using `crontab -e`:
  `0 7 * * 5 cd /path/to/redgold-news && .venv/bin/python -m rgn.weekly`
- Windows: use Task Scheduler with the same command.

## Rules this project follows

- Keys live in `.env`, which is listed in `.gitignore`.
- Generated docs use one font, black text and bold headings, nothing else.
- Phase 2 involves footage of minors. Plan on local processing (local Whisper) and check district policy before sending any footage to an outside service.

## Phase 2 (not built yet)

The weather overlays can be made from `weather.csv`: transparent PNGs placed
over the Canva background, then joined with ffmpeg. The other Phase 2 pieces are
the student voices auto-cut, review notes, and compile-from-rundown.
