"""Python board wording must match prompter/js/board.js."""
import json
import subprocess
import unittest
from pathlib import Path

from rgn.board import board_line, board_summary, plain_item

ROOT = Path(__file__).resolve().parent.parent
MEETING = {"when": "Wednesday, November 18, 6:00 PM", "title": "Regular Meeting", "url": "u", "agenda_pending": False}
ITEMS = json.loads((ROOT / "tests" / "fixtures" / "board-items.json").read_text())


class BoardWording(unittest.TestCase):
    def test_matches_javascript(self):
        js = (
            "import('" + (ROOT / "prompter/js/board.js").as_posix() + "').then(m => {"
            "const items = " + json.dumps(ITEMS) + "; const mt = " + json.dumps(MEETING) + ";"
            "console.log(JSON.stringify(items.map((it, i) => m.boardLine(mt, it, i === 0)).concat([m.boardLine(mt, null, true)])));})"
        )
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
        expected = json.loads(out)
        got = [board_line(MEETING, it, i == 0) for i, it in enumerate(ITEMS)] + [board_line(MEETING, None, True)]
        self.assertEqual(got, expected)

    def test_summary_matches_javascript(self):
        # Every way of picking 1-7 items from a sliding window of the agenda.
        sets = [ITEMS[i:i + n] for n in range(1, 8) for i in range(0, len(ITEMS) - n + 1)]
        sets += [[None], [ITEMS[0], ITEMS[7], ITEMS[13], ITEMS[24]]]
        js = (
            "import('" + (ROOT / "prompter/js/board.js").as_posix() + "').then(m => {"
            "const sets = " + json.dumps(sets) + "; const mt = " + json.dumps(MEETING) + ";"
            "console.log(JSON.stringify(sets.map((s) => m.boardSummary(mt, s))));})"
        )
        # Sent on stdin: as a -e argument it is too long for Linux.
        out = subprocess.run(["node", "--input-type=commonjs", "-"], input=js, capture_output=True, text=True, check=True).stdout
        self.assertEqual([board_summary(MEETING, s) for s in sets], json.loads(out))

    def test_summary_groups_by_kind(self):
        picks = [it for it in ITEMS if it["number"] in ("5.1", "5.2", "5.3", "7.1.1", "7.1.7")]
        self.assertEqual(
            board_summary(MEETING, picks),
            "The school board meets Wednesday at 6 p.m. Board members will recognize Parent, Family and Community "
            "Liaisons, National School Psychologist Week and National Superintendent Day. They'll also vote on "
            "buying Dual Enrollment Textbooks for Jimmy Carter ECHS and SAT exams.")

    def test_plain_wording(self):
        self.assertEqual(plain_item("Approval of Library Books Recommended"), "whether to approve library books recommended")


if __name__ == "__main__":
    unittest.main()
