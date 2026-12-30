#!/usr/bin/env python3
"""Second brain notes. Uses only packages in the Microsoft 365 Copilot sandbox.

  notes.py save --type learning --title "Token limit" --project hr-agent --body body.txt --out . [--date YYYY-MM-DD]
  notes.py rollup a.docx b.docx ... --out rolled     one file per project per month, newest first; marks outdated notes, lists possible duplicates
  notes.py check  a.docx b.pdf ...                   is this set ready to share in a Workspace?
"""
import argparse
import html
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

from docx import Document

TYPES = ("learning", "project", "prompt", "brief")
# ponytail: catches common key shapes only; use your organisation's DLP policy for real protection
SECRET = re.compile(r"AccountKey=|SharedAccessKey=|-----BEGIN [A-Z ]*PRIVATE KEY|\bsk-[\w-]{20,}|\bghp_\w{30,}"
                    r"|\beyJ[\w-]{20,}\.|\b(?:password|passwd|pwd|secret|api[_ -]?key|client[_ -]?secret)\s*[:=]\s*\S{6,}", re.I)
MAX_CHARS = 36_000  # Microsoft's advice for SharePoint files Copilot has to search
MAX_FILES = 50      # sources per Workspace for people without Premium (300 with it)
SHAREABLE = {".docx", ".pptx", ".xlsx", ".pdf", ".txt", ".md", ".rtf", ".jpeg", ".png"}  # usable without Premium
DUPLICATE_AT = 0.60  # tune on your own notes: higher = fewer suggestions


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


def problems(kind, title, lines):
    """Rules that make a note findable later. It cannot tell whether a fact or source is true."""
    out = []
    if sum(w not in GENERIC for w in re.findall(r"[^\W\d_]+", title.lower())) < 2:
        out.append("The title is too general. Say what the note is about.")
    find = lambda label: next((x[len(label):].strip() for x in lines if x.lower().startswith(label)), "")
    if not 3 <= len([w for w in find("search words:").split(",") if w.strip()]) <= 6:
        out.append("Add a 'Search words:' line with 3 to 6 words, separated by commas.")
    if kind in ("learning", "project"):
        source = find("source:")
        if "[TBC]" not in source and not re.search(r"\w.*\b\d{4}-\d\d-\d\d\b", source):
            out.append("Add a 'Source:' line with a name and a date (YYYY-MM-DD), or [TBC] if it is not known.")
        words = sum(len(x.split()) for x in lines if not x.lower().startswith(("source:", "search words:")))
        if words > 150:
            out.append(f"The note has {words} words. Keep it to 150, or split it into one idea per note.")
    return out


def save(a):
    # control characters are not allowed in a Word file
    body = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", Path(a.body).read_text(encoding="utf-8")).strip()
    title = " ".join(a.title.split())
    if not body or not title:
        sys.exit("Empty note.")
    for n, line in enumerate([title, a.project, *body.splitlines()]):
        if SECRET.search(line):
            sys.exit(f"Looks like a secret in {['the title', 'the project'][n] if n < 2 else f'line {n - 1}'}. Note not saved.")
    lines = [x.strip() for x in body.splitlines() if x.strip()]
    fix = problems(a.type, title, lines)
    if fix:
        sys.exit("Note not saved. Fix this first:\n- " + "\n- ".join(fix))
    day = date.fromisoformat(a.date) if a.date else date.today()
    project = slug(a.project, "general")  # "HR Agent" and "hr-agent" are the same project
    base = f"{day}-{a.type}-{slug(title)}"
    path, n = Path(a.out) / f"{base}.docx", 2
    while path.exists():  # never overwrite an earlier note
        path, n = Path(a.out) / f"{base}-{n}.docx", n + 1
    doc = Document()
    write_entry(doc, {"title": title, "date": day, "type": a.type, "project": project,
                      "lines": lines}, 1)
    doc.save(path)
    if [e["lines"] for e in read(path)] != [lines]:
        sys.exit(f"{path.name} did not save correctly. Do not use it.")
    if any("[TBC]" in x for x in lines):
        print("This note has [TBC] gaps for the user to fill.")
    print(f"Created and checked {path.name}. " + (f"Belongs in {folder(project)}." if a.type == "brief"
                                       else "Leave it where Copilot saved it until the monthly roll-up."))


META = re.compile(r"Date: (\d{4}-\d\d-\d\d) \| Type: (\w+) \| Project: (.*)")


def read(path):
    """Entries in a note or a rolled-up file. A file this skill did not write comes back as one 'unknown' entry."""
    lines = [p.text for p in Document(path).paragraphs if p.text.strip()]
    starts = [i for i in range(1, len(lines)) if META.fullmatch(lines[i])]
    name = Path(path).name
    if not starts:
        return [{"file": name, "title": lines[0] if lines else "", "date": "", "type": "unknown", "project": "",
                 "lines": lines[1:], "text": " ".join(lines)}]
    out = []
    for i, nxt in zip(starts, [s - 1 for s in starts[1:]] + [len(lines)]):
        d, t, p = META.fullmatch(lines[i]).groups()
        body = lines[i + 1:nxt]
        out.append({"file": name, "title": lines[i - 1], "date": d, "type": t, "project": p, "lines": body,
                    "text": " ".join([lines[i - 1], *body])})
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
                report.append(f'Not found, so not marked: "{title}" ({day}). Check the title, or attach the {day[:7]} roll-up file too.')
    return report


def rollup(a):
    entries, skipped = read_all(a.files)
    skipped += [f"{e['file']} (not a second-brain note)" for e in entries if e["type"] not in TYPES]
    skipped += [f"{e['file']} (brief, keep it as its own file)" for e in entries if e["type"] == "brief"]
    entries = [e for e in entries if e["type"] in TYPES and e["type"] != "brief"]
    if not entries:
        sys.exit(f"Nothing to roll up. Skipped: {', '.join(skipped)}")
    unique = merge(entries)  # exact repeats only, so running twice is safe
    marks = mark(list(unique.values()))
    groups = {}
    for e in sorted(unique.values(), key=key, reverse=True):  # newest first: Copilot favours the start of a file
        name = e["project"] if e["project"] != "general" else "notes"
        parts = groups.setdefault((name, e["date"][:7], folder(e["project"])), [[]])
        size = lambda x: len(" ".join([*key(x), *x["lines"][:sum(bool(MARK.fullmatch(y)) for y in x["lines"])]])) + 60
        if parts[-1] and sum(map(size, parts[-1])) + size(e) > MAX_CHARS:
            parts.append([])
        parts[-1].append(e)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    plan = [(out / f"{n}-{m}{f'-part{i}' if i > 1 else ''}.docx", n, m, where, part)
            for (n, m, where), parts in groups.items() for i, part in enumerate(parts, 1)]
    clash = [p.name for p, *_ in plan if p.exists()]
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
    days = sorted(e["date"] for e in unique.values())
    print(f"{len(entries)} attached notes read, dated {days[0]} to {days[-1]}. {len(entries) - len(unique)} exact repeats dropped.")
    print(f"Checked: all {len(unique)} are in the new files. A note you did not attach is not, so compare the count with your folder.")
    for path, _, _, where, part in plan:
        print(f"{path.name}: {len(part)} notes. Belongs in {where}.")
    for x in marks:
        print(x)
    kept = [e for e in unique.values() if not any(map(MARK.fullmatch, e["lines"]))]
    pairs = duplicates([e["text"] for e in kept])
    for _, i, j in pairs[:5]:
        print(f"Possible duplicate: \"{kept[i]['title']}\" ({kept[i]['date']}) and \"{kept[j]['title']}\" ({kept[j]['date']})")
    if len(pairs) > 5:
        print(f"{len(pairs) - 5} more possible duplicates not shown.")
    if skipped:
        print("Not rolled up, keep the original: " + ", ".join(skipped))


def duplicates(texts):
    """Pairs of notes that say much the same thing: cosine similarity on TF-IDF, most alike first."""
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
    # the labels in every note would otherwise make all notes look alike
    stop = list(ENGLISH_STOP_WORDS | set("learned matters time source changed decided blocked step purpose prompt weak spots "
                                         "search words tbc".split()))
    try:
        x = TfidfVectorizer(stop_words=stop, sublinear_tf=True).fit_transform(texts)
    except ValueError:  # nothing but stop words
        return []
    sim = (x @ x.T).toarray()
    return sorted(((float(sim[i, j]), i, j) for i in range(len(texts)) for j in range(i) if sim[i, j] >= DUPLICATE_AT), reverse=True)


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
                brief = brief or any(e["type"] == "brief" for e in read(path))
                if Document(path).tables:
                    look.append(f"{n}: has a table. Repeat the key facts as sentences.")
        except Exception as e:
            fix.append(f"{n}: cannot be opened ({type(e).__name__}).")
            continue
        if lines is None:
            look.append(f"{n}: not read by this check. Look for private details yourself.")
            continue
        text = "\n".join(lines)
        hits = sum(bool(SECRET.search(x)) for x in lines)
        if hits:
            fix.append(f"{n}: {hits} line(s) look like a password or key. Remove before sharing.")
        if not text.strip():
            fix.append(f"{n}: no readable text. A scan needs text recognition first.")
        elif text in seen:
            fix.append(f"{n}: same text as {seen[text]}. Keep one.")
        else:
            seen[text] = n
        if len(text) > MAX_CHARS:
            look.append(f"{n}: {len(text):,} characters. Split at {MAX_CHARS:,} so Copilot can search all of it.")
    if not brief:
        fix.append("No project brief in this set. Save one with --type brief.")
    print(f"{len(a.files)} files checked. {len(fix)} to fix, {len(look)} to look at.")
    for tag, items in (("FIX", fix), ("LOOK", look)):
        for x in items:
            print(f"{tag}  {x}")
    if not fix:
        print("Ready to add to a Workspace. Everyone invited can open these files, so read the list once more.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    s = sub.add_parser("save")
    s.add_argument("--type", required=True, choices=TYPES)
    s.add_argument("--title", required=True)
    s.add_argument("--project", default="general")
    s.add_argument("--body", required=True)
    s.add_argument("--date")
    s.add_argument("--out", default=".")
    s.set_defaults(run=save)
    m = sub.add_parser("rollup")
    m.add_argument("files", nargs="+")
    m.add_argument("--out", default="rolled")
    m.set_defaults(run=rollup)
    c = sub.add_parser("check")
    c.add_argument("files", nargs="+")
    c.set_defaults(run=check)
    a = p.parse_args()
    a.run(a)


if __name__ == "__main__":
    main()
