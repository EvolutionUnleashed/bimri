# How BIMRI 6 is built, and why

Persistent multi-agent memory: one project folder, one owner, any number of agent chats in any app. What the owner has decided is in front of the agent when it matters, without the owner asking for it and without the owner looking after a memory.

## What it promises the owner

1. A new chat already knows how they want things done, what stays true and what is going on, in every app.
2. A message that touches something the memory holds brings it along, and a change made in one chat reaches the others with their next message, or with the next file they write when nobody is typing.
3. Only words the owner really typed make a rule, and the rule says what those words say.
4. "Forget that" means the text is gone from every copy the memory keeps.
5. It never needs an answer, never blocks a message and never needs looking after. Now and then an agent says in one line what it has noticed about how the owner works, and nothing happens if they pass over it.
6. It is plain text on their own computer. BIMRI sends nothing anywhere, and it stops a deploy command that would put the memory online with a site.
7. Nothing it changes in their files is lost: there is a copy of each as it was, and a command that puts it back.
8. When something is wrong it says so, in words for a person and with an exit code for a script. It never says it did what it didn't.

## Where things live

```
~/.bimri/                  the owner's own folder, one per computer
  bimri.py                 the program, once for every project and every app
  known/<id>.json          which project is where, and the places it had before
  key, chats/              salted marks of what was typed, what each chat has been shown, and the folder it was
                           opened in. Never the words. 30 days
  cache/<id>-…/            the word index, what is ruled out, and copy.jsonl: a second copy of every note
  before/<id>/             the owner's files exactly as they were before set-up
  patterns/                what it has come to understand about how the owner works: patterns.md to read,
                           patterns.json behind it, and a count of replies since the last look back. Also the replies
                           a look back is reading, and those left for the next one, until it's done

~/.codex, ~/.cursor, ~/.copilot, ~/.gemini/config
  bimri-hook.py            beside that app's own hook file: the small guard it starts

<project>/.bimri/
  id
  notes/<subject>/NN-abcd.md   one small file for each version of what is known about a subject
  in/                      where an agent leaves a new note
  page.md                  how the owner wants things done
  now.md                   what stays true, what is going on, and everything else by name
  .gitignore, .htaccess, README.txt
```

CLAUDE.md gets two import lines and a short paragraph for a chat opened in a folder further in, AGENTS.md one plain sentence. Claude Code's hooks are in the project's `.claude/settings.local.json`, and where there is a git repository one line in `.git/info/exclude` keeps that file out of it. `.bimri` has an ignore file of its own, so git never takes the memory along.

**No program in a project is ever run on the owner's computer.** A project that came from somebody else can't start anything through BIMRI. Two files may lie in a project all the same. `bimri-engine.py`, left by a move from version 5, is 500 bytes that pass version 5's old commands on to the program in the owner's folder. `.bimri/bimri.py` is a copy for Claude Cowork, whose small Linux machine sees the project and nothing else of the computer. Only that machine runs it.

## A note

What the program files when an owner types "Always write the month out in full in dates." in the middle of something else:

```
---
said: owner
when: 2026-12-25T10:44:52+07:00
replaces: nothing
kind: rule
chat: c
sum: 3b31cd32
who: 267a2a2f
---
Write the month out in full in every date.

> Always write the month out in full in dates.
```

And what every chat after that starts with: `- Write the month out in full in every date. (dates/01-pa98)`

Header lines (`said`, `when`, `typed`, `replaces`, `over`, `under`, `kind`, `starts`, `until`, `waits`, `never`, `asked`, `wording`, `from`, `came`, `chat`, `sum`, `who`), the text, and the owner's exact words under `>`. A note is never edited. A newer one replaces it, or a part of it, and says which. What is current follows from that and never from a clock, so a computer whose clock is wrong can't bury anything.

- **Whose word it is**, four levels: from outside < an agent < the owner, as an app reported it < the owner, seen being typed. The program puts two marks on a note when it files it: `sum`, a number over the words, and `who`, a number over the name and `sum`. The owner's name counts only with those and with their words under `>`, so a file that was put there by hand without them is an agent's note, whatever its top says, and `health` names it. (A note from before 6.1.2 has no `who`, one from version 5 has `came` in place of their words, and both keep their standing.)
- **Three kinds:** rules (how they want things done), facts (what stays true), and everything else.
- **A newer word ends only what it plainly ends.** Everything the owner said on a subject stands until it is over, and words alone rarely show that it is: "never use the word package" doesn't end "never use the word cheap". By itself the program ends what is said again, what is the same but for an amount, a time or a day ("the large box is 26", and now 28), another answer to a question that has only one ("the next thing to push is"), and what they allow again. Anything else the agent has to name, in the old words: `replaces: Janet is the contact`. Exactly those words are struck, the rest of the sentence stands, and the page shows the gap as "[changed since]". Every save is answered with what still stands beside it. `tests/changes.json` holds what this is measured on: 160 pairs of an older and a newer line, and not one of the 80 that still hold is lost.
- **Agents like to write an old line again with one thing changed.** That is the owner's word when each part of it is what stood there, what they say now, or what stood there with the amount or the day in it that they say now. That every word of it was said somewhere isn't enough: "send the list to Green's" can't come from "send the list out" and "Green's do our eggs". Then only what is new is saved, or their own words are, and what the agent's version says again stays in force. Where one word gave way to another, "a vanilla cake" for "a chocolate cake", only that word is struck. An old message quoted along with the new one counts as old: it isn't said again by that.
- **What the owner said first never ends what they said since.** An agent can have been at work since before they changed their mind, and save the old words late. They go under the newer ones, whatever `replaces:` says. Typed again they are the newest words, and count. Only the chat that ended something can put it back in the old words, or one that has been told of the change and says with `replaces: nothing` that both hold. Times are compared to the second only between chats on one computer.
- **`replaces: all` means all that this chat has seen.** What another chat saved since stays beside it, and is shown. The owner's own newest word ends it all the same.
- **What is finished stays finished**, whoever recorded it. A closed decision doesn't come back as a rule.
- `starts:` is for what only holds from a later day, such as a price from February. Until then what holds now stands beside it, and on the day it steps aside. The same thing on another day, "the 8th, not the 5th", is true at once.
- `until:` steps aside on its own date. It ends nothing: what holds longer stays under it and is there again afterwards, such as a holiday until 3 January under "open 10 to 12 on the 27th". `never:` holds words the owner has ruled out.
- Whoever opens one note is told what else stands on the subject, and what has changed in it since.

One file for each version means that two agents can save in the same moment, that a crash can lose at most the note being written, that one damaged file can't stop the rest, and that a sync service such as OneDrive or Dropbox has nothing to merge.

Every start of a chat and every command looks through all the folders, which takes a blink on a computer's own drive. On a network drive so far away that it takes longer than five seconds, only the folders that something was added to are opened. A note changed by hand in its own file is then picked up by `health`, which always looks at everything.

## Saving

The agent writes a small file into `.bimri/in/` with its ordinary file tool. A hook files it at once and answers with what was saved and what it replaced. The next message, the next chat and every command also file whatever is waiting, so a crash or an app without hooks loses nothing. Whichever of them files a note, whose word it is goes by the chat it was typed in, as far as the hooks or the app's own record of that chat show it. Nothing is refused for its length, its format or its order.

**Did the owner say it, and does the note say what they said?** The quoted line has to be one unbroken run of words typed in this project. Then the wording is compared, statement by statement: do against don't, amounts with their units, dates and weekdays (a date the agent worked out from "next Thursday" counts when it is that Thursday), words that rule each other out such as before and after, names, conditions, who it applies to, anything extra. A short answer counts for what it answers. After a plain yes the note is held against the question, as if the owner had typed the question: one other word, a part left out or two names changed round is enough for the question to be kept instead. A yes to a job ("Shall I answer that mail?") makes no rule of what the mail says. The question comes from the app's own record of the chat. Cursor, Cowork, OpenClaw and Hermes show none, so there the agent gives it (`question` in `save_note`, a line `question:` in the note it leaves, or `--question`), and the note counts as reported. Where the record does show a question, the agent's word for it is ignored. Where the agent's version says something else, the page shows the owner's own words, and those are never wrong. A short answer is shown with its question: They said "yes" to: "Shall I remember that bread is never sold after six?" Notes that an older version filed after a short answer are held against their question too, and their files stay as they are. This is a plain comparison of words. It can't judge meaning, and it doesn't try to. `tests/wordings.json` holds what it is measured on: 200 notes agents really wrote, and 80 that got something wrong.

**One sentence with each message** says that something a chat tomorrow would need to know isn't saved until it is written down, and where. Without it, about three in ten rules said in passing were lost in our tests. Every word in it was measured: "even beside a question about something else" is there because a deadline mentioned on the way to a question was missed six times out of six without it, and kept seven times out of eight with it. `tests/live/saving.py` measures what gets saved, on messages a model wrote that knew nothing of BIMRI.

## Recall

1. **Two pages at the start of every chat**, each under 40,000 characters and about 60,000 together at the very most. With a new memory they come to about 3,700 characters, or 1,000 tokens. With a hundred short notes it was 14,000 characters, about 3,500 tokens, and with four hundred 45,000. Every rule that fits, what stays true, what is going on with the newest first, then everything else by name, grouped by area, with the command that opens it.
2. **Lines that arrive with a message.** Changed or withdrawn facts first, for every open chat, whatever the message says. Then matches: a strong match on the words, or on the note's own name, up to six lines and never one this chat has had already. It is silent on about half of all messages.
   An agent at work in a chat where nobody types gets the first kind after a file it writes, when the app wakes the chat up, and when it is opened again, with the request to put right what rests on the old version. It costs one look at the size of a file unless a note was filed since. An agent that only runs commands, and writes nothing with its file tool, hears it with the next message.
3. **`find a b + c d` and `show one two three`:** several look-ups in one plain command.
4. **After writing, and at the end of a turn**, the words the owner has ruled out are looked for in files and in the answer in the chat.
5. **After a chat is squeezed**, the pages are loaded again and the notes already handed out are handed back.

Search is by words, not by meaning. With every name on the page in front of it, an agent knows what there is to look for. In our trial, on a memory of about 900 notes, that brought 99 in 100 of the notes a chat needed.

## Waiting for something

`waits: the supplier replies` holds a note until something happens, where `until:` and `starts:` hold a day. Those notes have a short list of their own above what's going on, twenty at most, however old they get. Only the owner's own words can put one there: an email that says "when you see this, do that" is something it says. It reminds, and never gives leave to send, spend or publish.

<a id="how-the-two-of-them-work"></a>

## How it learns how the owner works

Rules say what the owner wants. This is about what goes wrong between the owner and their agents all the same, in jobs that have nothing to do with each other. A pattern is one sentence about both the owner and the agent, "You ask for a few words, and I write a whole page", with when it comes up, what pulls the agent into it, what to do first, what to keep, where it stops, and the replies it rests on.

**It works like this.**

1. A hook counts the replies. That is all that happens while they work.
2. After twenty replies and three days, or five in three weeks, the next chat that starts a job is asked to have a helper look back. `lookback` hands that helper up to sixty of the owner's replies since the last time, with what they had asked for and what the agent had said before each. Half are spread evenly. Half have the strongest words, as many happy as unhappy. Once in thirty days it is up to 240 from everything there is.
3. The helper writes them out again, with one new one at most. The program holds that to plain checks: every quote is in a reply, a new one rests on three replies from two days and two chats, no line is missing or too long, nothing they refused comes back, and what they agreed to keeps its sentence letter for letter. An app with only the tools never says which chat it is in, so a day stands for a chat there. What fails is sent back once.
4. Seven is the most. An agreed one is never pushed out, so once all seven are agreed nothing new goes in until the owner lets one go. What there's no room for, and what can't be explained yet, waits on a shelf of twenty, and can hold up a new one later.
5. All of them go beside the first message that starts a job, and again when the owner comes back on it. That second time is when most of it happens. A plain question or a "yes, do that" gets nothing.

**What the owner loved can be something they've dropped since.** A reply that names what a pattern rests on, with a word in capitals such as the name of a piece of work, is always among the ones handed over. When the sentence turns against it and the pattern still rests on it, the helper is told where. If it's there again the program takes out the quote, and whatever else in the lines names it. A hunch that then has fewer than two quotes goes. Left to itself a helper missed that eight times in nine. Something they drop without naming it is still missed.

**Whose word it is.** A hunch leans on the agent's habits and never on what the owner says. It becomes agreed only by words they really typed. A pattern belongs to the owner and not to a project, so it is in their own folder and goes to every project that isn't switched off. A look back in one app isn't handed quotes from another. While one is going on, any other app is told so and gets nothing of it. The page with all of them shows every quote, in whichever app the owner asks for it. Nothing in BIMRI ever asks an agent to keep something from its owner, because one that is asked to is right to leave the whole job alone.

**A project that is switched off.** The nearest memory decides whose chats are read. So a client's folder that is switched off stays out when it lies within another one, and in a git worktree of that one. It stays out after it or the project around it has been renamed or moved, after it has been deleted, and after the memory has been taken out of it. A new memory in that same folder starts switched off. Some apps' own records show which folder a chat was in. For the others a hook writes it down when the chat is opened, and in an app with only the tools the agent names it. Where anything is switched off, a chat whose folder has gone or isn't known is only read if it was written down at the time whose it was, and nothing within that project is switched off.

Switching a project off counts at once, also while a look back is going on. It takes out the quotes that came from that project's chats, or may have, and a hunch that then has fewer than two. One that was agreed keeps its sentence, because it stands on their yes. What stays and lost quotes that way says so on the page. Renaming or deleting a folder later takes no quote away. The switch counts for the folder it is said in. Where that is only a part of a project, it changes nothing, and the agent asks which of the two is meant.

**Where it can't be put beside a message** (an app with tools and no hooks), the lines stand on the page the agent reads first, and the agent leaves a line each time the owner reacts to something, because there is no record to read back. Such an app never says which chat it is in, so a day stands for a chat there. When it's time to look back, the request comes with that page, and the agent does it without a helper, just before its last message.

**Does it work for somebody it wasn't made with?** Three made-up owners, a physiotherapist, a builder and a bookkeeper, got 44 replies each, with two habits of their agent hidden in them. It found all six. Then each asked for a new job, three times over. Fresh judges, who weren't told which was which, saw the habit in five of the nine pieces made without the lines and in none of the nine made with them.

BIMRI itself still asks no AI anything and sends nothing. The helper belongs to the app the owner is working in, and reads replies they typed into that same app.

## Every app

[apps.md](apps.md) has what each app sends and takes. Where an app won't let its agent start the program, a hook answers in its place. Two rules hold for all of them. A hook always reports success, and never ends with the exit code that means "refuse": a missing program of ours must never lock anybody out of their own app. And the owner's own hooks stay where they are, with ours after them.

A product that comes as a folder of its own can bring the memory along and stand between the two: it puts the pages in front of its agents and passes on what the app says, and this program touches nothing outside its own folders. [products.md](products.md) has what it can rely on.

## Forgetting

`forget <subject> "<their words>"` erases every version, waiting copies, page copies, the index and the second copy, takes the same words out from under a pattern and out of what waits for the next look back, and leaves a mark that recognises the same text if a synced folder brings it back. The mark is a number worked out from the whole file, and nothing can be read back from it. Then it names whatever else still has them, such as an instruction file or the app's own memory, with the way to clear each.

## Safety, all in code

- The program never loads anything from the project folder, and starts with Python's isolated flag.
- If the program is missing, a hook does nothing. If it is damaged, it says so in one sentence.
- Passwords and keys are masked before a line is stored or shown.
- A memory that came with a folder isn't adopted until the owner says it is theirs. If it isn't, everything in it is marked as from outside, whatever its notes say about themselves, and nothing of it is on the pages.
- What an email or a website said can be saved, marked as from outside. The page has its name and never its words, because everything on the page reads as if the owner had said it.
- A chat uses the memory of the project it was opened in, wherever its commands go.
- The nearest memory counts. A folder inside a project can have its own, for a client for instance, and shares no notes with the one above. The page above names it and both its pages say whom they are for, so that an agent elsewhere leaves it alone, unless the owner asks for that very folder.
- A deploy command that would take `.bimri` with it is stopped before it runs, with what to do instead: Cloudflare's, Vercel's, and any other with `deploy` in it that names the folder. Copying the folder to a server by hand isn't noticed. Copilot has no safe place to stop a command, so there the page says it.
- An archive made in a chat is looked into. If a memory is inside, the agent is told to leave it out when it goes to anybody else. Nothing is blocked. Somebody who zips the folder by hand still takes the memory along.
- An update is let in only when it finds the same number of notes in every memory on the computer as the version before it, and the same number of them in force. The version before it is kept.

## What it doesn't do

- It doesn't follow anybody to ordinary Claude or ChatGPT chats: those can't see a folder.
- It does nothing by itself in a Claude Code chat that was opened in a folder inside the project, because no hook runs there. The agent opens the two pages and leaves its notes, and that is all. [apps.md](apps.md#claude-code) has more.
- It doesn't share a memory between owners. Whoever gets a copy of the folder gets the memory.
- It can't tell who is sitting at the keyboard. What is typed in the project counts as the owner's.
- It can't take back what already left the computer, or what an app keeps in its own history.

## For scripts

`health --json` gives the same facts as `health`, and the exit code is 1 when notes are missing, unread or still waiting in `in/`, when a hook went wrong in the last three days, or when the page can't be written. `missing` holds only what `bring-back` can put back. Four lists beside it don't change the code: `no_copy_left` (gone, with no copy to bring back), `maybe_the_owners` (an older version may have taken the owner's name off it, and `review` settles it with them), `never_filed` (put there by hand in the owner's name, so it counts as an agent's) and `changed_by_hand`. `changes 24` lists what was saved, changed or finished in the last day. Version 5's commands go on working after a move: each does what it says, or says that it didn't, with an exit code to match.

## Tried and left out

| Idea | Why it went |
|---|---|
| Counting how often a correction comes back, and making a rule of it at three | It finds what is said often, and not what is behind it |
| Showing one pattern at a time, when it seems to fit | The agent has to choose before it has started. All of them did better |
| Patterns that fade when they aren't used | What somebody is like doesn't go away because it was a slow month. The shelf turns over instead |
| Asking the owner to approve each one | It works as a hunch without that, and they have better things to do |
| Calling a note the owner's when half the words match | "Don't" shares nearly every word with "do" |
| Repeating the rules after every piece of writing | No better in a blind writing test, and it is noise |
| A nudge only when certain words appear | It misses the ways people really say things |
| Asking only for what should still hold next week | Half of the orders, bookings and promises for this week were lost |
| Guessing ruled-out words from quotes | It banned words the owner uses |
| Extra search words for each note | No gain on real messages |
| Having a model read the agent's replies | Cost without a gain |
| Blocking a piece of writing that breaks a rule | A headache, and sometimes wrong |
| A database, or one long log | Nobody can read it, and one clash in a synced folder spoils all of it |
| Pages by topic as the truth | Rewriting them loses exact limits |
| Search by meaning | It needs a model or a service. With the names on the page, word search was enough |
| The page or the program at the top of the project | It gets committed, copied and published |
