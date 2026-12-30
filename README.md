# Second brain skill for Microsoft 365 Copilot

Say what you learned, decided or finished. The skill saves it as a short Word note that Copilot can find again, for your own work or a shared project.

It needs Copilot Premium. It does not need Power Automate, scheduled prompts or an agent.

> **Status:** the script passes its 8 tests on a normal computer. It has not been confirmed in a live Microsoft 365 organisation yet, so start with one test note.

## Install

1. Download [`second-brain.zip`](https://github.com/shrinathprofile/second-brain-skill/raw/main/second-brain.zip). Do not use GitHub's **Code > Download ZIP**, because Copilot needs `SKILL.md` at the top of the zip.
2. In Copilot, open **Plugins**, choose **Add**, then **Upload**, and pick the zip.
3. In a new chat, type `Capture:` and one thing you learned today. Open the Word file to check it is there.
4. The next day, open a new chat and ask what your notes say about it.

If "Capture" does not start the skill, type `/` and choose it.

## Use

| When | Say |
| --- | --- |
| Any time | `Capture: [what you learned, decided or finished]. Project: [name, or general].` |
| Before a meeting or task | `Use my second-brain skill. What do my notes say about [topic]?` |
| Monthly | `Use my second-brain skill. Monthly roll-up of the attached notes.` |
| For a team | `Use my second-brain skill. Build a project second brain for [project] that I can share in a Workspace.` |

The roll-up joins a month of notes into one file per project. It copies every word, marks notes that a newer one replaces, and lists possible duplicates. It cannot know about a note you did not attach, so compare the count with your folder.

## Folders

You need none to start. Make each one by hand in OneDrive when a file is ready for it, and never more than this:

```
second-brain/
├─ notes/       one file a month
├─ projects/    one folder per active project, with no subfolders
└─ archive/     notes already rolled up
```

If Copilot offers a bigger plan, say no. In one test it planned 99 empty folders and no notes.

## Good to know

- It runs from Copilot Chat. The Copilot button inside OneDrive uses separate skills that cannot run scripts.
- It blocks common password and key shapes, not all of them. Do not save secrets, health details or HR details.

## Files

- `SKILL.md`: what Copilot does for each request
- `scripts/notes.py`: `save`, `rollup` and `check`
- `references/`: shared projects in a Workspace, and optional custom instructions
- `evals/test_notes.py`: tests

## Change it

```bash
pip install python-docx scikit-learn pypdf openpyxl
python3 evals/test_notes.py
rm -f second-brain.zip && zip -r second-brain.zip SKILL.md scripts references -x '*__pycache__*'
```
