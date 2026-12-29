# Setting up BIMRI

This page is for the AI agent that does it. The owner only says, in the folder their agents work in:

> Set up BIMRI from https://github.com/EvolutionUnleashed/bimri in this folder. Follow the INSTALL.md there.

"There" is this page, on GitHub. A project that still has version 5 has an `INSTALL.md` of its own: that one is out of date.

It takes about a minute, changes nothing that can't be put back, and nothing runs in the background afterwards.

## 1. The right folder

Be in the folder the owner really works in: the one that holds the project. Not their whole user folder, and not a folder that things only pass through, such as Downloads. If it isn't clear which one they mean, ask.

Every chat that is opened in that folder, or in any folder inside it, will have the memory. So if the owner has clients, one is enough: set it up in the folder that holds them all.

In Claude Code, the best place to open a chat is the folder itself. No hook runs in one that is opened further in. It reads the memory's two pages itself and saves to the same memory, but nothing comes beside a message, no patterns either, and nothing looks at what it writes or deploys. Claude Code may also ask the owner whether it may read up there.

## 2. Python

The program needs Python 3.8 or later and nothing else.

- Windows: `python --version`. (`python3` may only open the Microsoft Store there.) If that fails, try `py --version`.
- Mac and Linux: `python3 --version`.
- A Mac that has no Python yet answers with a line about `xcode-select` and opens a window that offers Apple's own developer tools. Python 3.9 comes with those, and that's enough. Tell the owner what the window is for before they decide.
- Codex on Windows runs your commands under an account of its own, and that one often can't start the owner's Python. If it isn't found, ask to run the command outside of that before you decide it's missing. The same goes for the set-up below, and for an update. Nothing after that needs it.
- Codex on a Mac or on Linux lets your commands write in the project and nowhere else. The set-up and an update have to write in the owner's own folder, so ask to run those two outside of that as well.
- Antigravity's sandbox hides the owner's own folder from your commands. Ask to run the set-up and an update outside of it.

Below, `python3` stands for whichever of them answered, and `~` for the owner's user folder: write that path out where your shell doesn't know the sign. If no Python answered, ask the owner before you install it.

## 3. The program

Download two files from the newest release into a temporary folder, outside the project:

- `https://github.com/EvolutionUnleashed/bimri/releases/latest/download/bimri.py`
- `https://github.com/EvolutionUnleashed/bimri/releases/latest/download/SHA256SUMS`

Check that you have the file that was published. The number this gives has to be the one in SHA256SUMS:

- Windows: `certutil -hashfile bimri.py SHA256`
- Mac: `shasum -a 256 bimri.py`
- Linux: `sha256sum bimri.py`

If they differ, stop and tell the owner.

## 4. Set it up

In the project's folder:

```
python3 "<where you put it>/bimri.py" setup
```

Read what it answers. It starts with one of these:

| It says | Do this |
|---|---|
| `Set up.` | Go on with step 5. |
| This folder has a version 5 memory | Run the same line with `move-in` instead of `setup`. See "From version 5" below. |
| This folder is part of another one, which has a memory already | Chats in here use that memory. There's nothing to do, unless it says to run `setup` in the bigger folder first. Only if the owner wants a separate one, for a client for instance: `setup --own`. Tell them that it starts empty, without their rules, and that what the bigger one has on that client stays there until they have it forgotten. |
| This folder already holds a memory, made on another computer or by somebody else | Ask the owner whether it is theirs. Then `setup --mine` or `setup --theirs`. |
| This is your whole user folder | Go to the folder they work in. |
| Anything else | It says what is in the way and that nothing was changed. Put that right and run it again. |

It keeps a copy of every file of theirs before it changes it, and names the folder those are in. In a git repository it also adds one line to `.git/info/exclude`, so that Claude Code's settings for this computer aren't committed.

## 5. Tell the owner

In a few plain words:

- The memory is there from the next chat they open in this folder. This chat doesn't have it yet.
- If they have clients: a folder for each in here, and every chat knows them all. If one has to stay apart, they open a chat in its folder and say: "This folder is for one client. Give it a BIMRI memory of its own."
- If they use Codex on this computer, Codex asks them once whether it may run: **Review hooks**, or `/hooks` in its command line. Only they can approve that.
- If they use Claude Cowork: see below.
- To have something remembered they just say it. To have something forgotten they say so. Everything is kept in plain text files in the folder `.bimri`, on this computer. BIMRI never sends anything anywhere.
- Every few days their agent looks back over what they've typed to it and keeps what it comes to understand about how they work and what their agents should do first, seven sentences at most. `patterns` shows them, and "switch that off" is enough to stop it. If the answer says it's still switched off in this folder, tell them that instead. If it says nothing about it, leave this out.
- If the answer says there are earlier chats, offer to look back over those now. It takes a few minutes and they can say no. Only do it when they say yes.

If the program's answer named anything else, such as an app that is too old, or a folder that looks like a website, tell them that too.

Then delete the two files you downloaded. The program has put itself where it belongs, in the folder `.bimri` in the owner's own user folder, once for every project.

## Claude in Cowork

A task in Cowork runs on a small computer of its own and can't start hooks, so there the memory is offered as tools. After the set-up, in the project's folder:

```
python3 ~/.bimri/bimri.py cowork
```

It makes one file, `BIMRI for Cowork.mcpb`, in the Downloads folder. The owner opens it, and Claude's own app asks whether to install it. It also gives you a few lines the owner can put in the instructions of their Cowork project. One file serves every project on the computer.

Somebody who uses nothing but Cowork can open `BIMRI-for-Cowork.mcpb` from the release page instead. It needs no Python: Claude's app brings its own. They choose their folder when they install it, then say in a task: "Start a BIMRI memory in this folder."

If you are in a Cowork task yourself and the owner can't install extensions: download `bimri.py` as in step 3, then run `python3 bimri.py setup --cowork` in the connected folder.

## OpenClaw, Hermes and other apps that take MCP tools

These have no hooks BIMRI can use yet, so the memory joins as tools. First do steps 1 to 4 above. For OpenClaw, the folder is the agent's own workspace, `~/.openclaw/workspace` unless the owner chose another. Then connect it. Write every path out in full, with `/` between the folders, on Windows as well.

OpenClaw:

```
openclaw mcp set bimri '{"command":"python3","args":["<user folder>/.bimri/bimri.py","serve","<project folder>"]}'
```

Windows PowerShell 5 loses the quotes in that line. Run it in PowerShell 7 or in Git Bash there.

Hermes:

```
hermes mcp add bimri --command python3 --args "<user folder>/.bimri/bimri.py" serve "<project folder>"
```

Anything else that takes a local MCP server over stdio: the same command and the same three arguments.

Then add this line of your own at the end of `AGENTS.md` in the project's folder, outside anything BIMRI wrote there:

> This folder has a memory, kept by the bimri tools. Call read_memory before you answer the first message of a chat, whatever it says. It tells you how to save what the owner says from now on.

Without that line an agent keeps facts and loses the owner's rules.

Hermes reads only one file of this kind: `.hermes.md` if there is one, then `AGENTS.override.md`, then `AGENTS.md`. Where one of the first two is there, the line goes in that one, with the sentence BIMRI put in `AGENTS.md`.

Tell the owner that the memory is there from the next chat, and that OpenClaw and Hermes haven't been tried from inside the app yet, so [we'd like to hear how it goes](https://github.com/EvolutionUnleashed/bimri/issues). If the tools don't show up: `openclaw mcp doctor bimri`, or `hermes mcp test bimri`.

One of these serves one folder. For a second project, give it a second name.

To take it out, run `setup --undo` as below, remove the server (`openclaw mcp unset bimri` or `hermes mcp remove bimri`) and take your line out of `AGENTS.md`.

## From version 5

`move-in` looks at everything before it changes anything, and stops if a single note wouldn't come over exactly as it is.

1. The first run changes nothing. It puts the notes in a few files for you to sort: which are standing rules, which are facts that stay true, which are neither. The top of each file says how, and several helpers can take one each. Then run it again.
2. It builds the new memory beside the old one, holds every note against version 5, and only then switches.
3. If it lists lines in CLAUDE.md or AGENTS.md that still describe version 5, take those out.
4. If it says something waits for the owner's word, tell them, and go through `review` together when it suits them. If it names lines somebody typed into `bimri.md` by hand, show them to the owner, and save what still holds.

`go-back` undoes all of it, and takes along what was saved in the meantime. The old store stays where it is until somebody runs `drop-old`.

## From an older memory

A `bimri.md` from before version 5, one somebody kept by hand, or the older edition for Cowork, which has a folder `BIMRI-Cowork`: these are free text, so no program can bring them over. You do. The set-up finds them and says how. In short: read what is there, show the owner what still looks true, and save what they say yes to. After the Cowork edition, ask them to take its lines out of the folder's instructions in Cowork as well.

## Update

The owner says: "Update BIMRI from https://github.com/EvolutionUnleashed/bimri."

A project with a `bimri-engine.py` and no `~/.bimri/bimri.py` on the computer is still on version 5. There this is the move: steps 1 to 5 at the top, with "From version 5".

Otherwise download `bimri.py` and `SHA256SUMS` as in step 3. Then:

```
python3 ~/.bimri/bimri.py update "<the new bimri.py>" <its number in SHA256SUMS>
```

The new version is tried on every memory on the computer first. If it finds more or fewer notes in one of them than the old version does, nothing changes. The version before it is kept, and the answer says how to put it back.

After the update, run `setup` once in the project's folder, in case the new version sets up something the old one didn't. If its answer names other folders, run it once in each of those too. With 6.1.2, chats opened in a folder inside them get the memory in Claude Code as well. Where there are clients' folders, tell the owner that a chat in any of them now knows them all. Only if one has to stay apart: `setup --own` in that folder. The extension for Cowork carries its own list of tools. Where the owner uses that, make it again with `cowork` and have them open the new file. Somebody who uses nothing but Cowork opens the new `BIMRI-for-Cowork.mcpb` from the release page, and that's the whole update.

## Take it out

The owner says: "Take BIMRI out of this folder."

```
python3 ~/.bimri/bimri.py setup --undo
```

This takes BIMRI out of the project and leaves the notes in `.bimri`. If it was the last project on the computer, it is taken out of the other apps too. Delete `.bimri` when the owner doesn't want the notes any more, and the folder `.bimri` in their user folder when no project uses it.

## When something isn't right

`python3 ~/.bimri/bimri.py health` says in plain words whether everything is well, and what to do if it isn't.
