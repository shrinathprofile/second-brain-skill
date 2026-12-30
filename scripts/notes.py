#!/usr/bin/env python3
"""Second brain notes. Uses only packages in the Microsoft 365 Copilot sandbox.

  notes.py template learning                         blank form for one type of note
  notes.py save note.txt [--source meeting.docx ...]  check the filled-in form against its rules and its source, then write the Word note
  notes.py save a.txt b.txt c.txt ...                the same for several notes; one bad note does not stop the rest
  notes.py rollup a.docx b.docx ... --out rolled     one file per project per month (or --by year), newest first; marks outdated notes;
                                                     also second-brain-folders.zip, with every file already in its folder
  notes.py check  a.docx b.pdf ...                   is this set ready to share in a Workspace?
"""
import argparse
import calendar
import html
import re
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

from docx import Document

# The one list behind the blank form, the checks and the Word note.
FORM = {
    "learning": ["What I learned", "Why it matters", "Next time", "Source"],
    "project": ["What changed or was decided", "Why", "Blocked by", "Next step", "Who", "Source"],
    "prompt": ["Purpose", "Prompt", "Weak spots"],
    "brief": ["Goal", "Owner", "People", "In scope", "Out of scope", "Key dates", "Terms we use"],
}
HEAD, TAIL = ["Title", "Type", "Project", "Date"], ["Replaces", "Search words"]
HINT = {"Title": "<specific, says what the note is about>", "Project": "general", "Source": "<name, YYYY-MM-DD>",
        "Replaces": "<exact old title (YYYY-MM-DD), or None>", "Search words": "<3 to 6, separated by commas>",
        "Evidence": "<the exact words this note is based on, copied from the source>"}
TYPES = tuple(FORM)


def labels(kind):
    return [*HEAD, *FORM[kind], *TAIL, *([] if kind == "prompt" else ["Evidence"])]


# ponytail: catches common key shapes only; use your organisation's DLP policy for real protection
SECRET = re.compile(r"AccountKey=|SharedAccessKey=|-----BEGIN [A-Z ]*PRIVATE KEY|\bsk-[\w-]{20,}|\bghp_\w{30,}"
                    r"|\beyJ[\w-]{20,}\.|\b(?:password|passwd|pwd|secret|api[_ -]?key|client[_ -]?secret)\s*[:=]\s*\S{6,}"
                    r"|\b(?:password|passwd|pwd|passcode)\s+(?:is|was)\s+(?=\S*\d)(?=\S*[a-z])\S{6,}", re.I)
CARD = re.compile(r"\b(?:\d{4}[ -]?){3}\d{4}\b|\b3[47]\d\d[ -]?\d{6}[ -]?\d{5}\b")
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.\w+|(?<![\w-])(?:\+\d|0)(?:[ ()-]?\d){8,12}\b")
MAX_CHARS = 36_000  # Microsoft's advice for SharePoint files Copilot has to search
MAX_FILES = 50      # sources per Workspace for people without Premium (300 with it)
SHAREABLE = {".docx", ".pptx", ".xlsx", ".pdf", ".txt", ".md", ".rtf", ".jpeg", ".png"}  # usable without Premium


def slug(text, fallback="note"):
    return re.sub(r"[\W_]+", "-", text.lower()).strip("-")[:60].strip("-") or fallback


def folder(project):
    return "notes" if project == "general" else f"projects/{project}"


def write_entry(doc, e, level):
    doc.add_heading(e["title"], level)
    doc.add_paragraph(f"Date: {e['date']} | Type: {e['type']} | Project: {e['project']}")
    for line in e["lines"]:
        doc.add_paragraph(line)


GENERIC = set("a an the of for from in on and my our meeting meetings note notes update updates summary weekly daily project misc general".split())


def secret(line):
    def card(digits):  # Luhn: the check digit every payment card number carries
        d = [int(c) for c in digits if c.isdigit()][::-1]
        return (sum(d[::2]) + sum(sum(divmod(2 * x, 10)) for x in d[1::2])) % 10 == 0
    return bool(SECRET.search(line)) or any(card(m.group()) for m in CARD.finditer(line))


def template(a):
    print("\n".join(f"{k}: {({'Type': a.type, 'Date': date.today()} | HINT).get(k, '<full sentence, None or [TBC]>')}"
                    for k in labels(a.type)))


def parse(lines, labels):
    """{label: its lines}. Labels only count in the form's order, so a 'Title:' inside a saved prompt stays prompt text."""
    out, at = {}, -1
    for line in lines:
        hit = next((i for i in range(at + 1, len(labels)) if line.lower().startswith(labels[i].lower() + ":")), None)
        if hit is not None:
            at = hit
            out[labels[at]] = [line[len(labels[at]) + 1:].strip()]
        elif at >= 0:
            out[labels[at]].append(line)
    return out


def text_of(form, label):
    value = "\n".join(form.get(label, [])).strip()
    return "" if re.fullmatch(r"<[^<>]+>", value) else value  # an untouched hint is an empty line


def day_of(text):
    try:
        return date.fromisoformat(text) if re.fullmatch(r"\d{4}-\d\d-\d\d", text) else None
    except ValueError:
        return None


def lint(kind, title, day, form):
    """Everything wrong with a note's form, each with its fix. It cannot tell whether a fact is true: see facts()."""
    out = []
    if sum(w not in GENERIC for w in re.findall(r"[^\W\d_]+", title.lower())) < 2:
        out.append("Title: too general. Say what the note is about.")
    if not day or day > date.today() + timedelta(1):  # one day of slack for time zones
        out.append("Date: use a real date that is not in the future, as YYYY-MM-DD.")
    for label in FORM[kind]:
        if not text_of(form, label):
            out.append(f"{label}: missing or empty. Keep the form's labels and order; write None or [TBC] if there is nothing to say.")
    words = [w.strip().lower() for w in text_of(form, "Search words").split(",") if w.strip()]
    if not 3 <= len(words) <= 6 or len(set(words)) < len(words):
        out.append("Search words: give 3 to 6 different words, separated by commas.")
    source = text_of(form, "Source")
    if source and "[TBC]" not in source:
        found = [day_of(x) for x in re.findall(r"\d{4}-\d\d-\d\d", source)]
        if not found or None in found or (day and max(found) > day) or not re.match(r"[^\W\d_]", source):
            out.append("Source: give a name and a real date (YYYY-MM-DD) no later than the note, or [TBC].")
    old = text_of(form, "Replaces")
    if old.lower().rstrip(".") not in ("", "none") and not LINK.fullmatch("Replaces: " + old):
        out.append("Replaces: write the exact old title and its date in brackets, or None.")
    if kind in ("learning", "project"):
        n = sum(len(f"{k}: {text_of(form, k)}".split()) for k in FORM[kind] if k != "Source")
        if n > 150:
            out.append(f"Length: {n} words. Keep it to 150, or split it into one idea per note.")
    return out


# '14 March' gives 14 and march; '$500k' gives 500k; '2027-03-14' stays whole
FIGURE = re.compile(r"\d+(?:[.,:/-]\d+)*[a-z]*|\b(?:thousand|million|billion)\b|\b(?:" + "|".join(calendar.month_name[1:]) + r")\b")


def facts(form, title, project, evidence):
    """(figures, names) in the note that its evidence does not contain, written the same way.
    ponytail: compares spelling, not meaning. It misses counts written as words, a name that starts a
    sentence, and a right number used for the wrong thing. A person still reads the note."""
    known = f"{evidence}\n{text_of(form, 'Source')}"
    split = lambda x: re.findall(r"[^\W_]+", x)
    seen = {w.lower() for w in split(f"{known} {project}")}
    body = {k: text_of(form, k) for k in form if k not in ("Source", *HEAD, *TAIL, "Evidence")}
    wrong = [x for x in FIGURE.findall("\n".join([title, *body.values()])) if x not in FIGURE.findall(known)]
    names = []
    for label, value in body.items():
        for sentence in re.split(r"(?<=[.!?:])\s+|\n", value.replace("[TBC]", "")):
            for w in split(sentence)[0 if label in ("Who", "Owner", "People") else 1:]:
                if w[0].isupper() and len(w) > 1 and w != "None" and w.lower() not in seen:
                    names.append(w)
    return list(dict.fromkeys(wrong)), list(dict.fromkeys(names))


def save(a):
    if a.source and len(a.note) > 1:
        sys.exit("Use --source with one note at a time, so each note is checked against its own source.")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    bad = 0
    for note in a.note:
        try:
            save_one(note, a)
        except (SystemExit, OSError, ValueError) as e:  # one bad note must not stop the rest
            print(f"{Path(note).name}: {e}")
            bad += 1
    if bad:
        sys.exit(f"{len(a.note) - bad} saved, {bad} not saved. Correct and run save again for only the ones not saved.")


def save_one(note, a):
    # control characters are not allowed in a Word file
    lines = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", Path(note).read_text(encoding="utf-8-sig")).splitlines()
    kind = next((x[5:].strip().lower() for x in lines if x.lower().startswith("type:")), "")
    if kind not in TYPES:
        sys.exit(f"Note not saved. Fix this first:\n- Type: use one of {', '.join(TYPES)}. Start from: notes.py template <type>")
    form = parse([x.strip() for x in lines if x.strip()], labels(kind))
    evidence = text_of(form, "Evidence")
    title, day = " ".join(text_of(form, "Title").split()), day_of(text_of(form, "Date"))
    project = slug(text_of(form, "Project"), "general")  # "HR Agent" and "hr-agent" are the same project
    fix = lint(kind, title, day, form)
    fix += [f"{k}: looks like a password, key or card number. Ask the user to remove it."
            for k, v in form.items() if k != "Evidence" and any(map(secret, v))]
    for f in map(Path, a.source or []):
        try:
            found = raw_lines(f)
        except Exception:
            found = None
        if not found:
            fix.append(f"--source {f.name}: no text could be read. Leave it out and copy its words into Evidence.")
        evidence += "\n" + "\n".join(found or [])
    names = []
    if kind != "prompt":
        if not evidence.strip() and not a.source:
            fix.append("Evidence: copy in the exact words this note is based on, or attach the file with --source.")
        elif evidence.strip():
            wrong, names = facts(form, title, project, evidence)
            fix += [f'"{x}" is not in the evidence. Write it exactly as the source does, or [TBC].' for x in wrong]
    if fix:
        sys.exit("Note not saved. Fix this first:\n- " + "\n- ".join(fix))
    if text_of(form, "Replaces").lower().rstrip(".") in ("", "none"):
        form.pop("Replaces", None)
    body = [x for k, v in form.items() if k not in (*HEAD, "Evidence") for x in (f"{k}: {v[0]}".strip(), *v[1:])]
    base = f"{day}-{kind}-{slug(title)}"
    path, n = Path(a.out) / f"{base}.docx", 2
    while path.exists():  # never overwrite an earlier note
        path, n = Path(a.out) / f"{base}-{n}.docx", n + 1
    doc = Document()
    write_entry(doc, {"title": title, "date": day, "type": kind, "project": project, "lines": body}, 1)
    doc.save(path)
    if [e["lines"] for e in read(path)] != [body]:
        sys.exit(f"{path.name} did not save correctly. Do not use it.")
    if names:
        print(f"ASK THE USER: these names are not in the evidence: {', '.join(names)}.")
    if any(map(CONTACT.search, body)):
        print("ASK THE USER: the note has an email address or phone number. Should it stay?")
    if any("[TBC]" in x for x in body):
        print("ASK THE USER: the note has [TBC] gaps to fill.")
    against = "" if kind == "prompt" else (" Figures match the source file." if a.source else " Figures match the text Copilot copied in.")
    print(f"SAVED {path.name}.{against} " + (f"Belongs in {folder(project)}." if kind == "brief"
                                             else "Leave it where Copilot saved it until the monthly roll-up."))


META = re.compile(r"Date: (\d{4}-\d\d-\d\d) \| Type: (\w+) \| Project: (.*)")


def read(path):
    """Entries in a note or a rolled-up file. A file this skill did not write comes back as one 'unknown' entry."""
    lines = [p.text for p in Document(path).paragraphs if p.text.strip()]
    starts = [i for i in range(1, len(lines)) if META.fullmatch(lines[i])]
    name = Path(path).name
    if not starts:
        return [{"file": name, "title": lines[0] if lines else "", "date": "", "type": "unknown", "project": "",
                 "lines": lines[1:]}]
    out = []
    for i, nxt in zip(starts, [s - 1 for s in starts[1:]] + [len(lines)]):
        d, t, p = META.fullmatch(lines[i]).groups()
        body = lines[i + 1:nxt]
        out.append({"file": name, "title": lines[i - 1], "date": d, "type": t, "project": p, "lines": body})
    return out


def read_all(files):
    entries, skipped = [], []
    for f in files:
        try:
            entries += read(f)
        except Exception as e:  # one bad file must not lose the rest; it is reported
            skipped.append(f"{Path(f).name} ({type(e).__name__})")
    if not entries:
        sys.exit(f"No readable notes. Skipped: {', '.join(skipped)}")
    return entries, skipped


LINK = re.compile(r"Replaces: (.+) \((\d{4}-\d\d-\d\d)\)\.?")  # written in the newer note
MARK = re.compile(r'Status: Outdated\. See ".+" \(\d{4}-\d\d-\d\d\)\.')  # added to the older note


def key(e):  # ignores marks, so a marked note and its original count as the same note
    return e["date"], e["type"], e["project"], e["title"], *(x for x in e["lines"] if not MARK.fullmatch(x))


def merge(entries):
    """Drop exact repeats, but keep any mark that one of the copies carries."""
    unique = {}
    for e in entries:
        first = unique.setdefault(key(e), e)
        first["lines"] = [x for x in e["lines"] if MARK.fullmatch(x) and x not in first["lines"]] + first["lines"]
    return unique


def mark(notes):
    """Label a note that a newer one replaces. Its own words stay as they were."""
    find, report = lambda e: (" ".join(e["title"].lower().split()), e["date"]), []
    for new in notes:
        for link in filter(None, map(LINK.fullmatch, new["lines"])):
            title, day = link.groups()
            old = [e for e in notes if e is not new and find(e) == (" ".join(title.lower().split()), day)]
            line = f'Status: Outdated. See "{new["title"]}" ({new["date"]}).'
            for e in old:
                if line not in e["lines"]:
                    e["lines"] = [line, *e["lines"]]
                    report.append(f'Marked Outdated: "{e["title"]}" ({day}). See "{new["title"]}" ({new["date"]}).')
            if not old:
                report.append(f'Not found, so not marked: "{title}" ({day}). Check the title, or attach the roll-up file that covers {day[:7]} too.')
    return report


def rollup(a):
    entries, skipped = read_all(a.files)
    skipped += [f"{e['file']} (not a second-brain note)" for e in entries if e["type"] not in TYPES]
    paths = {Path(f).name: f for f in a.files}
    briefs = {f"{folder(e['project'])}/{e['file']}": paths[e["file"]] for e in entries if e["type"] == "brief"}
    entries = [e for e in entries if e["type"] in TYPES and e["type"] != "brief"]
    if not entries:
        sys.exit(f"Nothing to roll up. Skipped: {', '.join(skipped)}")
    unique = merge(entries)  # exact repeats only, so running twice is safe
    marks = mark(list(unique.values()))
    groups = {}
    for e in sorted(unique.values(), key=key, reverse=True):  # newest first: Copilot favours the start of a file
        name = e["project"] if e["project"] != "general" else "notes"
        parts = groups.setdefault((name, e["date"][:4 if a.by == "year" else 7], folder(e["project"])), [[]])
        size = lambda x: len(" ".join([*key(x), *x["lines"][:sum(bool(MARK.fullmatch(y)) for y in x["lines"])]])) + 60
        if parts[-1] and sum(map(size, parts[-1])) + size(e) > MAX_CHARS:
            parts.append([])
        parts[-1].append(e)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    plan = [(out / f"{n}-{m}{f'-part{i}' if i > 1 else ''}.docx", n, m, where, part)
            for (n, m, where), parts in groups.items() for i, part in enumerate(parts, 1)]
    pack = out / "second-brain-folders.zip"
    clash = [p.name for p in (pack, *(x[0] for x in plan)) if p.exists()]
    if clash:
        sys.exit(f"Already there, not replaced: {', '.join(clash)}. Use an empty --out folder.")
    for path, name, month, where, part in plan:
        doc = Document()
        doc.add_heading(f"{name}: notes from {month}", 1)
        for e in part:
            write_entry(doc, e, 2)
        doc.save(path)
    full = lambda e: (key(e), *e["lines"])
    if {full(e) for p, *_ in plan for e in read(p)} != set(map(full, unique.values())):  # read back before anyone archives the originals
        sys.exit("Roll-up check failed: a note did not copy. Keep the originals.")
    inside = {**{f"{where}/{path.name}": path for path, _, _, where, _ in plan}, **briefs}
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as z:
        for d in ("notes", "projects", "archive"):  # the only three folders, so nobody has to make them
            z.writestr(f"second-brain/{d}/", "")
        for name, path in inside.items():
            z.write(path, f"second-brain/{name}")
    with zipfile.ZipFile(pack) as z:
        if any(z.read(f"second-brain/{name}") != Path(path).read_bytes() for name, path in inside.items()):
            sys.exit("The zip did not save correctly. Use the separate Word files.")
    days = sorted(e["date"] for e in unique.values())
    print(f"{len(entries)} attached notes read, dated {days[0]} to {days[-1]}. {len(entries) - len(unique)} exact repeats dropped.")
    print(f"Checked: all {len(unique)} are in the new files. A note you did not attach is not, so compare the count with your folder.")
    for path, _, _, where, part in plan:
        print(f"{path.name}: {len(part)} notes. Belongs in {where}.")
    for x in marks:
        print(x)
    print(f"ZIP {pack.name}: {len(inside)} files, already in their folders:")
    for name in sorted(inside):
        print(f"  second-brain/{name}")
    if skipped:
        print("Not rolled up, keep the original: " + ", ".join(skipped))


def raw_lines(path):
    """All text in a file, including tables, headers and speaker notes. None if this script cannot read the type."""
    ext = path.suffix.lower()
    if ext in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    if ext == ".pdf":
        from pypdf import PdfReader
        return [x for p in PdfReader(path).pages for x in (p.extract_text() or "").splitlines()]
    if ext in {".docx", ".pptx", ".xlsx"}:
        with zipfile.ZipFile(path) as z:
            xml = "\n".join(z.read(n).decode("utf-8", "replace") for n in z.namelist()
                            if re.match(r"(word|ppt/(slides|notesSlides)|xl/(worksheets|sharedStrings))[^_]*\.xml$", n))
        text = re.sub(r"<[^>]+>", "", re.sub(r"</(?:\w+:)?(?:p|si|row|c)>", "\n", xml))
        return [html.unescape(x).strip() for x in text.splitlines() if x.strip()]
    return None


def check(a):
    fix, look, seen, brief = [], [], {}, False
    if len(a.files) > MAX_FILES:
        fix.append(f"{len(a.files)} files. People without Premium can use {MAX_FILES}. Roll up or archive some.")
    for path in map(Path, a.files):
        n = path.name
        if path.suffix.lower() not in SHAREABLE:
            fix.append(f"{n}: this file type may not work without Premium. Save it as Word or PDF.")
        try:
            lines = raw_lines(path)
            if path.suffix.lower() == ".docx":
                entries = [e for e in read(path) if e["type"] in TYPES]
                brief = brief or any(e["type"] == "brief" for e in entries)
                for e in entries:
                    for x in lint(e["type"], e["title"], day_of(e["date"]), parse(e["lines"], labels(e["type"]))):
                        look.append(f'{n}, "{e["title"]}": {x}')
                if Document(path).tables:
                    look.append(f"{n}: has a table. Repeat the key facts as sentences.")
        except Exception as e:
            fix.append(f"{n}: cannot be opened ({type(e).__name__}).")
            continue
        if lines is None:
            look.append(f"{n}: not read by this check. Look for private details yourself.")
            continue
        text = "\n".join(lines)
        hits = sum(map(secret, lines))
        if hits:
            fix.append(f"{n}: {hits} line(s) look like a password, key or card number. Remove before sharing.")
        if not text.strip():
            fix.append(f"{n}: no readable text. A scan needs text recognition first.")
        elif text in seen:
            fix.append(f"{n}: same text as {seen[text]}. Keep one.")
        else:
            seen[text] = n
        if len(text) > MAX_CHARS:
            look.append(f"{n}: {len(text):,} characters. Split at {MAX_CHARS:,} so Copilot can search all of it.")
    if not brief:
        fix.append("No project brief in this set. Save one of type brief.")
    print(f"{len(a.files)} files checked. {len(fix)} to fix, {len(look)} to look at.")
    for tag, items in (("FIX", fix), ("LOOK", look)):
        for x in items:
            print(f"{tag}  {x}")
    if not fix:
        print("Ready to add to a Workspace. Everyone invited can open these files, so read the list once more.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    t = sub.add_parser("template")
    t.add_argument("type", choices=TYPES)
    t.set_defaults(run=template)
    s = sub.add_parser("save")
    s.add_argument("note", nargs="+")
    s.add_argument("--source", nargs="+")
    s.add_argument("--out", default=".")
    s.set_defaults(run=save)
    m = sub.add_parser("rollup")
    m.add_argument("files", nargs="+")
    m.add_argument("--out", default="rolled")
    m.add_argument("--by", choices=("month", "year"), default="month")  # year: a long setup would leave many one-note files
    m.set_defaults(run=rollup)
    c = sub.add_parser("check")
    c.add_argument("files", nargs="+")
    c.set_defaults(run=check)
    a = p.parse_args()
    a.run(a)


if __name__ == "__main__":
    main()
