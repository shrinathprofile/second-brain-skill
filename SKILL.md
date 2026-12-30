---
name: second-brain
description: "Builds and runs a personal or project second brain in Microsoft 365. Saves learnings, decisions, project updates and reusable prompts as short Word notes, rolls a month of notes into one searchable file per project, answers from saved notes, and prepares a project's files to share in a Copilot Workspace (formerly Notebook) with people with or without Copilot Premium. USE FOR: capture, remember this, save this, keep that, log a decision, what did I decide about, monthly roll-up, set up my second brain, end my day, build a project second brain, share a Workspace. DO NOT USE FOR: team task tracking, full meeting minutes, HR or health records."
---

# Second brain

Pick one mode from the request. Keep replies short. You cannot choose a OneDrive folder or move files, so never say a note is filed.

## Save

1. Make one note per idea, under 150 words. Keep the user's meaning. Never add facts; write [TBC] for gaps.
2. Choose the type yourself. Write `body.txt` with these labelled lines, as full sentences that make sense on their own:
   - learning: What I learned / Why it matters / Next time / Source
   - project: What changed or was decided / Why / Blocked by / Next step / Who
   - prompt: Purpose / Prompt / Weak spots
   - brief: Goal / Owner / People / In scope / Out of scope / Key dates / Terms we use
3. If it changes an earlier note, add `Replaces: <exact old title> (<old date>)`. Find the title first; ask if you cannot. The roll-up then marks the old note. Never rewrite it.
4. End every note with `Search words:` and 3 to 6 words a colleague would type to find it, including the full form of any short name.
5. Run `python scripts/notes.py save --type <type> --title "<specific title>" --project "<project or general>" --date <today, YYYY-MM-DD> --body body.txt --out .`
6. Give the Word file and the script's line.

## Ask

Answer only from saved or attached notes. Name the note and date behind each point. If two notes disagree, use the newer one and say so. For a note marked Outdated, use the note it points to. If the notes do not cover it, say so.

If the answer joined two or more notes into something new, offer once: "Keep this answer as a note?" On yes, or when the user says "keep that", save it with a `Source:` line naming each note and date. Do not save an answer that only repeats one note.

## Monthly roll-up

1. Ask for the month's notes. If a roll-up for that month already exists, ask for that too.
2. Run `python scripts/notes.py rollup <files> --out rolled`. Report its lines exactly, including the count and dates, and ask if any note is missing.
   If it says "Not found", fix the title or ask for the roll-up file it names, and run again with a new empty `--out` folder. That gives a new copy of the older file. Tell the user to replace the old file only if the new one has at least as many notes.
3. Give the new files and the folder each belongs in. If the user has no `second-brain` folder yet, first give them this to paste into Copilot in OneDrive on the web: "In My files, create a folder called second-brain. Inside it, create three folders: notes, projects and archive. Show me the plan first." Once the user confirms the count, give one prompt to paste into Copilot in OneDrive on the web: name each new file and its folder, then the originals to move to `archive`, except any listed as not rolled up. End it with "Show me the plan before you move anything." They can also move the files by hand.
4. Name the main themes, repeated problems and open decisions. Offer possible duplicates as suggestions. Never merge or delete notes.

## Smaller requests

- **Set up:** ask for one thing to save and save it. Folders can wait for the first roll-up.
- **Custom instructions:** only if the user asks, or if "capture" does not start this skill. Read `references/custom-instructions.md` and follow it.
- **End my day:** look at today's meetings, emails and chats if you can see them. Suggest up to 3 things worth keeping, one line each. Save only the ones the user picks.

## Project second brain

For a shared project, a Workspace, a Notebook, or people without Premium, read `references/workspace.md` and follow it.

## If something fails

- "Looks like a secret": say which line and ask the user to remove it. Do not work around the check.
- Any other script error: show it, then give the note as plain text to copy.
