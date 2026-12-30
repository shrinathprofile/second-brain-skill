"""No LLM, no network. Run: python3 evals/test_notes.py"""
import subprocess, sys, tempfile, unittest, zipfile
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

    def form(self, kind, **values):
        """The script's own blank form, filled in. Values are given by label, with _ for spaces."""
        fill = {"Title": "Badge order", "Date": "2026-12-30", "Source": "Me, 2026-12-01", "Replaces": "None", "Search words": "a, b, c", "Evidence": "said so",
                **{k.replace("_", " "): v for k, v in values.items()}}
        return "\n".join(f"{k}: {fill.get(k, 'None' if v.startswith('<') else v)}"
                         for k, v in (x.split(": ", 1) for x in run("template", kind)[1].splitlines()))

    def put(self, text, *more):
        (self.d / "n.txt").write_text(text)
        return run("save", self.d / "n.txt", "--out", self.d, *more)

    def save(self, kind, title, body, project="general", day="2026-12-30", **more):
        first = {"learning": "What I learned", "project": "Why", "prompt": "Prompt", "brief": "Goal"}[kind]
        return self.put(self.form(kind, **{first: body, "Title": title, "Project": project, "Date": day, "Source": f"Me, {day}", "Evidence": f"{title}\n{body}", **more}))

    def test_name_and_no_overwrite(self):
        self.assertIn("Leave it where", self.save("learning", "Token limit!", "x")[1]); self.save("learning", "Token limit!", "y")
        self.assertEqual(sorted(p.name for p in self.d.glob("*.docx")),
                         ["2026-12-30-learning-token-limit-2.docx", "2026-12-30-learning-token-limit.docx"])

    def test_lint_refuses_a_bad_form(self):
        good = self.form("project", Why="It was cheaper.")
        for old, new, want in (("Title: Badge order", "Title: Meeting notes 12", "Title: too general"), ("Date: 2026-12-30", "Date: 2031-01-01", "Date: use a real"),
                               ("Me, 2026-12-01", "Me", "Source: give"), ("Me, 2026-12-01", "Me, 2026-99-99", "Source: give"), ("Me, 2026-12-01", "Me, 2026-12-31", "Source: give"),
                               ("a, b, c", "a, a, a", "Search words: give"), ("a, b, c", "a", "Search words: give"), ("Next step: None\n", "", "Next step: missing"),
                               ("Next step: None", "Next step:", "Next step: missing"), ("Why: It", "Reason: It", "Why: missing"), ("cheaper", "word " * 160, "Length: "),
                               ("Replaces: None", "Replaces: the old one", "Replaces: write"), ("Evidence: said so", "Evidence:", "Evidence: copy"), ("Type: project", "Type: memo", "Type: use one"),
                               ("cheaper", "4111 1111 1111 1111", "card number")):
            self.assertIn(old, good); code, out = self.put(good.replace(old, new))
            self.assertNotEqual(code, 0, new); self.assertIn(want, out)
        blank = self.put(run("template", "project")[1])[1]  # every problem at once
        for want in ("Title:", "Why:", "Who:", "Source:", "Search words:", "Evidence:"): self.assertIn(want, blank)
        self.assertEqual(list(self.d.glob("*.docx")), [])
        code, out = self.put(good)
        self.assertEqual(code, 0, out); self.assertIn("SAVED 2026-12-30-project-badge-order.docx", out); self.assertNotIn("ASK", out)
        self.assertNotIn("said so", " ".join(p.text for p in Document(next(self.d.glob("*.docx"))).paragraphs))  # evidence is not kept
        self.assertIn("[TBC] gaps", self.put(good.replace("Me, 2026-12-01", "[TBC]"))[1])
        self.assertIn("email address", self.put(good.replace("cheaper", "from jo@example.com"))[1])

    def test_setup_gives_one_zip_with_every_file_in_its_folder(self):
        forms = {"n1": self.form("project", Title="Contoso supplies badges", Project="Office move", Why="Cheaper.", Date="2026-12-09"),
                 "n2": self.form("project", Title="Launch needs testing", Project="Website", Why="Two bugs."),
                 "n3": self.form("learning", Title="Split long topics", What_I_learned="Short topics work."),
                 "n4": self.form("learning", Title="Invented cost figure", What_I_learned="It cost $900."),
                 "b1": self.form("brief", Title="Office move brief", Project="Office move", Goal="Move offices."),
                 "b2": self.form("brief", Title="Website brief", Project="Website", Goal="New site.")}
        for n, text in forms.items(): (self.d / f"{n}.txt").write_text(text)
        code, out = run("save", *(self.d / f"{n}.txt" for n in forms), self.d / "gone.txt", "--out", self.d / "saved")
        self.assertNotEqual(code, 0); self.assertEqual(out.count("SAVED"), 5)
        for want in ("n4.txt: Note not saved", '"900"', "gone.txt:", "5 saved, 2 not saved"): self.assertIn(want, out)
        self.assertIn("one note at a time", run("save", self.d / "n1.txt", self.d / "n2.txt", "--source", self.d / "x.docx")[1])
        code, out = run("rollup", *(self.d / "saved").glob("*.docx"), "--out", self.d / "r")
        self.assertEqual(code, 0, out); self.assertIn("second-brain-folders.zip: 5 files", out)
        with zipfile.ZipFile(self.d / "r/second-brain-folders.zip") as z:
            z.extractall(self.d / "x"); names = {n for n in z.namelist() if not n.endswith("/")}
        root = "second-brain/"
        self.assertEqual(names, {root + "notes/notes-2026-12.docx", root + "projects/office-move/office-move-2026-12.docx", root + "projects/website/website-2026-12.docx",
                                 root + "projects/office-move/2026-12-30-brief-office-move-brief.docx", root + "projects/website/2026-12-30-brief-website-brief.docx"})
        self.assertEqual(sorted(p.name for p in (self.d / "x/second-brain").iterdir()), ["archive", "notes", "projects"])
        self.assertIn("Contoso supplies badges", [p.text for p in Document(self.d / "x/second-brain/projects/office-move/office-move-2026-12.docx").paragraphs])

    def test_a_saved_prompt_keeps_its_own_labels(self):
        out = self.put(self.form("prompt", Prompt="Write a note.\nTitle: [x]\nDate: [y] 99\n" + "word " * 300))
        self.assertEqual(out[0], 0, out[1])
        text = [p.text for p in Document(next(self.d.glob("*.docx"))).paragraphs]
        self.assertEqual(text[3:6], ["Prompt: Write a note.", "Title: [x]", "Date: [y] 99"])

    def test_facts_must_be_in_the_evidence(self):
        ev = "Priya Shah: we will pay $500k to Contoso, launch on 14 March 2027, eight desks, cut 12.5%. Lift closed 3-5 June. Open at 10:30."
        for ok in ("Contoso gets $500k.", "We launch on 14 March 2027.", "There are eight desks.", "It drops 12.5%.", "The lift is shut 3-5 June, then opens at 10:30.", "We wait until March."):
            code, out = self.save("project", "Badge order", ok, Evidence=ev)
            self.assertEqual(code, 0, ok + out); self.assertNotIn("ASK", out, ok)
        for bad, want in (("It costs $600k.", "600k"), ("It costs $500m.", "500m"), ("It costs $500 million.", "million"), ("We launch on 15 March.", '"15"'), ("We launch in 2028.", "2028"),
                          ("There are 8 desks.", '"8"'), ("We wait until April.", "April"), ("It drops 125%.", '"125"')):
            code, out = self.save("project", "Badge order", bad, Evidence=ev)
            self.assertNotEqual(code, 0, bad); self.assertIn(want, out); self.assertIn("exactly as the source does", out)
        out = self.save("project", "Badge order", "We agreed it with Fabrikam.", Evidence=ev, Who="Priya Shah and Sam Lee")[1]
        self.assertIn("not in the evidence: Fabrikam, Sam, Lee.", out); self.assertIn("SAVED", out)

    def test_facts_from_an_attached_file(self):
        d = Document(); d.add_paragraph("Movers come on 24 January."); d.save(self.d / "minutes.docx")
        form = lambda day: self.form("project", Title="Movers booked", Why=f"They come on {day} January.", Evidence="")
        self.assertIn("match the source file", self.put(form(24), "--source", self.d / "minutes.docx")[1])
        self.assertIn('"17" is not', self.put(form(17), "--source", self.d / "minutes.docx")[1])
        self.assertIn("no text could be read", self.put(form(24), "--source", self.d / "gone.docx")[1])

    def test_secret_blocked_but_normal_words_allowed(self):
        code, out = self.save("learning", "Conn setup", "Cause: x\nclient_secret = abc123456789")
        self.assertNotEqual(code, 0); self.assertIn("What I learned: looks like a password", out); self.assertNotIn("abc123456789", out)
        self.assertNotEqual(self.save("learning", "Conn setup", "The password is Hunter2024!")[0], 0)
        for fine in ("The password reset flow was slow.", "The password is changed every 90 days."): self.assertEqual(self.save("learning", "Password reset", fine)[0], 0)

    def test_rollup_keeps_every_note_and_is_repeatable(self):
        self.save("learning", "Token limit in HR agent", "Instructions passed the character limit so the agent ignored rules. Moved detail into a skill file.")
        self.save("learning", "HR agent ignored rules", "Agent ignored rules because instructions passed the character limit. Moved detail into a skill file.")
        self.save("prompt", "Ticket sorting prompt", "Sort helpdesk tickets into access, hardware and software categories.")
        for day, name in (("2026-12-01", "HR Agent"), ("2026-12-09", "hr-agent"), ("2026-11-30", "hr agent")):
            self.save("project", f"Office status {day}", f"Status on {day}", name, day)
        self.save("brief", "HR agent brief", "Answer HR questions", "HR agent")
        (self.d / "bad.docx").write_text("not a word file")
        files = sorted(self.d.glob("*.docx"))
        one = next(f for f in files if "token" in f.name)
        code, out = run("rollup", *files, one, "--out", self.d / "r1")
        self.assertEqual(code, 0, out)
        for want in ("7 attached notes read, dated 2026-11-30 to 2026-12-30. 1 exact repeats", "all 6 are in", "did not attach",
                     "hr-agent-2026-12.docx: 2 notes. Belongs in projects/hr-agent.", "hr-agent-2026-11.docx: 1 notes",
                     "notes-2026-12.docx: 3 notes. Belongs in notes.", "second-brain/projects/hr-agent/2026-12-30-brief-hr-agent-brief.docx", "bad.docx"):
            self.assertIn(want, out)
        text = [p.text for p in Document(self.d / "r1/hr-agent-2026-12.docx").paragraphs]
        self.assertLess(text.index("Office status 2026-12-09"), text.index("Office status 2026-12-01"))
        out = run("rollup", *(self.d / "r1").glob("*.docx"), *files, "--out", self.d / "r2")[1]
        self.assertIn("all 6 are in", out)  # adding to an existing monthly file changes nothing
        self.assertIn("not replaced", run("rollup", *files, "--out", self.d / "r2")[1])

    def test_old_notes_are_marked_not_rewritten(self):
        self.save("project", "Launch in May", "The team is free.\nStatus: on track", day="2026-12-01")
        self.save("project", "Budget is 10k", "Finance said so.", day="2026-12-02")
        old = sorted(self.d.glob("*.docx"))
        self.save("project", "Launch moves to June", "Late supplier.", day="2026-12-20", Replaces="launch in may (2026-12-01)")
        self.save("project", "Budget may be 8k", "Agreed.", day="2026-12-21", Replaces="Lost note (2026-11-01)")
        out = run("rollup", *self.d.glob("*.docx"), "--out", self.d / "r1")[1]
        for want in ('Marked Outdated: "Launch in May"', 'Not found, so not marked: "Lost note" (2026-11-01). Check the title, or attach the roll-up file that covers 2026-11', "all 4 are in"):
            self.assertIn(want, out)
        text = [p.text for p in Document(self.d / "r1/notes-2026-12.docx").paragraphs]
        mark = 'Status: Outdated. See "Launch moves to June" (2026-12-20).'
        self.assertEqual(text[text.index("Launch in May") + 2:][:4], [mark, "What changed or was decided: None", "Why: The team is free.", "Status: on track"])
        # the marked file plus the unmarked originals, in either order: one copy each, mark kept once
        rolled = self.d / "r1/notes-2026-12.docx"
        for name, files in (("r2", [*old, rolled]), ("r3", [rolled, *old])):
            self.assertIn("all 4 are in", run("rollup", *files, "--out", self.d / name)[1])
            self.assertEqual([p.text for p in Document(self.d / name / "notes-2026-12.docx").paragraphs], text)

    def test_note_from_an_earlier_month_is_marked_when_its_file_is_attached(self):
        for t in ("Launch in May", "Budget is 10k"): self.save("project", t, "Agreed.", "web", "2026-11-01")
        run("rollup", *self.d.glob("*.docx"), "--out", self.d / "nov")
        for f in self.d.glob("*.docx"): f.unlink()
        self.save("project", "Launch moves to June", "Agreed.", "web", "2026-12-30", Replaces="Launch in May (2026-11-01)")
        new = next(self.d.glob("*.docx"))
        self.assertIn("Not found", run("rollup", new, "--out", self.d / "r1")[1])
        out = run("rollup", new, self.d / "nov/web-2026-11.docx", "--out", self.d / "r2")[1]
        self.assertIn("Marked Outdated", out); self.assertIn("web-2026-11.docx: 2 notes", out)

    def test_rollup_splits_long_files(self):
        for i in range(5): self.save("learning", f"Long body {i}", "x" * 10000)
        out = run("rollup", *self.d.glob("*.docx"), "--out", self.d / "r")[1]
        self.assertIn("notes-2026-12.docx: 3 notes", out); self.assertIn("notes-2026-12-part2.docx: 2 notes", out)

    def test_a_long_setup_gives_one_file_a_year(self):
        for day in ("2025-03-04", "2025-11-20", "2026-07-01", "2026-12-09"): self.save("project", f"Badge step {day}", "Done.", "web", day)
        files = list(self.d.glob("*.docx"))
        out = run("rollup", *files, "--out", self.d / "y", "--by", "year")[1]
        for want in ("web-2025.docx: 2 notes", "web-2026.docx: 2 notes", "all 4 are in", "second-brain/projects/web/web-2025.docx"): self.assertIn(want, out)
        out = run("rollup", *(self.d / "y").glob("*.docx"), "--out", self.d / "m")[1]  # nothing is lost going back to months
        self.assertIn("all 4 are in", out); self.assertIn("web-2025-03.docx: 1 notes", out)

    def test_rollup_one_note(self):
        self.save("learning", "Only one", "Only note")
        self.assertIn("all 1 are in", run("rollup", *self.d.glob("*.docx"), "--out", self.d / "r")[1])

    def test_check(self):
        self.assertIn("Belongs in projects/hr", self.save("brief", "HR agent brief", "Answer HR questions", "HR")[1])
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
