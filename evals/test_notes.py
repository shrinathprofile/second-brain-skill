"""No LLM, no network. Run: python3 evals/test_notes.py"""
import subprocess, sys, tempfile, unittest
from pathlib import Path
from docx import Document
from openpyxl import Workbook

SCRIPT = Path(__file__).parent.parent / "scripts" / "notes.py"


def run(*a):
    p = subprocess.run([sys.executable, str(SCRIPT), *map(str, a)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class T(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)

    def save(self, kind, title, body, project="general", day="2026-12-30"):
        (self.d / "b.txt").write_text(body)
        return run("save", "--type", kind, "--title", title, "--project", project, "--body", self.d / "b.txt", "--date", day, "--out", self.d)

    def test_name_and_no_overwrite(self):
        self.assertIn("Leave it where", self.save("learning", "Token limit!", "What I learned: x")[1]); self.save("learning", "Token limit!", "y")
        self.assertEqual(sorted(p.name for p in self.d.glob("*.docx")),
                         ["2026-12-30-learning-token-limit-2.docx", "2026-12-30-learning-token-limit.docx"])

    def test_secret_blocked_but_normal_words_allowed(self):
        code, out = self.save("learning", "Conn", "Cause: x\nclient_secret = abc123456789")
        self.assertNotEqual(code, 0); self.assertIn("line 2", out); self.assertNotIn("abc123456789", out)
        self.assertEqual(self.save("learning", "Password reset", "The password reset flow was slow.")[0], 0)

    def test_rollup_keeps_every_note_and_is_repeatable(self):
        self.save("learning", "Token limit in HR agent", "Instructions passed the character limit so the agent ignored rules. Moved detail into a skill file.")
        self.save("learning", "HR agent ignored rules", "Agent ignored rules because instructions passed the character limit. Moved detail into a skill file.")
        self.save("prompt", "Ticket sorting prompt", "Sort helpdesk tickets into access, hardware and software categories.")
        for day, name in (("2026-12-01", "HR Agent"), ("2026-12-09", "hr-agent"), ("2026-11-30", "hr agent")):
            self.save("project", f"Update {day}", f"Status on {day}", name, day)
        self.save("brief", "HR agent brief", "Goal: answer HR questions", "HR agent")
        (self.d / "bad.docx").write_text("not a word file")
        files = sorted(self.d.glob("*.docx"))
        one = next(f for f in files if "token" in f.name)
        code, out = run("rollup", *files, one, "--out", self.d / "r1")
        self.assertEqual(code, 0, out)
        for want in ("7 attached notes read, dated 2026-11-30 to 2026-12-30. 1 exact repeats", "all 6 are in", "did not attach",
                     "hr-agent-2026-12.docx: 2 notes. Belongs in projects/hr-agent.", "hr-agent-2026-11.docx: 1 notes",
                     "notes-2026-12.docx: 3 notes. Belongs in notes.", "(brief, keep", "bad.docx"):
            self.assertIn(want, out)
        self.assertEqual(out.count("Possible duplicate:"), 1); self.assertIn("HR agent ignored rules", out)
        text = [p.text for p in Document(self.d / "r1/hr-agent-2026-12.docx").paragraphs]
        self.assertLess(text.index("Update 2026-12-09"), text.index("Update 2026-12-01"))
        out = run("rollup", *(self.d / "r1").glob("*.docx"), *files, "--out", self.d / "r2")[1]
        self.assertIn("all 6 are in", out)  # adding to an existing monthly file changes nothing
        self.assertIn("not replaced", run("rollup", *files, "--out", self.d / "r2")[1])

    def test_old_notes_are_marked_not_rewritten(self):
        self.save("project", "Launch in May", "Why: The team is free.\nStatus: on track", day="2026-12-01")
        self.save("project", "Budget is 10k", "Why: Finance said so.", day="2026-12-02")
        old = sorted(self.d.glob("*.docx"))
        self.save("project", "Launch moves to June", "Why: Late supplier.\nReplaces: launch in may (2026-12-01)", day="2026-12-20")
        self.save("project", "Budget may be 8k", "Replaces: Lost note (2026-11-01)", day="2026-12-21")
        out = run("rollup", *self.d.glob("*.docx"), "--out", self.d / "r1")[1]
        for want in ('Marked Outdated: "Launch in May"', 'Not found, so not marked: "Lost note" (2026-11-01). Check the title, or attach the 2026-11 roll-up', "all 4 are in"):
            self.assertIn(want, out)
        text = [p.text for p in Document(self.d / "r1/notes-2026-12.docx").paragraphs]
        mark = 'Status: Outdated. See "Launch moves to June" (2026-12-20).'
        self.assertEqual(text[text.index("Launch in May") + 2:][:3], [mark, "Why: The team is free.", "Status: on track"])
        # the marked file plus the unmarked originals, in either order: one copy each, mark kept once
        rolled = self.d / "r1/notes-2026-12.docx"
        for name, files in (("r2", [*old, rolled]), ("r3", [rolled, *old])):
            self.assertIn("all 4 are in", run("rollup", *files, "--out", self.d / name)[1])
            self.assertEqual([p.text for p in Document(self.d / name / "notes-2026-12.docx").paragraphs], text)

    def test_note_from_an_earlier_month_is_marked_when_its_file_is_attached(self):
        for t in ("Launch in May", "Budget is 10k"): self.save("project", t, "Why: Agreed.", "web", "2026-12-01")
        run("rollup", *self.d.glob("*.docx"), "--out", self.d / "dec")
        for f in self.d.glob("*.docx"): f.unlink()
        self.save("project", "Launch moves to June", "Replaces: Launch in May (2026-12-01)", "web", "2027-01-08")
        jan = next(self.d.glob("*.docx"))
        self.assertIn("Not found", run("rollup", jan, "--out", self.d / "r1")[1])
        out = run("rollup", jan, self.d / "dec/web-2026-12.docx", "--out", self.d / "r2")[1]
        self.assertIn("Marked Outdated", out); self.assertIn("web-2026-12.docx: 2 notes", out)

    def test_rollup_splits_long_files(self):
        for i in range(5): self.save("learning", f"Long {i}", "x" * 10000)
        out = run("rollup", *self.d.glob("*.docx"), "--out", self.d / "r")[1]
        self.assertIn("notes-2026-12.docx: 3 notes", out); self.assertIn("notes-2026-12-part2.docx: 2 notes", out)

    def test_rollup_one_note(self):
        self.save("learning", "One", "Only note")
        self.assertIn("all 1 are in", run("rollup", *self.d.glob("*.docx"), "--out", self.d / "r")[1])

    def test_check(self):
        self.assertIn("Belongs in projects/hr", self.save("brief", "HR agent brief", "Goal: answer HR questions", "HR")[1])
        good = next(self.d.glob("*.docx"))
        self.assertIn("Ready to add", run("check", good)[1])
        d = Document(); d.add_table(1, 1).cell(0, 0).text = "password: hunter2222"; d.save(self.d / "t.docx")
        (self.d / "same.docx").write_bytes(good.read_bytes()); (self.d / "x.vsdx").write_text("x"); (self.d / "big.txt").write_text("a" * 40000)
        w = Workbook(); w.active["A1"] = "api_key=abcdef123456"; w.save(self.d / "k.xlsx")
        out = run("check", good, *(self.d / n for n in ("t.docx", "same.docx", "x.vsdx", "big.txt", "k.xlsx")))[1]
        for want in ("t.docx: 1 line(s)", "t.docx: has a table", "same.docx: same text", "x.vsdx: this file type", "big.txt: 40,000", "k.xlsx: 1 line(s)"):
            self.assertIn(want, out)
        self.assertNotIn("hunter2222", out); self.assertNotIn("Ready", out)
        self.assertIn("51 files. People", run("check", *[good] * 51)[1]); self.assertIn("No project brief", run("check", self.d / "big.txt")[1])


if __name__ == "__main__":
    unittest.main()
