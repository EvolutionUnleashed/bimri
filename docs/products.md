# For a product that brings this memory along

An assistant that comes as a folder, say, with its own settings, its own startup files and its own updates. It can carry this memory inside that folder and look after it for its owner, who never installs anything and never sees a second program at work.

What follows is what such a product can rely on from one version to the next.

## Set up

Put `bimri.py` in a folder named `.bimri` inside the product's own folder, for instance `<home>/.fern/.bimri/`, and always run it with `BIMRI_HOME` set to that folder and the home as the working directory:

```
python -I <somewhere>/bimri.py setup --mine --kept-by Fern --command ".fern/mem"
```

`--command` is how an agent starts the program there: a small launcher of yours that finds a Python and passes everything on. It is what the pages show, so it has to work as it stands, typed from the home.

| To do | Run | Went well when |
|---|---|---|
| A new memory | `setup --mine --kept-by <name> --command <launcher>` | the exit code is 0 and the answer starts with `Set up` |
| One from version 5 | `move-in --as-is --kept-by <name> --command <launcher>` | the exit code is 0 and `Moved.` is in the answer |
| A newer program | `update <the new file> <its SHA-256>`, run with the program that is there | the exit code is 0 and the answer starts with `Updated` |
| Can it read everything? | `selfcheck <home>` | it answers in JSON: `version`, `notes`, `current`, `page` |
| How is it doing? | `health --json` | the exit code is 0 |

The first two copy the program into `BIMRI_HOME` themselves, so they can be run from wherever the new file lies. When one of these doesn't go through, nothing has changed, and the answer says why. The version is the line that starts with `VERSION =`, near the top of the file.

## What it leaves to you

Set up this way, nothing outside `<home>/.bimri` and `BIMRI_HOME` is touched. No app gets hooks, CLAUDE.md and AGENTS.md stay as they are, and a BIMRI the owner has on the same computer for something else never meets this one. So three things are yours:

1. **The pages.** Put `.bimri/page.md` and `.bimri/now.md` in front of the agent at the start of every chat: `@.bimri/page.md` and `@.bimri/now.md` in CLAUDE.md, and a line to read both in AGENTS.md. In Claude Code the `@` lines only load by themselves in a chat opened in the home itself, so for one opened in a folder further in, CLAUDE.md needs a sentence of your own that has the agent open both pages.
2. **The hooks.** From your own hook, pass the app's JSON on as it came, and hand what comes back to the app as it stands. Nothing coming back is the usual answer. The exit code is always 0.

   | When | Run |
   |---|---|
   | a chat starts, is picked up again or was squeezed | `hook start` |
   | the owner sends a message | `hook message` |
   | something was written, or the owner answered a question the app put to them | `hook wrote` |
   | a turn is over | `hook said` |
   | before a command that puts something online or in an archive | `hook publish` |

   In Codex, add `--app codex`. Two things hang on `message`: only what comes through it counts as the owner's own words, and what the memory knows comes back with it. So never send it for a run that nobody typed.
3. **Permission to write in `.bimri/in/`.** That is where an agent leaves a note, with its file-writing tool. Nothing else in `.bimri` is ever written by hand.

## What you can count on

- The home can be renamed, moved, zipped and unpacked somewhere else. Where it is isn't written down anywhere, only the way from the program to it.
- On a new computer, `setup` again with the program from your own copy, and the memory is there.
- Runs that nobody watches can read the pages. Leave the hooks out for them, and refuse the folder `.bimri/in`, and nothing they come across ever gets into the memory.
- `forget` erases everywhere this program keeps something, and that includes what version 5 left behind. Copies you made of the folder yourself, before an update for instance, are yours to clear: do it when the answer starts with `Forgotten`.
