# BIMRI · Persistent multi-agent memory

*Brief Interaction Memory & Retrieval Intelligence*

BIMRI is a free, open-source memory protocol for AI agents that work in a folder on your computer.

You can work with one agent or run several at the same time, even in different apps. They share the same project memory, stored locally in plain text files you own.

When you start a new chat or switch tools, your agent can see the decisions you’ve saved and what’s still outstanding. You don’t have to dig through old conversations or write a handover.

**BIMRI can also learn how you work.** Say your AI keeps reassuring you when you raise a concern, and you keep asking it to look for risks. BIMRI can pick up that pattern across different jobs. Next time, your agent can start with what might go wrong. You can see which replies it learned from and correct it if it got the wrong idea.

[Set it up](#set-it-up) · [How the protocol works](#how-the-protocol-works) · [App support](#app-support) · [Upgrading](#already-have-it)

## What happens when two agents are already working?

The last agent to save a note can be the one working from the oldest information.

Suppose Codex is updating your booking system using a 48-hour cancellation window. While it’s working, you change the window to 24 hours in Claude Code.

BIMRI tracks which chats received the old decision. Once Claude Code saves the change, BIMRI can pass it to Codex the next time Codex writes a file. You don’t have to send another message.

Here’s how that works with hooks enabled and both apps open in the project root.

```text
Codex         SessionStart       Reads the 48-hour limit
Claude Code   Saves the change   24 hours replaces 48
Codex         Writes a file      LIMIT = 48
              PostToolUse        Receives the new limit and a
                                 request to check what it just wrote
```

The file still says `48`, but Codex now knows the limit changed and can fix the code before handing it back to you. BIMRI supplies the correction. It doesn’t edit your code.

If the older chat saves your original instruction again, BIMRI checks when you gave it. Saving it late doesn’t make it your latest decision. If you actually change your mind and say 48 again, that counts.

## Set it up

You’ll need an [AI agent that can open a folder on your computer](#app-support). An ordinary web chat can’t do that. [Claude Cowork has a separate setup](INSTALL.md#claude-in-cowork).

Open your project folder and paste this into the chat. Avoid installing BIMRI in your entire home directory.

```text
Set up BIMRI from https://github.com/EvolutionUnleashed/bimri in this folder.
Follow the INSTALL.md there.
```

[INSTALL.md](INSTALL.md) walks your agent through checking the release checksum and running [one Python file](bimri.py). It needs Python 3.8 or later and uses only the standard library. BIMRI needs no account or API key of its own.

Setup backs up files before adding project instructions and app hooks. In Codex, approve BIMRI in **Review hooks** or `/hooks`. Open a new chat for the changes to take effect.

## How the protocol works

Your agent decides what a future chat will need, so it can miss a passing remark. When something matters, say “remember this”. The Python engine checks who said it and which parts still apply. It saves and retrieves notes without calling a model.

### Three tiers of memory

**1. Your rules**

Only your words can set a rule. BIMRI compares the agent’s note with what you typed. It checks dates and amounts, for instance, and whether a “never” went missing. When you confirm a rule with a simple “yes”, BIMRI keeps the question with your answer.

A note says whether BIMRI verified your words against the chat record or the app reported them. An agent’s conclusion stays attributed to the agent. A note from an email or website appears on the startup pages by subject only, so the text of an email can’t become a standing instruction.

**2. Facts and current work**

BIMRI can update one part of a note and keep the rest. If you move a launch from Thursday to Friday, it can change the date and keep the fact that the contract is still unsigned.

A new decision can take effect later with `starts:` or expire with `until:`. An instruction with `waits:` stays on a reminder list until the condition is met. A reminder gives the agent no permission to act.

**3. Patterns your agents learn**

BIMRI periodically asks your agent to look back at your feedback alongside what it did just before you responded. That includes work you liked. Each pattern describes how you tend to ask for something, how the agent responds and what it should do first next time.

With hooks enabled, the agent gets those patterns as a job begins and again when you come back with changes. Ask “Show me my BIMRI patterns” to see what it’s learned and which replies it’s basing that on.

In apps with chat records, a [new pattern](docs/design.md#how-the-two-of-them-work) needs at least three replies across two days and two chats. Your agent can use it straight away as a guess. You can agree with it, reword it or reject it. BIMRI keeps up to seven and a new guess can’t displace one you’ve agreed to. Your instructions always take priority.

### What goes into the context window?

Keep your existing `AGENTS.md` or `CLAUDE.md`. Setup adds the instructions for reading BIMRI alongside the instructions you already have.

- **At startup**, the agent gets two size-limited pages. `.bimri/page.md` contains your rules. `.bimri/now.md` covers lasting facts and current work, then lists older subjects by name. Full notes stay on disk.
- **With a message**, hooks supply new rules and changes to subjects the chat has already seen, then retrieve relevant notes by word or subject. The agent can use `find` to search and `show` to open a subject. Search needs no embeddings.
- **After a file write**, a hook can deliver a change even while the agent works without another prompt. Each chat has its own record of what it’s seen. A helper receiving an update doesn’t count as its parent having seen it.
- **When a long chat is compressed**, supported integrations restore the pages and previously supplied notes.

The memory uses tokens on your existing AI plan. As a guide, the startup pages take roughly 1,000 to 15,000 tokens, depending on how much you’ve saved. [How recall works](docs/design.md#recall) explains how BIMRI limits what goes into each chat.

A typical pattern review uses about 25,000 tokens. Each app counts separately. BIMRI normally asks for a review after 20 replies and three days, or five replies and three weeks. A first review of earlier chats or a broader monthly review can use more. You can switch patterns off for one project or everywhere.

### What happens when agents save at once?

Agents write small Markdown files to `.bimri/in/`. BIMRI files each version separately under `.bimri/notes/<subject>/`, records what it replaces and rebuilds the pages. You can inspect the history without having to untangle edits to one shared document.

If two agents add different facts about a subject, both can remain current. When an agent uses `replaces: all`, BIMRI normally keeps updates that agent hasn’t seen. In 6.1.2, if another agent saved a note in the same second your chat opened, BIMRI can count that note as seen. Both versions remain in history even if only one stays current.

BIMRI shares saved knowledge. Agents still need to coordinate edits to the same source file, and an unfinished conversation stays in its original app.

### Inspect the memory from a terminal

Run these from the project root. On Windows, replace `python3 ~/.bimri/bimri.py` with `python "$HOME/.bimri/bimri.py"` in PowerShell.

```sh
python3 ~/.bimri/bimri.py changes 24
python3 ~/.bimri/bimri.py show orders.cancelling
python3 ~/.bimri/bimri.py health --json
```

The first lists changes over the last 24 hours. Substitute one of your own subjects in the second. The last gives scripts a [health report and exit code](docs/design.md#for-scripts).

## App support

BIMRI is designed for one person using one or more agents. How a chat gets an update depends on the app.

- **Claude Code and ChatGPT’s Codex** have hooks for chat startup, messages and file writes. Open Claude Code in the project root for all of them. In a subfolder it can read the pages and leave notes, but gets no mid-job updates or patterns.
- **Cursor, GitHub Copilot and Gemini via Antigravity** have [hook integrations](docs/apps.md). Antigravity delivers a change after a write at the next step. Copilot lacks the pre-deploy check.
- **OpenClaw, Hermes and other MCP clients** can connect to [BIMRI’s local Model Context Protocol server](INSTALL.md#openclaw-hermes-and-other-apps-that-take-mcp-tools). The agent calls `read_memory` at startup and can query or save notes through tools. Claude Cowork can use an extension. These integrations rely on the agent to read again for updates.

[App notes and verification by version](docs/apps.md#seen-working) distinguish checks inside the apps from simulated events.

## Local ownership and portability

One work folder can cover all your projects, including a subfolder for each client. For separate notes, use [`setup --own`](INSTALL.md#4-set-it-up) in a subfolder. It starts empty. Existing notes in the parent stay there.

Project notes travel with the hidden `.bimri` directory. Git normally ignores it. If you move the folder to a new computer, run setup there and confirm the memory is yours.

Your user directory holds the engine, a recovery copy per project and your patterns. **Patterns can cross project boundaries**, even with separate notes. Each app reviews its own conversations. To keep a project out of future reviews, ask your agent to switch off BIMRI patterns for that project.

BIMRI makes no network calls. Anything your agent reads is subject to your AI provider’s usual handling. Anyone with access to the files can read them, and BIMRI can’t distinguish people sharing a login.

It masks recognised secrets and can stop [deploy commands](docs/design.md#safety-all-in-code) that would publish the memory in supported apps. Manual copies bypass those checks. Leave `.bimri` out of shared archives and deployments.

Ask your agent to forget a subject to erase its versions and recovery copy. That can’t erase your app’s own chat history. [Removing BIMRI](INSTALL.md#take-it-out) leaves your notes in place.

## Already have it?

On version 6, ask your agent to `Update BIMRI from https://github.com/EvolutionUnleashed/bimri` and follow [the update steps](INSTALL.md#update). The updater compares note counts before switching. For 6.1.2, rerun setup in each project to get the Claude Code subfolder changes. Cowork users should refresh the extension.

On version 5, use the [setup prompt](#set-it-up). [Migration](INSTALL.md#from-version-5) checks the notes before switching and `go-back` reverses the move.

[MIT licence](LICENSE) · [Release notes](CHANGELOG.md) · [Design decisions](docs/design.md) · [Embed BIMRI in a product](docs/products.md) · [Report an issue](https://github.com/EvolutionUnleashed/bimri/issues)

Created by Stu Jordan at [Evolution Unleashed](https://evolutionunleashed.com). Read [Remembering Is The Easy Part](https://stujordan.com/blog/remembering-is-the-easy-part/) for the thinking behind BIMRI, or visit [AgentGuru](https://agentguru.ai/memory/).
