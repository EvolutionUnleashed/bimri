# BIMRI: persistent memory for AI agents

**Tell it once. It remembers.**

You've told your AI the same thing three times this week. Then you open a new chat and it's never met you.

BIMRI is a free, open source memory from Evolution Unleashed. Say something once, and every chat you open in that folder afterwards already knows it.

It works in chats opened in a folder. In the Claude app, open the Code tab, or in the ChatGPT app, open Codex, and choose the folder on your computer that holds the work. An ordinary chat on claude.ai or chatgpt.com can't see your folders, so it can't use BIMRI. Claude Code comes with every paid Claude plan, and Codex with ChatGPT plans.

Your memory stays local, as plain text in that folder, with no account to make and no API key. Paste this:

```
Set up BIMRI from https://github.com/EvolutionUnleashed/bimri in this folder.
Follow the INSTALL.md there.
```

Your agent does the rest in about a minute. To see it work, tell your agent something worth remembering, then ask about it in a new chat in the same folder.

A line that tells an AI to follow a web page deserves a look first. It fetches one Python file, [bimri.py](bimri.py), and one page of instructions, [INSTALL.md](INSTALL.md), and you can read both before anything runs. If Python's missing, the agent asks before installing it.

<details>
<summary>Rather do it by hand?</summary>

In the project's folder (on Windows, `python` instead of `python3`):

```
curl -LO https://github.com/EvolutionUnleashed/bimri/releases/download/v6.0.1/bimri.py
python3 bimri.py setup
```

Then delete the file: set-up puts its own copy in your user folder. The checksum is in SHA256SUMS on the [release page](https://github.com/EvolutionUnleashed/bimri/releases/tag/v6.0.1).

</details>

[What it puts on your computer, and how to take it out](#what-it-puts-on-your-computer)

**Already on version 5?** Paste the same line, and [everything you've saved comes with you](#coming-from-version-5). Nothing switches until every note has been checked against version 5, and there's a way back.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/one-memory-dark.png">
  <img src="docs/images/one-memory.png" width="880" alt="You say it once. BIMRI keeps it as plain text in your project's folder. Every chat you open there knows it, in Claude Code and in Codex.">
</picture>

## What you'll notice

It keeps short notes, not the chat: what you decide, how you want things done, what changes, and what comes in, such as a deadline or a booking. Your agent writes them down as it answers.

Change your mind in one chat and the others hear about it. Change one detail, and the rest of what you said still stands.

Say "forget that" and it's erased, older versions included. If an instruction file or Claude's own memory still has the words, you're told where.

If it's got something wrong, tell your agent, or open the file: every note says who said it, when, and what it replaced.

## Why the agent doesn't forget to use it

If an agent has to remember to check its memory, sooner or later it won't. So Claude Code and Codex call BIMRI themselves, through hooks, which run it at set moments.

- **When a chat opens,** it gets two pages: how you want things done, and what's true now. That's about 1,000 tokens for a new memory, about 3,500 with a hundred short notes, and never more than about 15,000. The agent opens the rest when it needs it, and you never tidy or trim anything.
- **With each message,** it gets a reminder of about 100 tokens and what changed in other chats, plus up to six lines from the memory that fit the message, never one that chat has already had. In the trials it had nothing to add on about half of all messages. It takes about half a second on a busy Windows laptop.
- **After it writes a file,** it hears what changed elsewhere. If it then saves a note with the old version, your newer one stays on top.

A rule has to quote you. In Claude Code and Codex the quote must be one unbroken run of words you typed in this project, checked against what the app itself reported as typed. An agent's own notes are marked as the agent's, and a web page or an email is saved as from outside, never as you.

Several agents can share one memory. Claude Code and Codex in the same folder read and write the same notes, and either can pick up work the other started. To keep that safe, BIMRI works as a multi-agent memory protocol: every version of a note is its own small file, never edited, so two agents saving at once lose nothing, and which note is current follows from which replaced which, never from a clock.

## What it puts on your computer

- The program, in a `.bimri` folder in your user folder: one file, [bimri.py](bimri.py). It needs Python 3.8 or later.
- Your notes, in a `.bimri` folder in each project, so the memory is portable: move the folder and the memory goes along. Git leaves it out, through an ignore file of its own.
- Two lines in `CLAUDE.md` and one sentence in `AGENTS.md`.
- Hooks in the settings of each app it finds, Cursor, GitHub Copilot and Antigravity included, with a small starter file beside them, so whichever of them you open next in that folder has the memory.

A copy of each file is kept first. Codex asks once, at set-up, whether BIMRI may run. Claude's own memory and `CLAUDE.md` work as before, and BIMRI searches that memory too without ever copying it into the project.

To take it out, tell your agent "Take BIMRI out of this folder," or run `python3 ~/.bimri/bimri.py setup --undo` there yourself. Its lines and hooks go, and your files and notes stay.

BIMRI itself never sends anything anywhere, and there's no network code in it. Your AI reads the notes the way it reads any other file in the folder, so they go to Claude or ChatGPT with the rest of the chat.

A deploy command that would put the memory online with a site is stopped first in Claude Code, Codex, Cursor and Antigravity, and the agent is told what to do instead. Cloudflare and Vercel are covered by name. Passwords and keys it recognises are masked.

## Where it works

Claude Code and Codex, in their apps or on their own, have been tried with each app's own program, on Windows. Cursor, GitHub Copilot, Antigravity and Claude Cowork are built to each app's published format but not yet tried inside the apps. [Tell us how it goes.](https://github.com/EvolutionUnleashed/bimri/issues)

Before each release, more than 1,300 [automatic checks](tests) run on Windows and Linux, and the real Claude Code and Codex play 18 everyday situations with it, each alone and then handing over to the other. It's built for a Mac as well, and hasn't been run on one yet.

## What it can't do

- **Catch every passing remark.** In our tests, a deadline mentioned on the way to a question was kept seven times out of eight. When something matters, "remember this" makes sure.
- **Guess what you meant.** It searches by words, not by meaning.
- **Spot every leak.** Copying the folder to a server by hand isn't noticed, and a password it doesn't recognise isn't masked.
- **Keep a secret from somebody who has the folder.** Leave `.bimri` out when you hand a project over.

## Coming from version 5

When you paste the line, `move-in` brings every current note over, with its history and whose word it was. Each project moves separately, and if a single note wouldn't come over exactly as it is, the move stops with nothing changed. A few unsettled things may come up for a yes or no. The old store stays until you delete it, and `go-back` puts version 5 back with whatever you've saved since.

The tickets, approvals and conflicts are gone. When two agents disagree, both notes stay, each with who said it and when, and what you've said yourself stands over what an agent wrote.

[CHANGELOG.md](CHANGELOG.md) has what changed, and version 5 is still on [its own branch](https://github.com/EvolutionUnleashed/bimri/tree/version-5).

## Read more

| | |
|---|---|
| Set it up, update it or take it out | [INSTALL.md](INSTALL.md) |
| How it works, and why it's built this way | [docs/design.md](docs/design.md) |
| What each app sends and takes | [docs/apps.md](docs/apps.md) |
| Put it inside a product of your own | [docs/products.md](docs/products.md) |
| Something's wrong, or missing | [Issues](https://github.com/EvolutionUnleashed/bimri/issues) |

---

If BIMRI saves you explaining yourself one more time, a star helps the next person find it.

Created by Stu Jordan, founder of [Evolution Unleashed](https://evolutionunleashed.com), a community of 65,000 people putting AI to work.

[AgentGuru](https://agentguru.ai/?utm_source=github&utm_medium=readme&utm_campaign=bimri) · [MIT license](LICENSE)
