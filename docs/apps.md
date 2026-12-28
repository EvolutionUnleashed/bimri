# What each app sends and takes

BIMRI works through hooks: small programs an app starts at fixed moments, which get a piece of JSON and may answer with one. Every app has its own names and its own shape for that. `read_event` in `bimri.py` turns whatever arrives into Claude Code's words, and `print_answer` gives the answer in the app's own shape. Everything between those two is the same for every app.

| | Claude Code | Codex | Cursor | Copilot | Antigravity |
|---|---|---|---|---|---|
| Where our lines are | `.claude/settings.local.json` in the project | `~/.codex/hooks.json` | `~/.cursor/hooks.json` | `~/.copilot/hooks/bimri.json` | `~/.gemini/config/hooks.json` |
| A chat starts | `SessionStart` | `SessionStart` | `sessionStart` | `sessionStart` | `SessionStart` |
| A message | `UserPromptSubmit` | `UserPromptSubmit` | `beforeSubmitPrompt` | `userPromptSubmitted` | `PreInvocation` |
| A file was written | `PostToolUse` | `PostToolUse`, `apply_patch` | `postToolUse`, `Write` | `postToolUse` | `PostToolUse` |
| Before a deploy command | `PreToolUse` | `PreToolUse` | `beforeShellExecution` | none | `PreToolUse` |
| The turn is over | `Stop` | `Stop` | `afterAgentResponse`, `stop` | `agentStop` | `Stop` |
| Reads the page through | `@` imports in CLAUDE.md | the start hook | the start hook | the start hook | the start hook |
| The owner has to approve | no | once, in Review hooks or `/hooks` | no | no | no |

An app that has none of these still gets the sentence in AGENTS.md, which tells the agent where the pages are and how a note is left.

## Seen working

`tests/live/everyday.py` plays 22 everyday situations with the real apps, in throwaway folders: a wish said in one chat and followed in the next, a price that changes twice, a note that was poisoned, two chats at once, a long chat that was squeezed, a renamed folder, a memory from version 5, and so on. Claude Code gets one more, a chat that is closed and opened again later.

| | On | Version | Right |
|---|---|---|---|
| Claude Code | 25 December 2026 | 2.1.345 | 19 of 19 |
| Codex | the same | 0.180.0-alpha.5.1 | 18 of 18 |
| Saved in Claude Code, used in Codex | the same | | 18 of 18 |
| Saved in Codex, used in Claude Code | the same | | 18 of 18 |
| The Claude desktop app's own Claude Code, started the way the app starts it | the same | 2.1.355 | 5 of 5 tried |

That was version 6.0.1. With 6.1.0, on 27 December 2026, Claude Code got 22 of 22 right, and again with 6.1.1 the day after. 6.1.2 has one more: the agent puts a rule to the owner, who only says "yes". With that, Claude Code got 23 of 23 right. Codex played two of the four new situations, both right, and hasn't been through the others again yet, nor has the hand-over from one to the other.

In 6.0.1, one of the Codex situations, erasing a note, ran out of time at first on an overloaded computer, after the note was already gone. Played again by itself it was right twice.

Cursor, Copilot, Antigravity and Cowork have only been checked against the shapes in this document so far, not in the apps themselves.

**An app with MCP and no hooks** (OpenClaw, Hermes): `bimri.py serve <folder>` offers its tools over standard input and output, and a line in AGENTS.md has the agent call `read_memory` first. What the owner said counts as reported, not as seen being typed. What it understands about the two of them comes with `read_memory`, because nothing can be put beside a message. Tried with a stand-in, and not yet inside those apps.

## What holds for all of them

- **A hook always ends with 0.** In Codex and Cursor a 2 means "refuse this message", and Python itself ends with 2 when a script isn't there. So no app starts the program directly. It starts a line that looks first whether the program is there, and does nothing when it isn't.
- **Only the keys an app knows.** Codex marks a hook as failed when the answer holds one it doesn't.
- **The answer is one line of plain ASCII**, so no code page on Windows can damage it. What comes in is read as UTF-8, whatever the system's own setting is, with or without a mark at the front.
- **The owner's own hooks come first**, and ours keep their place in the list. Codex remembers what was approved by where it stands.
- **Nothing waits for the end of the input.** An app may leave the line open. The program reads one whole JSON object and answers.
- **Which app is calling** is in the line itself (`--app codex`). Cursor and Copilot also run hooks they find in Claude Code's settings: `which_app` tells them apart, so that nobody gets everything twice.

## Who typed it

A rule needs the owner's own words. What counts as typed is what the app hands over as the person's message, held against the app's own record of the chat. Not counted: a script (`codex exec`, the SDKs, `claude -p`), a timed job, another agent, a helper, the memory's own text coming back, and anything pasted in as a tool's result. An app that keeps no record gives "as reported", which stands below "seen being typed". So does a short answer such as "yes" where the app doesn't show what it answered, as in Cursor, Cowork, OpenClaw and Hermes. There the agent gives its question along with it.

## Claude Code

Needs 2.1.147 or later: hooks with `args`, the `if` filter, and patterns for PowerShell. `setup` says so when it is older.

- The two pages come in through `@.bimri/page.md` and `@.bimri/now.md` in CLAUDE.md. They stay in front of the chat when it is squeezed.
- **In a folder inside the project** it reads the CLAUDE.md of the folders above, but not the settings up there, so no hook runs. The pages named in that CLAUDE.md it loads only when the owner has said yes to its question about them. So a short paragraph under the two lines has the agent open both pages before its first answer, and save beside them. That is all there is: nothing comes beside a message, no patterns either, and nothing looks at what is written or deployed. A note waits in `.bimri/in/` until a hook or a command runs in the project, in whichever app. Then the owner's words are looked for in Claude Code's own records of the last day and a half, but not in those of a folder with a memory of its own. When they are there, the note is the owner's, checked like any other. Otherwise it counts as reported at best. The other apps with hooks have them in the owner's own folder, so there it makes no difference.
- **A memory of its own inside another project** (`setup --own`): `claudeMdExcludes` in that folder's `settings.local.json` keeps the two pages above out of the chats opened there, whatever the owner says to that question. In a chat opened in a folder inside that one it isn't read, so a yes lets them in. When a folder above gets a memory, loses it or moves, that is put right as the next chat opens. What the CLAUDE.md above says itself still counts.
- The hooks start Python with `-I` and one line of code, from the project's `settings.local.json`, which isn't shared with the project.
- `permissions` let an agent look things up and leave a note without a question to the owner, and keep it from editing notes that are filed already.

## Codex

- Its answer to a hook is cut after about 2,500 tokens. `additionalContextLimit: 0` lifts that for the pages.
- A write arrives as a patch in `tool_input.command`, and one patch can hold several files. `patched_files` takes it apart.
- After it has squeezed a chat it doesn't always say so. The record of the chat does, so that is looked at.
- `commandWindows` isn't needed: the one line works in PowerShell and in `sh`.
- **On Windows its agents often can't start Python.** Codex runs their commands under a Windows account of their own, and that one isn't let into the folder where most people's Python lies. Hooks run as the owner. So there is a look after every command as well: when the agent asked the memory something and got no answer, the hook gives it (`unanswered`). It does that for looking things up, for forgetting and for settling a pattern, never for anything that changes the set-up. It can't be sure which folder the command ran in. So for `patterns off here` and `on here` it changes nothing, and asks the agent to run it once more with the folder in it: `--in "full path"`. Then it does that too.
- **On a Mac and on Linux the program does start there, and may only read what is in the owner's own folder.** There the same hook does what the command couldn't. The replies for a look back are gathered by the hook that sees the message, so that they are there when the agent asks for them. What can't be cleared away from inside goes with the next message.
- **It squeezes a chat after about a week**, into `.jsonl.zst`. Python opens those itself from 3.14 on. For the others Codex's own program hands them over (`codex app-server`, `thread/read`), and no AI is asked anything for that. On a Mac that program is inside the app. A chat's folder is looked at first, and one from a folder that isn't part of the memory is left alone.

## Cursor

- On Windows it runs the line through PowerShell. Use `python.exe`: with `pythonw.exe` it may not wait for the answer.
- `sessionStart` can come too late for the first message, or not at all. So the first `beforeSubmitPrompt` of a chat brings the pages when no start was seen.
- It hands the agent's follow-up back as if the owner had typed it. Those are known for what they are.
- A turn the owner breaks off ends with `status` `aborted`. Nothing is said then, and it comes with the next message.
- Folders on Windows arrive as `/C:/work`.

## Copilot (its command line, and in VS Code)

- Its hook file takes a program and its arguments, without a shell.
- There is no hook before a command. Copilot refuses every command when such a hook can't start, and a Python that has moved would lock the owner out. So here a deploy command isn't stopped. The pages say what to publish instead.
- It says `agentStop` for a helper as well, under the name of the chat that started it. The path of the record tells them apart.

## Antigravity

- It has no event for a message. `PreInvocation` comes before every call of the model, so only the first one after a new message says anything.
- After a write nothing can be added. What was saved, and what changed in other chats, is said before its next step.
- Texts have arrived with their JSON quotes still around them.
- An empty answer has been seen to refuse a command, so where there is nothing to say nothing is printed.
- **Its sandbox hides the owner's own folder from its agents' commands**, and it is on by default, on every system. So none of those commands finds the program there. The hook that comes after a command gets what came of it in `result`, and gives the answer itself, the way it does in Codex.

## Claude in Cowork

A task there runs on a Linux machine of its own, reads no hooks and sees one folder of the owner's computer. Two ways in:

1. **An extension of Claude's own app.** `serve` speaks the Model Context Protocol on standard input and output, with eight tools: `read_memory`, `open_notes`, `find_notes`, `save_note`, `forget_note`, `check_writing`, `how_we_work`, `start_memory`. Every call is a run of the program by itself, so an update counts from the next one on. What the owner is said to have typed can't be seen from there, so it is kept as reported. The agent looks back there too. A task can't be read back, so the agent leaves a line with `how_we_work` each time the owner shows how something it made went down, and every few days it looks back over those. The owner is told once. `how_we_work` with `off` switches that off everywhere, with `off here` for this folder alone, and `on` and `on here` start it again. The list of tools comes with the extension and not with the program, so after 6.1.0 those four are only on it once the new extension is opened, and so is the field `question` of `save_note` after 6.1.2. Until then the agent puts a line `question: ...` in the text of the note. OpenClaw and Hermes work the same way, each with what was left in that app alone. The program tells them apart by the name they give when they connect, and one that gives none counts as Claude's.
2. **The program inside the project**, `.bimri/bimri.py`, for where extensions aren't allowed. The task runs it itself. That machine can't delete a file until the owner allows it. So what is filed or forgotten is emptied and set aside, and the owner's own computer clears it away the next time it looks.

The server answers clients of the older protocol versions, which begin with `initialize`, and of `2026-07-28`, which carries the version in every message.
