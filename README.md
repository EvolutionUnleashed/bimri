# BIMRI: persistent memory for AI agents

**Tell it once. It remembers, and over time it learns how the two of you work.**

You've told your AI the same thing three times this week. Then you open a new chat and it's never met you.

BIMRI is a free, open source memory from Evolution Unleashed, for any AI that works in a folder on your computer: ChatGPT, Claude, Cursor, Gemini, GitHub Copilot, Hermes, OpenClaw and others. So far it's been tried in Claude Code and ChatGPT's Codex. It's built for the rest and not tried there yet.

Say something once, and every chat you open in that folder afterwards already knows it. An ordinary chat, in a web browser or in your AI's app, can't see your folders, so it can't use BIMRI. [These can](#set-it-up).

If your AI has a memory of its own, keep it on. Every AI you open in the folder shares this one. You can read it and correct it, and only your own words make a rule. It has three tiers:

1. **What you've told it.** How you want things done, from the day you say it.
2. **What's true and what's going on.** Decisions, facts, bookings, who's waiting for what.
3. **What it has come to understand.** How the two of you work, and where it keeps going wrong. [It works this one out by itself.](#it-learns-how-the-two-of-you-work)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/three-tiers-dark.png">
  <img src="docs/images/three-tiers.png" width="880" alt="Three tiers, each bigger than the last. One, what you've told it: “Keep my emails short, always.” Two, what's true and what's going on: the launch is on Thursday, and there's still no signed contract. Three, what it has come to understand, in your agent's words: “You tell me you're worried, and I tell you it'll be fine.” First: say what could go wrong, before anything good.">
</picture>

## Set it up

In your AI, open the folder you really work in, not your whole user folder, and paste this:

```
Set up BIMRI from https://github.com/EvolutionUnleashed/bimri in this folder.
Follow the INSTALL.md there.
```

Your agent does the rest in about a minute. Your memory stays local, as plain text on your computer, with no account and no API key. To see it work, tell it something worth remembering, then ask about it in a new chat there.

Your AI | Where to paste it
---|---
ChatGPT | Codex, inside the ChatGPT app
Claude | The Code tab in the Claude app, on any paid plan
Claude Cowork | You [open one file](INSTALL.md#claude-in-cowork) instead
Cursor, GitHub Copilot | Their own agent, with the folder open
Gemini | Google's Antigravity app
Hermes, OpenClaw, others with MCP tools | Your agent, which does [one more step](INSTALL.md#openclaw-hermes-and-other-apps-that-take-mcp-tools)

A line that tells an AI to follow a web page deserves a look first. It fetches one Python file, [bimri.py](bimri.py), a small file with its checksum, [SHA256SUMS](https://github.com/EvolutionUnleashed/bimri/releases/latest), and one page of instructions, [INSTALL.md](INSTALL.md). You can read all of it before anything runs, or follow the page by hand. If Python's missing, the agent asks before installing it.

[What it puts on your computer, and how to take it out](#what-it-puts-on-your-computer) · [Already have BIMRI?](#already-have-it)

## It learns how the two of you work

You put something right on one job. Then it goes wrong the same way on another that has nothing to do with the first, and you'd never think to make a rule about it.

So every few days, once there's enough to go on, your agent looks back over what you've said to it, good and bad, and what it had done just before. What it finds becomes a pattern: a sentence about the two of you, and what to do first next time. Here's a made-up one:

> **You tell me you're worried, and I tell you it'll be fine.**<br>
> First: say what could go wrong, before anything good.

"You" is you, and "I" is your agent. One day it's over a contract, another day over a launch.

It reads its patterns when a chat starts on a job, and again when you come back with changes. A new one is a guess, and your agent uses it from the first day. What you say in the chat always comes first. Now and then it tells you in a line what it's noticed, and you can answer or not.

You say | What happens
---|---
"Yes, that's it" | It's agreed, and the sentence stays word for word
"Not quite, it's more that..." | Your words replace its own
"No" | It's gone. BIMRI refuses the same words or nearly the same, and your agent is told not to bring it back in others
"Forget that one" | It's erased, with the words of yours it came from

It keeps seven at most. A better one can push out a guess, but never one you've agreed to. Once you've agreed to seven, nothing new goes in until you let one go.

**If you have clients:** one BIMRI is all you need. Give each client a folder inside your work folder, and every chat you open in there knows them all. If one has to be kept apart, open a chat in its folder and say "This folder is for one client. Give it a BIMRI memory of its own." Its notes then stay in there, unless you ask for that folder by name. It starts empty, so say your rules there again. What the shared memory has on that client stays there until you have it forgotten.

Patterns go to every project with BIMRI on that computer, but only the sentence and what to do about it, never your quotes. A pattern can still name a piece of work. To keep those out too, say "switch BIMRI's patterns off for this project" in a folder you've kept apart. From then on your agent uses none there, and skips those chats when it looks back. What it had from them is erased, except a pattern you've agreed to. That stays until you say "forget that one".

"Show me my BIMRI patterns" puts them all on one page, and you can switch them off everywhere. On the first day, in Claude Code and Codex, your agent offers to look back over the folder's earlier chats, if there are three or more.

## What else you'll notice

Your agent writes short notes as it answers, and you never tidy or trim them.

Change your mind in one chat and the others hear about it. Change one detail, and the rest of what you said still stands.

Ask for something to be done once something else has happened, and it goes on a list until then. BIMRI only reminds, and never sends anything.

Say "forget that" and it's erased from both copies BIMRI keeps, older versions included. If an instruction file or your app's own memory still has the words, you're told where.

Every note says who said it, when, and what it replaced. If one's wrong, say so or open the file.

## Why the agent doesn't forget to use it

If an agent has to remember to check its memory, sooner or later it won't. So Claude Code, Codex, Cursor, GitHub Copilot and Gemini hand it over by themselves: as a chat opens, with each message, and after a file is written.

Several agents can share the same notes, whichever AI they're in. That's multi-agent memory, and when two save at the same moment, nothing is lost.

It comes out of the plan you have. A look back is about 25,000 tokens, the same as having your AI read a 60-page document, every few days at most. The first one, if there are earlier chats, and one a month take more. Opening a chat takes 1,000 to 15,000, and starting a job about 1,000.

## What it puts on your computer

- In your user folder, a `.bimri` folder with the program and a second copy of your notes. That's a safety copy, kept apart for each project. The program needs Python 3.8 or later.
- In that same folder, your patterns, with short quotes of yours under each, and some of your replies until a look back has read them. All of that stays there. For Hermes, OpenClaw and Cowork the sentences are also on a page in the project's `.bimri`.
- In each project, a `.bimri` folder with your notes in plain text. They're portable, because they move with the project. Git leaves them out.
- Two lines and a short paragraph in `CLAUDE.md`, one sentence in `AGENTS.md`, and a few settings for Claude Code in `.claude/settings.local.json`, even if you use another AI.
- In each app that allows it, a few lines in its settings and a small starter file, so the app runs BIMRI at set moments. In a folder without BIMRI it does nothing and saves nothing.

It copies each file before changing it. Codex asks at set-up whether BIMRI may run, and may ask once more after an update.

To take it out, tell your agent "Take BIMRI out of this folder." Your files, notes and patterns stay. Delete the project's `.bimri` when you're done with the notes, and the one in your user folder once no project uses it.

BIMRI never sends anything anywhere, and has no network code. Your own AI reads the notes, so they go wherever the rest of the chat goes. The apps share the notes and patterns, and each looks back over its own chats, in folders that have BIMRI.

A deploy command that would put the memory online with a site is stopped first in Claude Code, Codex, Cursor and Gemini, and passwords and keys it recognises are masked.

## What it can't do

- **Catch every passing remark.** A deadline mentioned on the way to a question was kept seven times out of eight in our tests. When it matters, say "remember this".
- **Stop every old habit.** We had an agent do real jobs again with its patterns in front of it, and on some it made the same mistake.
- **Work as well in every app.** In Hermes, OpenClaw and Claude Cowork the patterns are only read at the start of a chat, which is weaker. In Claude Code, open your chats in the work folder itself: in a folder inside it they get your notes, but no patterns.
- **Tell two people on one login apart.** Whatever is typed there counts as yours.
- **Keep a secret from somebody who has the folder.** Leave `.bimri` out when you hand a project over. Copying it to a server by hand isn't noticed, and a password it doesn't recognise isn't masked.

Each release goes through more than 1,500 [automatic checks](tests). With 6.1.2, Claude Code got all 23 everyday situations right. Codex has played two of the four new ones, both right, and [not the others yet](docs/apps.md#seen-working). If we haven't tried your app, [tell us how it goes](https://github.com/EvolutionUnleashed/bimri/issues).

## Already have it?

**On version 6,** say "Update BIMRI from https://github.com/EvolutionUnleashed/bimri." The new version reads all your notes first. If it doesn't find them all, you keep what you have. You hear about the patterns before the first look back, so you can say no.

**On version 5,** paste the [set-up line](#set-it-up). Every note comes with you, checked before anything switches, and `go-back` undoes it.

INSTALL.md has the steps [from version 6](INSTALL.md#update) and [from version 5](INSTALL.md#from-version-5), and [CHANGELOG.md](CHANGELOG.md) what's new.

**Read more:** [how it works, and why](docs/design.md) · [inside a product of your own](docs/products.md) · [something wrong or missing](https://github.com/EvolutionUnleashed/bimri/issues)

---

If BIMRI saves you explaining yourself one more time, a star helps the next person find it.

Created by Stu Jordan, founder of [Evolution Unleashed](https://evolutionunleashed.com), a community of 65,000 people putting AI to work.

[AgentGuru](https://agentguru.ai/?utm_source=github&utm_medium=readme&utm_campaign=bimri) · [MIT license](LICENSE)
