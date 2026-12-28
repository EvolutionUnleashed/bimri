# What changed

## 6.1.2, 28 December 2026

**For the owner**

- One BIMRI covers your work folder and every folder inside it. In Claude Code that wasn't so from 6.0.1 to 6.1.1, although our set-up page said it was. Now it is, once your agent has run the set-up again in each folder with BIMRI.
- So give each client a folder, and every chat in there knows them all. If one has to be kept apart, open a chat in its folder and say "This folder is for one client. Give it a BIMRI memory of its own."
- One that has its own now stays apart. Before, the work folder's notes could still come in, and other chats could look into it.
- When your agent asks "Shall I remember that?", a plain "yes" is enough now. Before, most rules with a "never" or a "no" in them were kept as just "yes". 6.1.2 puts those right too.
- A rule that had just come over from version 5 or another computer could turn into your agent's own note, only because your agent had opened it. 6.1.2 gives those back to you, and your agent asks about any it can't be sure of.
- A note your agent signed as you, without BIMRI checking it, no longer passes for your word. Ask for BIMRI's health check: it names any.
- BIMRI checks your agent's note against what you said. "Sell bread after six" used to pass for "Bread is never sold after six". Not any more.
- "Forget that" now also reaches a note whose file has gone missing. If your agent said there was nothing to forget, ask again.

**For whoever works on it**

- INSTALL.md promised the memory to every chat opened in a folder inside the project. In Claude Code, 6.0.1 to 6.1.1 didn't keep that: in our trial such a chat offered a customer a Sunday, against the owner's rule, and put "remember that" in another file. Claude Code reads the `CLAUDE.md` of the folders above, but not the settings up there, so no hook runs, and the pages a `CLAUDE.md` names only after a yes from the owner. Now a short paragraph under its two lines has the agent open both pages before its first answer, and save beside them.
- What hooks do still only happens in a chat opened in the project's folder itself. Further in, nothing comes beside a message, no patterns either, nothing looks at what's written or deployed, and Claude Code may ask the owner whether it may read up there. In Codex, Cursor, GitHub Copilot and Gemini a chat further in has always had all of this, because their hooks are in the owner's own folder.
- So in Claude Code a note from further in waits in `.bimri/in/` until the next message, chat or command in the project files it. Whichever that is, BIMRI looks for the owner's words in Claude Code's own records of the last day and a half. When they're there, the note is the owner's, checked like any other. The same goes for Codex where the owner never approved its hooks. From 6.0.1 to 6.1.1 a note from there became an agent's own when a chat already at work in another app filed it.
- `setup` puts that paragraph in, so it has to run once in each folder that has a memory. Its answer names the others an earlier version set up. In a folder inside one of those, it says to run it in the bigger one first.
- A folder with a memory of its own inside another project (`setup --own`) could still get that project's pages in Claude Code, after that same yes. Now `claudeMdExcludes` in its `.claude/settings.local.json` keeps those two out of the chats opened there, whatever the answer. (In a chat opened in a folder inside that one, the setting isn't read, so a yes still lets both pages in.) It goes in at set-up or when the next chat opens there, and out with `setup --undo`. What's written in the `CLAUDE.md` above itself still counts, because that's how Claude Code works.
- Both pages of such a memory now say at the top whom they're for, and the page of the bigger one names the folders in it that have their own. Agents are asked not to look into those or pass anything on, unless the owner asks for that very folder. Before, one that was asked about "our other clients" in a client's chat opened another client's memory in most of our tries. Now it said in four out of four that the client has a memory of its own.
- A short answer was checked like a whole sentence, so a yes to a rule with a "never" in it failed, and "Yes, that's mine." failed for any rule. Now the agent's note is held against its question, as if the owner had typed the question, and it's theirs only when it surely says the same. The opposite doesn't pass ("closed" for "open"), nor does one other word ("cakes" for "bread", "have to" for "allowed to"), a part left out ("except on market days"), or two words changed round. Nor does an "only" they weren't asked about, an "always" for one job, "on Saturdays" for one Saturday, or how something once was. Then `They said "yes" to:` and the question is kept, sometimes for a right note too. That's longer and always true. The agent is told why, and can save its note again in the very words it asked.
- More ways of asking and answering are understood: "please", "you did", "nothing to correct", "Is that how you want it?", "If I've understood you right, ...", "unless you stop me". After a list, a yes counts for each line, and a choice for what it picks: "the first two", "all but the last", "1 and 3", "all good except 3". A "no" to "Any objection?" or "Would you change anything?" says that it holds, and a "yes" that it doesn't. "Not sure", "later" and "up to you" are no yes, and a plain "no" no longer passes for one when the rule has a "never" in it. A yes to a job, such as "Shall I answer it?" after somebody's mail, makes no rule of what the mail says.
- The question comes from the app's own record of the chat. Cursor, Cowork, OpenClaw and Hermes show BIMRI none, so there the agent gives it: in the new field `question` of `save_note`, in a line `question: ...` in a note left in `.bimri/in/`, or with `--question` on the command line. That note is marked "owner, reported". Without a question it stays the agent's, and the agent is told to save it again with one. Where a record does show a question, that one counts and the agent's is ignored. A Cowork extension from before 6.1.2 has no such field, so there the line goes in the text.
- A rule that 6.0.1 to 6.1.1 kept as a bare "yes" is shown as the rule itself where that was the question, and otherwise as `They said "yes" to:` and the question. Any other rule they made after a short answer is shown with its question too, unless it surely says the same. No file is changed for it, so every computer with 6.1.2 that shares the folder shows the same.
- After a shell command that named a note's file or subject, 6.0.1 to 6.1.1 looked for notes an agent had put there by hand: in the owner's name, under two minutes old, and not on the list of what this computer had filed. What `move-in`, `bring-back` or a sync had just written could look the same, and was filed again as the agent's. Now a command that only reads is passed over, and after any other the marks on the note decide.
- On its first look at a memory, 6.1.2 goes through every note that has gone missing. Where the second copy still has the original, and the newest note on the subject is the agent's, with the same words and filed within a minute of the original going, the original is put back and the agent's taken out. Where something newer has been saved, nothing is touched.
- Where an earlier update had already dropped the original from the second copy, nobody can see any more whose it was. If only agents have written on the subject since, the agent is told to go through `review` with the owner: `review yes <name> "<what they typed>"` makes a note theirs, and after `review no` nobody asks again. The start of a chat says so for a month, until three chats in which the owner wrote more than once have had it, or ten in all. `health` says so until it's settled, and in `health --json` it's under `maybe_the_owners`.
- An update no longer drops them: a missing note stays in the second copy for 30 days. One that goes between the old version's last look and the new one's first is noticed too. `missing` in `health --json` now holds only what `bring-back` can put back. What it can't is under `no_copy_left`, unless something newer has been saved on the subject. That doesn't change the exit code, and `bring-back` no longer clears it away. The list goes along when the project's folder gets another name or place.
- `forget`, also with `--older`, now goes through the second copy for notes whose file has gone. When nothing among the notes matches, `find` looks there too. It says how to bring a note back or erase it, where that can still be done.
- Each note has a second mark in its header, `who`, beside `sum`: a number over whose word it is and `sum`. The owner's name counts only with a `sum`, a `who` that fits, and their words under it or `came` from version 5. Any other note with their name on it is an agent's. Notes filed before 6.1.2 have no `who` and keep their standing. Older versions ignore the line, so computers that share a folder can be updated one after the other.
- `health` names such a note and says what to do: if the owner did say it, leave it in `.bimri/in/` with their exact words. In `health --json` it's under `never_filed`, and it doesn't change the exit code. A file that an app's own tool writes into `.bimri/notes/` is now looked at right after it's written.
- In `move-in`, every asking has a file of its own for the answers, `again.done` and then `again-2.done`, and the newest line counts. They were read by name before, so `sort-01.done` came after `again.done`. The report names the rules whose line still doesn't fit, and which stand in their own words.
- Where the owner typed the whole rule, the check on wording now takes "sold" and "sell" for one word. So "Sell bread after six" no longer passes for "Bread is never sold after six", and "Never sell bread after six" and "No bread after six" do. "Never before six" isn't "never after six", and "leave out the price list" counts as a no. Two names or amounts changed round don't pass. Nor does a short rule with one other word in it, two words changed round, or a limit left out ("at the weekend"). 6.0.1 to 6.1.1 got all of these wrong.
- The same check now sees an "unless" or "except" as the owner's own when the sentence before it has a "never" in it: "Never sell the display loaves; give them to the school at closing, except on Fridays."
- A note somebody put in by hand doesn't keep an update out.

## 6.1.1, 28 December 2026

**For the owner**

- If you've switched BIMRI's patterns off in a client's folder, that client's chats now stay out of every look back. 6.1.0 still read the older ones if the folder around it has BIMRI too, and a pattern out of them could go to your other projects. The next look back erases it, unless you've said yes to it. So say "show me my BIMRI patterns", and read what's after "From" under the ones marked "agreed": your words, or that it's from a project you switched off. If it's that client, say "forget that one".
- If that client's folder is inside a bigger one that has BIMRI too, 6.1.0 may have switched off the bigger one instead. Say "show me my BIMRI patterns" in the bigger one. If it says "Switched off for this project" at the top and you didn't mean that one, say "switch them on again for this project". Then say "switch BIMRI's patterns off for this project" in the client's folder.
- If you use several apps, each now looks back only over what you typed in it. In 6.1.0 one could be handed what you'd typed in another, above all Cowork, OpenClaw and Hermes, which counted as one.
- A new pattern can't get mixed up with another one any more. In 6.1.0 its "First move", what your agent will do first next time, could end up under the wrong sentence. Say "show me my BIMRI patterns", and "forget that one" where the two don't fit. Your agent can find it again later.
- In Cowork, OpenClaw and Hermes a look back can now find new patterns too. We haven't tried that part inside those apps yet.
- In Codex, your agent never got to look back on a computer with thousands of chats. Now it does.
- "Forget that", about anything you've said, now also erases it from what's kept for the next look back.
- You're told on the first day that your agent looks back, so 6.1.0 asked it not to mention it each time. An agent is right to refuse that, so BIMRI doesn't ask it any more.
- There's nothing else for you to do. Your notes and rules stay as they are.

**For whoever works on it**

- The nearest memory decides whose chats a look back reads, in a git worktree too. That still holds when a folder or the project around it has been renamed, BIMRI has been taken out or the worktree is gone. A hook now writes down the folder a chat was opened in, because the records of Cursor, GitHub Copilot and Antigravity don't show it. Where anything is switched off, a chat whose folder has gone or isn't known is only read if a hook wrote down whose it was and nothing within that project is switched off. The chats of `shop north` and `shop-north`, which have one name in Claude Code, are told apart. Taking BIMRI out of a folder whose `.bimri` was deleted by hand now works, so its chats aren't read any more.
- `patterns off here` erases at once what came from that project's chats, or may have, also under "Can't explain yet", and a guess left with fewer than two quotes. A pattern that stays and lost some says so under "From". Renaming or deleting a folder later takes no quote away.
- `patterns off here` and `on here` count for the folder they're typed in. 6.1.0 went by the project the chat was opened in. Where the folder is only part of a project or a worktree, nothing is changed, and the answer says how to give it a memory of its own. A new memory in a folder where it was switched off starts switched off, and `setup` says so. `on here` switches it on again there, also when BIMRI has been taken out.
- Where a command isn't let into the owner's folder, mostly in Codex and Antigravity, a hook does its work, but can't be sure which folder it ran in. So for `patterns off here` and `on here` it now changes nothing, and asks the agent to run it once more with the folder in it: `--in "full path"`.
- `patterns off` counts at once, also while a look back is reading the chats or handing in its result. After that, `lookback` reads nothing and says how to switch it on again.
- While one app looks back, another is told so and gets nothing of it, also on a command line. One that never does its look back no longer holds up the others. When the store is busy, `patterns` and `lookback` say "Try again in a minute" instead of ending in an error.
- Apps with only the tools never say which chat they're in. In 6.1.0 everything left there counted as one chat, and a new pattern needs two. Now a day stands for a chat there, and each app goes by the name it gives when it connects, in any alphabet. `how_we_work` takes `off`, `off here`, `on` and `on here`. In Cowork they're on its list once the new extension is opened.
- A reply that's kept, for the next look back or under a pattern, now has its project and folder with it. The next look back adds them to what 6.1.0 kept, as far as the app or a hook can tell. A waiting one that nobody can place isn't used, and is erased with the next `setup`, reply or look back.
- No line in BIMRI asks an agent to keep something from its owner any more. In our trial, agents had left the look back alone because of one. Now they do it.
- In Codex a hook has six seconds to look through the chats. When it ran out before it found anything, 6.1.0 took that for "there is nothing". Now the agent goes on with it, and going through 2,500 records takes about 3 seconds where it took more than 10.
- BIMRI can read a pattern in nearly any layout, and tells the agent how to write it when it can't. We tried tens of thousands of mixes. 6.1.0 could turn a good one down, lose it, or file what stood under it with the pattern above. A rewritten pattern keeps its old quotes when none of the new ones can be read.
- Where no app with hooks has been in a folder, the patterns are on the page the agent reads first. It's now written again at once when they change in another folder.
- Words the owner has ruled out are now also looked for when a tool changes a file in several places at once.
- In a file dropped in `.bimri/in/`, `kind: rule` and `kind: fact` count, and a line such as `rule: yes` can be in bold letters. In 6.1.0 those went into the note as text. The lines an agent leaves about a reply can be in bold too.
- 29 February without a year can now be next year's. In December 2027, a note with `until: 29 February` would have had no end date.
- The answer to `update` tells the agent to run `setup` once in the project's folder. The old version gives that answer, so this starts with the next update. After 6.1.0 there's nothing new to set up this time. After 6.0.1, the step is in [INSTALL.md](INSTALL.md#update).
- A look back with a quote that's never closed is no longer slow to read: 16,000 characters took 16 seconds, and take a tenth of one now.
- Some of the checks could fail by luck, on certain days or on a slow computer. They can't any more. The program was right each time.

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
