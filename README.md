# Second brain skill for Microsoft 365 Copilot

Say what you learned, decided or finished. The skill saves it as a short Word note that Copilot can find again, for your own work or a shared project.

It needs Copilot Premium. It does not need Power Automate, scheduled prompts or an agent.

> **Status:** the script passes its 12 tests on a normal computer. It has not been confirmed in a live Microsoft 365 organisation yet, so start with one test note.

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
| To catch up | `Use my second-brain skill. Build notes from my work on [project] from the last [2 weeks]. List up to 5 decisions or lessons with their source and date, then let me choose which to keep.` |
| Before a meeting or task | `Use my second-brain skill. What do my notes say about [topic]?` |
| Monthly | `Use my second-brain skill. Monthly roll-up of the attached notes.` |
| For a team | `Use my second-brain skill. Build a project second brain for [project] that I can share in a Workspace.` |

The roll-up joins a month of notes into one file per project. It copies every word and marks notes that a newer one replaces. It cannot know about a note you did not attach, so compare the count with your folder.

## What happens in the background

1. **You ask.** Nothing runs until you do.
2. **Copilot looks** through meetings, emails, chats and files that you already have permission to open.
3. **You choose** from up to 5 ideas, each with a source and date.
4. **Copilot fills in a fixed form, and the script checks it.** Missing lines, bad dates and lines that look like a password stop the save. So does any number or date that is not written the same way in the source.
5. **The script saves** one Word file and reads it back. It never replaces an earlier note.

Trust a note only if you see the line that starts with `SAVED`. The script compares numbers, dates and names with the source. It cannot judge meaning, or tell if Copilot copied the source wrongly, so attach the source file when you can and read each note before you keep it.

## For IT and leadership

- **Access:** Copilot shows each person [only what they can already view](https://learn.microsoft.com/copilot/plan/microsoft-365-copilot-privacy). Microsoft says prompts, responses and work data do not train its foundation models.
- **Storage:** the skill is kept [inside your organisation's Microsoft 365 storage](https://learn.microsoft.com/plugins/build-copilot-chat-skills). It does not work where Purview Information Barriers are used.
- **Review:** all the code is in `scripts/notes.py`. It makes no network calls.
- **Rollout:** prove it with one person, pilot it with five, then ask IT to package it as a plugin and [install it for chosen groups](https://learn.microsoft.com/microsoft-agent-365/admin/manage-plugins-skills-mcp-servers). It is not packaged as a plugin yet.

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
- `scripts/notes.py`: `template`, `save`, `rollup` and `check`
- `references/`: shared projects in a Workspace, and optional custom instructions
- `evals/test_notes.py`: tests

## Change it

```bash
pip install python-docx pypdf openpyxl
python3 evals/test_notes.py
rm -f second-brain.zip && zip -r second-brain.zip SKILL.md scripts references -x '*__pycache__*'
```
