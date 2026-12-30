# Project second brain in a Copilot Workspace

A Workspace was called a Notebook before late 2026. The user may still see the old name.

## Build it

1. Ask for the project name, goal, owner, people, dates and any terms or short names. Save them as a `brief` note.
2. Ask who will join and who has Premium. If you do not know, prepare it for people without Premium.
3. Collect the project's files: the brief, monthly roll-ups, and only the source documents people ask about.
4. Run `python scripts/notes.py check <files>`. Show every FIX and LOOK line. Help fix them and run it again.
5. Give the user these steps:
   - In the Copilot app, create a Workspace and name it after the project.
   - Add each file on its own. Do not add a SharePoint or OneDrive folder: people without Premium cannot use folders.
   - Paste the instructions below into the Workspace instructions.
   - Invite one colleague without Premium first. Ask them to open the brief, then ask "What is the goal of this project?". Invite the rest once that works.

## Tell the owner before they invite anyone

- Invited people are also given access to the files inside.
- Everyone invited can edit. There is no read-only member.
- Add people one by one. Groups and people outside the organisation are not supported.
- Each person's chats are private. Save a useful answer as a page so others can see it.
- Deleting a Workspace is permanent. Keep the originals in `projects/<project>`.

## Workspace instructions to paste

> Answer only from the files in this Workspace. Name the file and date behind each point. If two files disagree, use the newer one and say so. If the files do not cover it, say "Not in the project notes" and suggest who to ask from the project brief. Keep answers under 200 words.

## For people without Premium

They cannot use this skill. Give them this prompt to use in Copilot Chat:

> Turn the text below into one project note. Do not add facts; write [TBC] for gaps. Use these lines: Title, Date, Project, Type (learning or project), What changed or was decided, Why, Blocked by, Next step, Who, Source (name and date), Search words. Text: [paste]

They save the answer as a page in the Workspace. The owner saves it as a proper note at the next refresh.

## Every two weeks

1. The owner saves new pages and updates as notes.
2. Roll up at the end of the month, and swap the month's single notes for the one roll-up file.
3. Run the check again. Stay under 50 files.

## When the project ends

Save one `learning` note: what worked, what did not, what to reuse. Save it with project `general` so it stays easy to find. Then move the project folder to `archive`.
