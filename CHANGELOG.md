# What changed

## 6.1.0, 27 December 2026

**For the owner**

- The third tier is back: what your agent comes to understand about how the two of you work. Every few days it looks back over what you've typed, and keeps seven sentences at most, each about the two of you, with what it will do first next time. It reads them before it starts a job and again when you come back to it on one. Say yes, no, forget that one, or how you'd put it. `patterns` shows the page, and `patterns off` switches it off, for one project with `off here`.
- Where there are earlier chats, it offers on the first day to look back over those and shows what it noticed.
- Change one detail, and the rest of the sentence stands, also when it was one sentence. In 6.0.1 "it depends on the job, but never under 500" could lose its first half when the 500 changed.
- Ask for something to be done when something else happens, "when the supplier replies, send the order", and it waits on a list of its own until it has.
- On a Mac and on Linux, a file only you could read stays that way when BIMRI adds its line to it. After 6.0.1 did, somebody else with an account on the same computer could read it. If you had made your project's `.claude/settings.local.json` private, `chmod 600` on it puts that back.

**For whoever works on it**

- `patterns`, `lookback` and the tool `how_we_work`. A note takes `waits:`. [design.md](docs/design.md) has how it works and what was tried.
- An update adds the two commands to what Claude Code may run without asking, with the next chat that opens.
- On a Mac and on Linux Codex's hook looks after commands as well now, because its agents can't write in the owner's own folder there. It is put in when `setup` is run again, and then Codex asks the owner once more to approve it.
- Antigravity's sandbox hides the owner's own folder from its agents' commands. What they ask the memory is answered by the hook that comes after.
- In double quotes a shell takes the start of a price like `$997` for a name of its own. When a price goes missing that way, the agent is told at once and saves it again.

## 6.0.1, 25 December 2026

The first release of version 6: a new program, written from the start. A memory from version 5 comes over whole, and can go back.

**For the owner**

- Nothing to look after. No tickets, tiers or approvals: you say something, and it's remembered. That goes for how you want things done, and for the order that came in this morning.
- Only words you really typed make a rule. Where an agent puts them differently, you see your own words. What an email or a website said is never taken for yours.
- A small change never takes the rest with it. Say that one detail is different now, and only that detail changes.
- "Forget that" erases it from every copy the memory keeps.
- The same memory in Claude Code and Codex, on Windows and Linux. Cursor, Copilot, Antigravity and Claude Cowork are built in as well, and haven't been tried inside the apps yet.
- What changes in one chat is known in the others with their next message, or with the next file an agent writes while it works on by itself. A chat that is opened again hears it when it opens.
- What you said first never takes the place of what you've said since, however late an agent saves it. Say it again, and it counts again.
- A deploy command that would put the memory online with a site is stopped first, and an agent that packs it into an archive is told to leave it out.
- "Take BIMRI out of this folder" does it. Your notes stay until you delete them.

**For the agent**

- To save, write a small file into `.bimri/in/`. There is no command to learn, no key and no token.
- What is over is named in the old words, on a line that starts with `replaces:`, and nothing else goes. `replaces: all` ends what this chat knows of. What another chat saved in the meantime is shown to it first.
- Every chat starts with two pages: how things are done here, and what is true now. Everything else is on them by name.
- `find` and `show` take several things at once.

**From version 5**

- `move-in` takes over every current note, its history and whose word it was, and checks each against version 5 before it switches. `go-back` undoes it, with what was saved in the meantime.
- Version 5's commands go on working after the move: each does what it says, or says that it didn't.
- What an agent had put down in version 5 and never finished saving is named, for you to decide on. There it went under without a word.
- The files its installer had laid beside the project, such as `MIGRATION.md` and the folder `legacy`, go with it, and `go-back` brings them back. A file of your own under one of those names stays.
- A memory from before version 5, or a page you kept by hand, is found at the set-up. Your agent goes through it with you and saves what still holds.
- Gone, because nothing needs them any more: observed tokens, request ids, tiers, runs, proposals, conflicts and `resolve`, settlements, `quarantine-authority`, `restore-authority` and `recover-save`.
- The older edition for Cowork, which was text files only, is replaced by this one.

**For a product that brings a memory along**

- An assistant that comes as a folder can carry this memory in it and look after it for its owner: [docs/products.md](docs/products.md).

**Under the hood**

- One Python file, standard library only, Python 3.8 or later. It is installed once per computer, outside your projects.
- One small text file for each version of a note, so two agents, a crash or a synced folder can't damage the rest.

## 5.2.4 and earlier

They are in [version 5's own list](https://github.com/EvolutionUnleashed/bimri/blob/version-5/CHANGELOG.md). Version 5 stays in its branch, [version-5](https://github.com/EvolutionUnleashed/bimri/tree/version-5).
