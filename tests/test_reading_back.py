"""What a look back can get at: commands that aren't let into the owner's own folder, chats Codex has squeezed, and
chats an app keeps under another name than the folder's."""
import glob
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import types
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from helpers import ENGINE, PYTHON, WINDOWS, Apps, Computer, check, link_folder, main, read, text_in, write
from test_apps import MSG, READING_ONLY, START, WROTE, ev
from test_patterns import DAY, NEW_ONE, PLAIN, SAME, lines_of, owner_replies, patterns_on_it, quotes, state_of

ID = "0199f3c2-a17b-7b91-98af-%012d"
iso = lambda s: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(s))


def codex_record(b, n, rows, folder=None, days=None, squeezed=None):
    """Codex's own record of a chat: [(days ago, "owner" or "agent", words)]. `squeezed`: what does the squeezing."""
    began = time.time() - (rows[0][0] if days is None else days) * DAY
    line = lambda kind, at, **payload: json.dumps(dict(timestamp=iso(at), type=kind, payload=payload))
    text = lambda x, kind: [{"type": kind, "text": x}]
    lines = [line("session_meta", began, id=ID % n, cwd=folder or b.folder, source="vscode", originator="Codex Desktop")]
    for i, (ago, who, x) in enumerate(rows):
        at = time.time() - ago * DAY + i
        if who == "owner":
            item = dict(type="UserMessage", content=text(x, "text"))
            lines.append(line("event_msg", at, type="item_completed", item=item))
        else:
            lines.append(line("response_item", at, type="message", role="assistant", content=text(x, "output_text")))
    day = time.localtime(began)
    name = "rollout-%s-%s.jsonl" % (time.strftime("%Y-%m-%dT%H-%M-%S", day), ID % n)
    p = os.path.join(b.codex, "sessions", *time.strftime("%Y %m %d", day).split(), name)
    whole = "\n".join(lines) + "\n"
    return write(p + ".zst", squeezed(whole)) if squeezed else write(p, whole)


def a_baker_in_codex(b):
    chats = {}
    for chat, days, asked, did, said in owner_replies():
        rows = chats.setdefault("abcd".index(chat) + 1, [])
        rows += ([(days, "owner", asked)] if asked else []) + [(days, "agent", did), (days, "owner", said)]
    return {n: codex_record(b, n, rows) for n, rows in chats.items()}


class InCodex:
    """A chat in Codex. Its commands may read the owner's own folder and write nothing in it, the way Codex closes
    them off on a Mac and on Linux. The hooks run as the owner."""

    def __init__(self, b, n):
        self.b, self.chat, self.count = b, ID % n, 0
        self.app = Apps(b, "codex")

    def says(self, message, **more):
        return text_in(self.app.fire("codex", "UserPromptSubmit", ev("codex", self.b, self.chat, "message", prompt=message, **more)))

    def types(self, *args, shut=True):
        """(what came of the command itself, what the hook after it adds)"""
        start = [sys.executable, "-c", READING_ONLY, self.b.home] if shut else [PYTHON, "-I"]
        env = dict(self.b.env, CODEX_THREAD_ID=self.chat)
        r = subprocess.run(
            start + [self.b.program, *args], cwd=self.b.folder, capture_output=True, text=True, encoding="utf-8", env=env
        )
        came, self.code = (r.stdout + r.stderr).strip(), r.returncode
        return came, self.after(self.line(*args), came)

    def line(self, *args):
        return "python3 %s %s" % (self.b.program.replace("\\", "/"), " ".join('"%s"' % a if " " in a else a for a in args))

    def after(self, command, came, number=""):
        e = ev("codex", self.b, self.chat, "wrote", path="x", text="")
        self.count += 1
        e.update(tool_name="Bash", tool_input={"command": command}, tool_response=came, tool_use_id=number or str(self.count))
        env = {k: v for k, v in self.b.env.items() if k != "CODEX_THREAD_ID"}
        return text_in(self.app.fire("codex", "PostToolUse", e, env=env))

    def writes(self, name, text):
        p = write(self.b.waiting(name), text)
        return text_in(self.app.fire("codex", "PostToolUse", ev("codex", self.b, self.chat, "wrote", path=p, text=text)))


def in_codex(name):
    b = Computer(name, setup=False)
    a = InCodex(b, 99)
    b.run("setup", program=ENGINE)
    return b, a


def shut_out():
    """The whole of a look back from a chat whose commands can't write in the owner's own folder."""
    b, a = in_codex("shut-out")
    for n, log in a_baker_in_codex(b).items():
        InCodex(b, n).says("Write a line for the open day poster.", log=log)
    m, mem = patterns_on_it(b, last={"codex": int(time.time()) - 12 * DAY}, wide={"codex": int(time.time())})
    write(m.patterns_file(mem, "count-codex"), "." * 25)
    r = a.says("Write the sign for the window.")
    check("after some days a chat is asked for it", "time to look back" in r, r)
    p = m.patterns_file(mem, "job.json")
    job = dict(m.read_json(p, {}), cut=6)  # there was more than the hook had time for
    write(p, json.dumps(job))
    came, after = a.types("lookback")
    check("the replies are there already", "I only wanted one line" in came and "Hide the scales" in came, came[-1500:])
    check("and aren't given twice", after == "", after)
    check("nor gathered again behind its back", m.read_json(p, {}) == job)
    r = a.writes("look-back.md", NEW_ONE % quotes())
    check("what it found goes in", "1 new" in r and len(state_of(b)["patterns"]) == 1, r)
    came, after = a.types("lookback", "done")
    check("and it can see that it did", came == "It's in." and after == "", (came, after))

    came, after = a.types("lookback", "first")
    check("one that nobody got ready says so", "Nothing was done" in came and "Traceback" not in came, came)
    check("and the hook brings it", "I only wanted one line" in after and "It was only the price" in after, after[-1500:])
    write(b.waiting("look-back.md"), NEW_ONE % quotes())
    came, _ = InCodex(b, 98).types("lookback", "done")
    check("a file it can't take in stays where it is", "goes in by itself" in came or "It's in" in came, came)
    came, after = a.types("lookback", "done")
    check("until the hook has", not os.path.exists(b.waiting("look-back.md")), (came, after))


def settled_from_there():
    """A no is carried out once, whoever carries it out, and an erased note takes its words out of the patterns."""
    b, a = in_codex("settled-there")
    three = [lines_of(x, id="p%d" % i) for i, x in enumerate((SAME, PLAIN, "You say red, and I say green."))]
    patterns_on_it(b, *three)
    left = lambda: [p["sentence"] for p in state_of(b)["patterns"]]
    words = "no, drop that one, it isn't true"
    a.says(words)
    came, after = a.types("patterns", "no", "1", words)
    check("the command says it couldn't", "Nothing was done" in came and "Traceback" not in came, came)
    check("and ends well, because Claude Code calls no hook after one that didn't", a.code == 0, a.code)
    check("the hook does it", "Gone" in after and left() == [PLAIN, three[2]["sentence"]], (after, left()))
    check("and says which one it was, and what the others are called now", SAME in after and '1. "%s"' % PLAIN in after, after)
    came, after = a.types("patterns", "no", "1", words, shut=False)
    check("one that did work isn't done again", "Gone" in came and after == "" and len(left()) == 1, (came, after, left()))
    patterns_on_it(b, *three)
    b.run("patterns", "no", "1", words, chat=a.chat)
    after = a.after(a.line("patterns", "no", "1", words) + " > /dev/null", "")
    check("nor one that sent its answer nowhere", after == "" and len(left()) == 2, (after, left()))
    patterns_on_it(b, *three)
    another = InCodex(b, 98)
    another.says(words)
    said = [another.after(another.line("patterns", "no", "1", words), "not found", number) for number in ("7", "7", "8")]
    check(
        "in another chat it is another one, and told twice of one command the hook does it once",
        ["Gone" in x for x in said] == [True, False, True] and left() == [three[2]["sentence"]],
        (said, left()),
    )

    antigravity = Apps(b, "antigravity")
    b.run("setup")
    patterns_on_it(b, *three)
    chat = ID % 7
    antigravity.fire("antigravity", "PreInvocation", ev("antigravity", b, chat, "message", prompt=words))
    came = b.run("patterns", "forget", "1", words, chat=chat)
    e = ev("antigravity", b, chat, "wrote", path="x", text="")
    command = 'python3 %s patterns forget 1 "%s"' % (b.program.replace("\\", "/"), words)
    e.update(toolCall={"id": "i", "name": "run_command", "args": {"CommandLine": command, "Cwd": b.folder}}, result=came)
    antigravity.fire("antigravity", "PostToolUse", e)
    check("nor in an app that looks at every command", "Forgotten" in came and len(left()) == 2, (came, left()))

    owed = "My sister Petra owes us 300 pounds"
    a.says(owed + ", remember that.")
    a.writes("petra.md", "Petra owes 300 pounds.\n> %s" % owed)
    p = lines_of(SAME)
    p["from"].append(dict(p["from"][0], words=owed))
    patterns_on_it(b, p, shelf=[dict(p["from"][0], words=owed)])
    a.says("forget what I said about Petra")
    came, _ = a.types("forget", "petra", "forget what I said about Petra")
    check("an erased note says what it couldn't reach", "Forgotten" in came and "Traceback" not in came, came)
    a.says("What is next?")
    held = [x for x in b.holding("300 pounds") if x.startswith("home/")]
    check("and with the next message it is out of the patterns too", not held, held)


def hidden_from_it():
    """Antigravity doesn't show its agents' commands the owner's own folder, so none of them finds the program."""
    b = Computer("hidden-from", setup=False)
    app, chat = Apps(b, "antigravity"), ID % 5
    b.run("setup", program=ENGINE)
    b.run("save", "shop.hours", "We open at eight.")
    says = lambda: text_in(app.fire("antigravity", "PreInvocation", ev("antigravity", b, chat, "message", prompt="Go on.")))
    says()

    def types(line, came):
        e = ev("antigravity", b, chat, "wrote", path="x", text="")
        command = "python3 %s %s" % (b.program.replace("\\", "/"), line)
        e.update(toolCall={"id": "i", "name": "run_command", "args": {"CommandLine": command, "Cwd": b.folder}}, result=came)
        app.fire("antigravity", "PostToolUse", e)
        return says()

    came = "Command exited with code %d.\n\nCommand output:\n%s\n"
    r = types("find hours", came % (2, "python3: can't open file 'bimri.py': [Errno 2] No such file or directory"))
    check("what it looked for comes with its next step", "We open at eight" in r and "answers it from here" in r, r)
    r = types("find hours", came % (0, b.run("find", "hours")))
    check("and not when it did find it", r == "", r)


def which_folder():
    """A hook that does a command's work isn't told where that command ran. That can be in a client's folder, so it asks
    instead of switching off the project the chat is in."""
    b, a = in_codex("which-folder")
    antigravity, chat = Apps(b, "antigravity"), ID % 7
    b.run("setup")
    clinic = os.path.join(b.folder, "clients", "clinic")
    os.makedirs(clinic)
    b.run("setup", "--own", cwd=clinic)
    patterns_on_it(b, lines_of(SAME))
    its = b.memory()[0].project_id(clinic)
    nothing_yet_ = lambda: state_of(b)["off"] == [] and len(state_of(b)["patterns"]) == 1
    a.says("Switch the patterns off for this client.")

    came, after = a.types("patterns", "off", "here")
    line = re.search(r"patterns off here --in (.+)`", came)
    well = "Nothing was done" in came and "Nothing has been switched yet" in after and "--in" in after
    check("where the command can't do it, the hook asks for the folder", well and nothing_yet_(), (came, after, state_of(b)))
    there = line and os.path.samefile(line.group(1).strip("'\""), b.folder)
    check("and the command says the whole line, with the folder it ran in", there, came)
    after = a.after("cd clients/clinic && " + a.line("patterns", "off", "here"), "not found")
    check("also when it can be read in the command", "which folder" in after and nothing_yet_(), after)
    _, after = a.types("patterns", "off", "here", "--in", "clients/clinic")
    check("half a path won't do", "full path" in after and nothing_yet_(), after)
    _, after = a.types("patterns", "off", "here", "--in", clinic)
    check("with the whole of it, that one is off and nothing else", "Switched off" in after and state_of(b)["off"] == [its], after)
    b.run("patterns", "on", "here", cwd=clinic)
    came = b.run("patterns", "off", "here", cwd=clinic)
    after = a.after("cd clients/clinic && " + a.line("patterns", "off", "here"), came)
    check("one that did its work itself isn't done again", after == "" and state_of(b)["off"] == [its], (after, state_of(b)["off"]))
    _, after = a.types("patterns", "off")
    check("off everywhere needs no folder", "every project" in after and "all" in state_of(b)["off"], after)

    b.run("patterns", "on")
    b.run("patterns", "on", "here", cwd=clinic)
    says = lambda x: text_in(antigravity.fire("antigravity", "PreInvocation", ev("antigravity", b, chat, "message", prompt=x)))
    says("Switch the patterns off for this client.")

    def types(line):
        e = ev("antigravity", b, chat, "wrote", path="x", text="")
        command = "python3 %s %s" % (b.program.replace("\\", "/"), line)
        came = "Command exited with code 2.\n\nCommand output:\npython3: can't open file 'bimri.py': [Errno 2] No such file\n"
        e.update(toolCall={"id": "i", "name": "run_command", "args": {"CommandLine": command, "Cwd": clinic}}, result=came)
        antigravity.fire("antigravity", "PostToolUse", e)
        return says("Go on.")

    r = types("patterns off here")
    check("the same in Antigravity", "which folder" in r and state_of(b)["off"] == [], r)
    r = types('patterns off here --in "%s"' % clinic.replace("\\", "/"))
    check("where the next one does it", "Switched off" in r and state_of(b)["off"] == [its], r)


def set_up_from_there():
    """Setting up has to write in the owner's own folder. A command that can't gets told so in words."""
    b = Computer("set-up-there", setup=False)
    for system, number in ("a Mac", "1"), ("Linux", "30"):  # not permitted, and a read-only file system
        r = subprocess.run(
            [sys.executable, "-c", READING_ONLY, b.home, ENGINE, "setup"],
            cwd=b.folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=dict(b.env, REFUSED_WITH=number),
        )
        told = "Nothing was changed" in r.stdout and "outside of that" in r.stdout
        check("refused the way %s does it, it says what to ask for" % system, told, r.stdout + r.stderr)
        check("without falling over (%s)" % system, r.returncode == 1 and not r.stderr.strip(), r.stderr[-600:])
    own = write(os.path.join(b.folder, "AGENTS.md"), "The key to the shop is under the mat.\n")
    os.chmod(own, 0o600)
    b.run("setup", program=ENGINE)
    # Windows keeps an owner's folder to them by itself
    mode = lambda p: stat.S_IMODE(os.stat(p).st_mode)
    check("nobody else who uses the computer reads along from the first day", WINDOWS or not mode(b.home) & 0o077, oct(mode(b.home)))
    check("and a file of theirs stays theirs alone", "bimri" in read(own) and (WINDOWS or mode(own) == 0o600), oct(mode(own)))


# Codex's own program, as far as it is needed here: it hands over the chats it keeps
STANDS_IN = """
import json, sys, time
threads = json.load(open(sys.argv[1], encoding="utf-8"))
for line in sys.stdin:
    with open(sys.argv[2], "a", encoding="utf-8") as f:
        f.write(line)
    d = json.loads(line)
    if threads.get("silent") and d["method"] == "thread/read":
        continue
    if d["method"] == "initialize":
        print(json.dumps({"id": d["id"], "result": {}}), flush=True)
    if d["method"] == "thread/read":
        print(json.dumps({"method": "something/else"}), flush=True)
        t = threads.get(d["params"]["threadId"])
        if t and not d["params"]["includeTurns"]:
            t = dict(t, turns=[])
        print(json.dumps({"id": d["id"], "result": {"thread": t}} if t else {"id": d["id"], "error": {}}), flush=True)
"""


class ItsProgram:
    def __init__(self, b, **threads):
        self.asked = os.path.join(b.base, "asked.txt")
        what = write(os.path.join(b.base, "threads.json"), json.dumps(threads))
        script = write(os.path.join(b.base, "stands_in.py"), STANDS_IN)
        line = '"%s" "%s" "%s" "%s"' % (sys.executable, script, what, self.asked)
        self.path = os.path.join(b.base, "codex-program.cmd" if WINDOWS else "codex-program")
        write(self.path, "@" + line if WINDOWS else "#!/bin/sh\nexec " + line + "\n")
        os.chmod(self.path, 0o755)

    def asks(self):
        return [json.loads(x) for x in read(self.asked).splitlines()] if os.path.isfile(self.asked) else []


def squeezed_chat(b, n, folder, words, days):
    turns = [dict(startedAt=time.time() - days * DAY, items=[])]
    turns[0]["items"] += [dict(type="agentMessage", text="Here is a sign."), dict(type="userMessage", content=[dict(type="text", text=words)])]
    codex_record(b, n, [(days, "agent", "Here is a sign."), (days, "owner", words)], folder, squeezed=lambda x: "?" + x)
    return dict(id=ID % n, cwd=folder, source="vscode", createdAt=time.time() - days * DAY, turns=turns)


def squeezed():
    """Codex squeezes a chat after about a week. Python opens those by itself from 3.14 on. For the others Codex's own
    program is asked. Either way, a chat from a folder that isn't part of this is left alone."""
    b = Computer("squeezed")
    clinic = os.path.join(b.base, "clinic, without a memory")
    os.makedirs(clinic)
    ours, theirs, late = "The shop sign is far too loud.", "The clinic sign is far too loud.", "The van is wrong, start again."
    codex = ItsProgram(
        b,
        **{
            ID % 1: squeezed_chat(b, 1, b.folder, ours, 20),
            ID % 2: squeezed_chat(b, 2, clinic, theirs, 25),
            ID % 3: squeezed_chat(b, 3, b.folder, late, 3),
        }
    )
    m, mem = b.memory()

    def replies(kind, seconds=70):
        m.codex_to_ask.cache_clear()
        st = dict(m.kept_patterns(mem), last={"codex": time.time() - 9 * DAY})
        with patch.object(m, "codex_program", lambda: codex.path):
            got = [r["words"] for r in m.gather(mem, st, "codex", kind, time.time(), seconds)]
        m.codex_to_ask().stop()
        return got

    got = replies("first")
    check("the older ones are read back", ours in got and late in got, got)
    check("and none from a folder that has no memory", theirs not in got, got)
    asks = codex.asks()
    check("its program is started once for all of them", [x["method"] for x in asks].count("initialize") == 1, asks)
    whole = {x["params"]["threadId"] for x in asks if x["method"] == "thread/read" and x["params"]["includeTurns"]}
    check("what was said in the other folder isn't even asked for", whole == {ID % 1, ID % 3}, whole)
    write(os.path.join(b.home, "chats", (ID % 3).replace("-", "") + ".json"), json.dumps({"project": mem.id, "app": "codex"}))
    got = replies("near")
    check("a chat from this week that was squeezed since counts as well", got == [late], got)
    write(os.path.join(b.base, "threads.json"), json.dumps({"silent": True}))
    began = time.time()
    with patch.object(m, "CODEX_ANSWERS_IN", 0.5):
        got = replies("first")
    check("one that never answers is waited for once, and not long", got == [] and time.time() - began < 12, (got, time.time() - began))

    # and a Python that can open them
    class ZstdError(Exception):
        pass

    def opened(p, mode, **how):
        text = read(p)
        if text[:1] != "?":
            raise ZstdError("Unable to decompress Zstandard data")
        return io.StringIO(text[1:])

    package, zstd = types.ModuleType("compression"), types.ModuleType("compression.zstd")
    package.zstd, zstd.open = zstd, opened
    codex.path = os.path.join(b.base, "there is no such program")
    with patch.dict(sys.modules, {"compression": package, "compression.zstd": zstd}):
        got = replies("first")
        check("so does a Python that opens them itself", sorted(got) == sorted([ours, late]), got)
        broken = codex_record(b, 4, [(30, "owner", "Lost for good.")], squeezed=lambda x: "broken")
        got = replies("first")
        check("a damaged one is passed over", sorted(got) == sorted([ours, late]), got)
        os.remove(broken)
    if sys.version_info >= (3, 14):
        from compression import zstd as real

        p = codex_record(b, 5, [(12, "agent", "Here it is."), (12, "owner", "This one is really squeezed.")])
        with real.open(p + ".zst", "wt", encoding="utf-8") as f:
            f.write(read(p))
        os.remove(p)
        got = replies("first")
        check("a really squeezed one is opened", "This one is really squeezed." in got, got)
    offer = b.run("setup")
    check("a squeezed one isn't promised, because its folder doesn't show", "read back over" not in offer, offer)


def under_another_name():
    """Claude Code calls its folder after the real path, with an accent in one piece. A project can be reached through
    a link, and a Mac can hand over an accent in two."""
    for what in ("link", "accent"):
        b = Computer("named-" + what, setup=False)
        folder = os.path.join(b.base, "Dropbox" if what == "link" else "Cafe\u0301 Nova")
        if what == "accent":
            os.makedirs(folder)
        elif not link_folder(folder, b.folder):
            continue
        real = os.path.realpath(folder)
        name = re.sub(r"[^A-Za-z0-9]", "-", unicodedata.normalize("NFC", real))
        for chat, days, asked, did, said in owner_replies():
            rows = [("user", asked or "Go on."), ("assistant", did), ("user", said)]
            at = iso(time.time() - days * DAY)
            lines = [
                json.dumps(dict(type=who, cwd=real, origin={"kind": "human"}, timestamp=at, message=dict(role=who, content=x)))
                for who, x in rows
            ]
            write(os.path.join(b.claude, "projects", name, "%s-%s.jsonl" % (chat, str(days).replace(".", ""))), "\n".join(lines) + "\n")
        said = b.run("setup", program=ENGINE, cwd=folder)
        m, _ = b.memory()
        mem = m.Memory(folder)
        found = m.every_chat(mem, m.kept_patterns(mem), "claude")
        check("%s: every chat of the folder is found" % what, len(found) == 5, found)
        check("%s: and setting up offers to look back over them" % what, "5 earlier chats" in said, said)


def more_time():
    """A hook has a few seconds. What it had no time for is gathered again by a command that has more, and only then."""
    b = Computer("more-time")
    m, mem = b.memory()
    given = []

    def slow(mem, st, app, kind, until, seconds=70):
        given.append(seconds)
        time.sleep(seconds + 0.1 if seconds < 1 else 0)
        return [dict(at=int(time.time()), chat="c", app=app, words="No.", asked="", asked_at=0, did="", files=[], had=[])]

    with patch.object(m, "gather", slow):
        ask = lambda **k: m.LookBack(mem, "codex").start(**k)
        ask(seconds=0.2)
        ask(seconds=0.2)
        check("asked for twice it is the same", given == [0.2], given)
        ask()
        ask()
        check("with more time it is done once more", given == [0.2, 70], given)
        with patch.object(m.LookBack, "can_keep", lambda self: False):
            m.delete(m.patterns_file(mem, "job.json"))
            check("where nothing can be kept nothing is gathered", not ask()["replies"] and len(given) == 2, given)


def nothing_yet():
    """The few seconds a hook has can go by before it comes to the first reply. Then nothing has been read, and what has
    come in since the last look back still counts."""
    b = Computer("nothing-yet")
    m, mem = patterns_on_it(b, last={"codex": int(time.time()) - 5 * DAY}, wide={"codex": int(time.time())})
    write(m.patterns_file(mem, "count-codex"), "." * 25)
    last = state_of(b)["last"]

    def found(seconds, after):
        def slow(mem, st, app, kind, until, given=70):
            time.sleep(after)
            return []

        with patch.object(m, "gather", lambda *a: slow(*a)):
            look = m.LookBack(mem, "codex")
            start = look.start
            look.start = lambda kind="", *_, **__: start(kind, seconds)
            return look.ready(), look.text()

    ready, said = found(0.05, 0.1)
    check("the agent's own command has more time, so it is asked all the same", ready, said)
    check("and nothing is counted as read", m.replies_since(mem, "codex") == 25 and state_of(b)["last"] == last, state_of(b)["last"])
    ready, said = found(5, 0)
    check("when all was read and nothing was there, nobody is asked", not ready and "nothing to look back on" in said, said)
    check("and the count starts again", m.replies_since(mem, "codex") == 0 and state_of(b)["last"] != last, state_of(b)["last"])


def as_claude(b, folder, chat, words, days, **more):
    """Claude Code's record of one chat in a folder, letter for letter the way it writes one."""
    name = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(folder))
    rows = [("user", "Write the sign."), ("assistant", "Here is a sign."), ("user", words)]
    at = iso(time.time() - days * DAY)
    lines = [dict(type=who, cwd=folder, origin={"kind": "human"}, timestamp=at, message=dict(role=who, content=x)) for who, x in rows]
    p = write(os.path.join(b.claude, "projects", name, chat + ".jsonl"), "\n".join(json.dumps(x, separators=(",", ":")) for x in lines) + "\n")
    os.utime(p, (time.time() - days * DAY,) * 2)
    return p


def a_folder_within():
    """A client's folder can lie within the owner's own one. Switched off in there, its chats aren't read from above."""
    b = Computer("within")
    clinic = os.path.join(b.folder, "clients", "clinic")
    sub = os.path.join(clinic, "letters")
    os.makedirs(sub)
    chat = "00000000-0000-0000-0000-0000000000%02d"
    ours, theirs = "Our sign is far too loud.", "The clinic's sign is far too loud."
    as_claude(b, b.folder, chat % 1, ours, 3)
    as_claude(b, clinic, chat % 2, theirs, 4)
    as_claude(b, sub, chat % 3, theirs, 5)
    codex_record(b, 1, [(3, "agent", "Here is a sign."), (3, "owner", ours)])
    codex_record(b, 2, [(4, "agent", "Here is a sign."), (4, "owner", theirs)], clinic)
    m, mem = b.memory()

    def read_back(app, kind="first", **st):
        return " / ".join(r["words"] for r in m.gather(mem, dict(m.kept_patterns(mem), **st), app, kind, int(time.time())))

    apps = ("claude", "codex")
    check("without a memory of its own it's part of the whole", all(theirs in read_back(a) for a in apps), [read_back(a) for a in apps])
    b.run("setup", "--own", cwd=clinic)
    got = [read_back(a) for a in apps]
    check("with one of its own, and nothing switched off, it still is", all(theirs in x for x in got), got)
    r = b.run("patterns", "off", "here", cwd=clinic)
    for kind in ("first", "wide"):
        got = [read_back(a, kind) for a in apps]
        check("switched off in there, none of it is read from above (%s)" % kind, all(theirs not in x and ours in x for x in got), (r, got))
    offer = m.about_looking_back(b.folder)
    check("nor promised", "earlier chats" not in " ".join(offer), offer)
    there = m.WhoseChat(mem, m.kept_patterns(mem))
    check("a chat from before the clinic had one of its own is left alone too", not there.may_read(sub, mem.id), "")
    check("one that took place there stays unread, whatever became of the folder", not there.may_read(b.folder, m.project_id(clinic)), "")
    check("and so is one that Codex has squeezed", not there.may_read(clinic) and there.may_read(b.folder), "")
    moved = clinic + " (old)"
    os.rename(clinic, moved)
    there = m.WhoseChat(mem, m.kept_patterns(mem))
    check("also when the folder has gone since", not there.may_read(clinic) and not there.may_read(sub), "")
    os.rename(moved, clinic)
    b.run("patterns", "on", "here", cwd=clinic)
    check("on again, it is read again", all(theirs in read_back(a) for a in apps), [read_back(a) for a in apps])

    fern = os.path.join(b.folder, "fern")  # an assistant that brings a memory along, in a folder of ours
    write(os.path.join(fern, ".bimri", "kept-by"), "Fern\n")
    write(os.path.join(fern, ".bimri", "id"), "fern0001\n")
    os.makedirs(os.path.join(fern, ".bimri", "notes"))
    as_claude(b, fern, chat % 4, "Fern, that's between you and me!", 2)
    codex_record(b, 4, [(2, "agent", "Good morning."), (2, "owner", "Fern, that's between you and me!")], fern)
    got = [read_back(a) for a in apps]
    check("what they say to an assistant with a memory of its own isn't read", all("between you and me" not in x for x in got), got)

    alike = os.path.join(b.base, "shop north"), os.path.join(b.base, "shop-north")  # Claude Code has one name for both
    for folder in alike:
        os.makedirs(folder)
    b.run("setup", cwd=alike[0])
    as_claude(b, alike[0], chat % 5, "North is far too loud.", 2)
    as_claude(b, alike[1], chat % 6, "Nobody has a memory here!", 2)
    got = read_back("claude")
    check("nor a folder that only has the same name there", "North is far" in got and "Nobody has" not in got, got)


def a_clinic(name):
    """A client's folder within the owner's own one, each with a few chats: (the computer, the client's folder)."""
    b = Computer(name)
    clinic = os.path.join(b.folder, "clients", "clinic")
    sub = os.path.join(clinic, "letters")
    os.makedirs(sub)
    as_claude(b, b.folder, CHAT % 1, OURS, 40)
    as_claude(b, clinic, CHAT % 2, THEIRS, 41)
    as_claude(b, sub, CHAT % 3, THEIRS, 42)
    codex_record(b, 1, [(40, "agent", "Here is a sign."), (40, "owner", OURS)])
    codex_record(b, 2, [(41, "agent", "Here is a sign."), (41, "owner", THEIRS)], clinic)
    return b, clinic


CHAT = "00000000-0000-0000-0000-0000000000%02d"
OURS, THEIRS = "Our sign is far too loud.", "The clinic's sign is far too loud."


def kept_apart():
    """A client who is to be kept apart stays apart, also when their folder gets another name, when something else gets
    the old one, and when the memory is taken out of it."""
    b, clinic = a_clinic("apart")
    renamed, gone = clinic + "-2027", os.path.join(b.folder, "gone")
    b.run("setup", "--own", cwd=clinic)
    m, mem = b.memory()
    its = m.project_id(clinic)
    known = os.path.join(b.home, "known", its + ".json")

    def read_back():
        st, now = m.kept_patterns(mem), int(time.time())
        return [" / ".join(r["words"] for r in m.gather(mem, st, a, "first", now)) for a in ("claude", "codex")]

    def apart(name, *also):
        got = read_back()
        check(name, all(OURS in x and THEIRS not in x and all(y in x for y in also) for x in got), got)

    b.run("patterns", "off", "here", cwd=clinic)
    os.rename(clinic, renamed)
    b.start("c", cwd=renamed, project=renamed)
    had = lambda: [os.path.realpath(p) for p in json.loads(read(known)).get("before", [])]
    check("the place a folder had stays on record when it gets another name", had() == [os.path.realpath(clinic)], read(known))
    apart("so the chats from back then stay unread")
    b.run("setup", cwd=renamed)
    check("also when it is set up once more there", had() == [os.path.realpath(clinic)], read(known))
    os.makedirs(clinic)
    b.run("setup", "--own", cwd=clinic)  # the next client's, in a folder with the same name
    news = "The bakery's sign is far too loud."
    b.start(CHAT % 7, cwd=clinic, project=clinic)
    as_claude(b, clinic, CHAT % 7, news, 1)
    b.start(ID % 7, codex="vscode", cwd=clinic, project=clinic)
    codex_record(b, 7, [(1, "agent", "Here is a sign."), (1, "owner", news)], clinic)
    apart("when another client has the old name by now, that one's own chats are read, and the first one's aren't", news)
    b.run("setup", "--undo", cwd=clinic)
    shutil.rmtree(clinic)
    write(known, json.dumps({"name": "clinic-2027", "path": renamed}))  # all that 6.1.0 kept
    apart("nor is one read whose folder has gone, when nobody can say whose it was")
    st, other = m.kept_patterns(mem), m.project_id(b.folder_beside("garden"))
    ours = [m.WhoseChat(mem, dict(st, off=off)).may_read(gone, mem.id) for off in ([other], [its], [])]
    check("where a hook wrote down that it was ours, it can still have been theirs, by an older name", ours == [True, False, True], ours)
    b.run("setup", "--undo", cwd=renamed)
    whose = m.WhoseChat(mem, m.kept_patterns(mem))
    check("a folder that the memory has been taken out of stays apart too", not whose.may_read(renamed) and whose.may_read(b.folder), "")
    shutil.rmtree(os.path.join(renamed, ".bimri"))
    for chat, folder in ((8, renamed), (9, clinic)):  # from after the new name, and from before
        as_claude(b, folder, CHAT % chat, THEIRS, 43)
    apart("also when its notes have been deleted after that")
    r = b.run("setup", "--own", cwd=renamed)
    b.start(CHAT % 10, cwd=renamed, project=renamed)
    as_claude(b, renamed, CHAT % 10, news, 1)
    got = read_back()[0]
    check("set up there again, it is still switched off", news not in got and THEIRS not in got, got)
    check("and the owner hears that, and how it's switched on", "still switched off in this folder" in r and "patterns on here`" in r, r)
    b.run("patterns", "on", "here", cwd=renamed)
    got = read_back()[0]
    well = news in got and THEIRS in got and state_of(b)["off"] == [] == state_of(b)["apart"]
    check("until it is switched on in there", well, (got, state_of(b)["off"]))
    m.change_patterns(mem, lambda st: st.update(off=[]))
    got = read_back()
    check("with nothing switched off, a folder that has gone is no reason to leave one out", all(THEIRS in x for x in got), got)
    b.run("patterns", "off", "here", cwd=renamed)
    b.run("setup", "--undo", cwd=renamed)
    gone_then = THEIRS not in read_back()[0]
    r = b.run("patterns", "on", "here", cwd=renamed)
    got, st = read_back()[0], state_of(b)
    well = gone_then and THEIRS in got and st["off"] == [] == st["apart"]
    check("taken out while it was off, it can be switched on in there as well", well and "a part of" in r, (r, got, st["off"]))
    b.run("setup", "--own", cwd=renamed)
    shutil.rmtree(os.path.join(renamed, ".bimri"))
    b.run("setup", "--undo", cwd=renamed)
    known_now = list(m.known_projects().values())
    check("and one whose notes were deleted by hand is off the list once it's taken out", renamed not in known_now, known_now)


def renamed_around_them():
    """The client's folder stays the client's when the project around it gets another name, and in a worktree of that."""
    b, clinic = a_clinic("around")
    m, _ = b.memory()
    b.run("setup", "--own", cwd=clinic)
    b.run("patterns", "off", "here", cwd=clinic)
    b.run("setup", "--undo", cwd=clinic)
    shutil.rmtree(os.path.join(clinic, ".bimri"))
    was, b.folder = b.folder, b.folder + "-2027"
    os.rename(was, b.folder)
    b.start("x", cwd=b.folder, project=b.folder)
    clinic, nova = (os.path.join(b.folder, "clients", x) for x in ("clinic", "nova"))
    os.makedirs(nova)

    def typed(n, folder, words):
        """Three times, because the hook writes something down when it's opened: with it, without it, and in Codex."""
        as_claude(b, folder, CHAT % n, words + " %d" % n, 2)
        b.start(CHAT % n, cwd=folder, project=folder)
        as_claude(b, folder, CHAT % (n + 1), words + " %d" % (n + 1), 2)
        codex_record(b, n, [(2, "agent", "Here is a sign."), (2, "owner", words + " %d" % n)], folder)

    def read_back(root=b.folder):
        mem, now = m.Memory(root), int(time.time())
        got = [r["words"] for a in ("claude", "codex") for r in m.gather(mem, m.kept_patterns(mem), a, "first", now)]
        return {x for x in got if x[-1].isdigit()}  # the ones from in here

    typed(11, clinic, THEIRS)
    typed(13, b.folder, OURS)
    ours = {OURS + " 13", OURS + " 14"}
    check("what is typed in there after that isn't read from above either", read_back() == ours, read_back())
    tree = a_worktree(b, "june")
    its_clinic = os.path.join(tree, "clients", "clinic")
    os.makedirs(its_clinic)
    typed(21, its_clinic, THEIRS)
    typed(23, tree, OURS)
    ours |= {OURS + " 23", OURS + " 24"}
    check("nor is it in a worktree", read_back() == ours, read_back())
    far = a_worktree(b, "july", os.path.join(b.base, "far", "shop"))
    typed(25, far, OURS)
    ours |= {OURS + " 25"}  # of the other one no hook wrote down whose it was
    check("one that lies somewhere else is ours", read_back() == ours, read_back())
    shutil.rmtree(tree)
    shutil.rmtree(far)
    check("and tidied away, they are still whose they were", read_back() == ours, read_back())

    typed(31, nova, THEIRS)
    check("a client without a memory of their own is a part of ours", read_back() == ours | {THEIRS + " 31", THEIRS + " 32"}, read_back())
    os.rename(nova, nova + "-2027")
    b.run("setup", "--own", cwd=nova + "-2027")
    b.run("patterns", "off", "here", cwd=nova + "-2027")
    check("and theirs when they get one, also by the name before that", read_back() == ours, read_back())


def a_worktree(b, name, at=""):
    """A git worktree of the shop. Claude Code makes them in the project's own folder."""
    tree = at or os.path.join(b.folder, ".claude", "worktrees", name)
    told = os.path.join(b.folder, ".git", "worktrees", name)
    write(os.path.join(told, "gitdir"), os.path.join(tree, ".git") + "\n")
    write(os.path.join(tree, ".git"), "gitdir: %s\n" % told.replace("\\", "/"))
    return tree


def in_an_old_place():
    """The next client in a folder that has the name an earlier one's had."""
    b, clinic = a_clinic("old-place")
    renamed = clinic + "-2027"
    b.run("setup", "--own", cwd=clinic)
    m, mem = b.memory()
    its = m.project_id(clinic)
    b.run("patterns", "off", "here", cwd=clinic)
    os.rename(clinic, renamed)
    b.start("c", cwd=renamed, project=renamed)
    b.run("setup", "--undo", cwd=renamed)
    os.makedirs(clinic)
    r = b.run("setup", "--own", cwd=clinic)
    check("they start with patterns on", "looks back over" in r and state_of(b)["off"] == [its], (r, state_of(b)["off"]))
    b.run("patterns", "on", "here", cwd=clinic)
    check("switched on in there, the earlier one stays switched off", state_of(b)["off"] == [its], state_of(b)["off"])


def a_link():
    """A client's folder within the owner's one can be a link to a folder with a shorter path somewhere else."""
    b = Computer("link")
    far, nova = os.path.join(b.base, "n"), os.path.join(b.folder, "nova")
    os.makedirs(far)
    if not link_folder(nova, far):
        return
    b.run("setup", "--own", cwd=nova)
    as_claude(b, b.folder, CHAT % 1, OURS, 3)
    for n, folder in ((2, nova), (3, far)):  # an app can write down either
        as_claude(b, folder, CHAT % n, THEIRS + " %d" % n, 3)
    m, mem = b.memory()

    def read_back(root):
        return {r["words"] for r in m.gather(m.Memory(root), m.kept_patterns(mem), "claude", "first", int(time.time()))}

    b.run("patterns", "off", "here")
    check("with the owner's folder switched off, the client's chats are read", read_back(nova) == {THEIRS + " 2", THEIRS + " 3"}, read_back(nova))
    b.run("patterns", "on", "here")
    b.run("patterns", "off", "here", cwd=nova)
    check("and with the client's, the owner's", read_back(b.folder) == {OURS}, read_back(b.folder))


def in_app(b, A, app, folder, chat, said):
    """A little chat in an app that shows its folder only to the hook, and what an agent leaves of it in Cursor."""
    there = types.SimpleNamespace(folder=folder, base=b.base)
    fire = lambda event, kind, **k: text_in(A.fire(app, event[app], dict(ev(app, there, chat, kind, **k), **more), cwd=folder))
    more = {}
    if app == "antigravity":
        line = lambda kind, source, x: json.dumps(dict(type=kind, source=source, status="DONE", created_at=iso(time.time() - 60), content=x))
        typed = lambda x: line("USER_INPUT", "USER_EXPLICIT", "<USER_REQUEST>\n%s\n</USER_REQUEST>" % x)
        rows = [typed("Write the sign."), line("PLANNER_RESPONSE", "MODEL", "Here is a sign."), typed(said)]
        log = os.path.join(A.folders[app], "brain", chat, ".system_generated", "logs", "transcript.jsonl")
        more = dict(transcriptPath=write(log, "\n".join(rows) + "\n"))
        return fire(MSG, "message", prompt="Write the sign.")
    fire(START, "start")
    fire(MSG, "message", prompt=said)
    text = "asked: a sign\ndid: made one\nsaid: " + said
    p = write(os.path.join(b.folder, ".bimri", "in", "reaction.md"), text)
    return fire(WROTE, "wrote", path=p, text=text)


def where_it_was_typed():
    """Some apps keep no record that shows which folder a chat was in. Then it is what the hook wrote down when it was
    opened, or what a task named. Where nobody knows, it can have been the client who is to be kept apart."""
    from test_cowork import Tools

    b, clinic = a_clinic("typed-where")
    A = Apps(b, "cursor", "antigravity")
    b.run("setup")
    hermes = Tools(b, b.folder, app="hermes")
    m, mem = b.memory()
    left = m.patterns_file(mem, "left.json")

    def typed(n, folder, said, its_name=""):
        for app in ("cursor", "antigravity"):
            in_app(b, A, app, folder, "%s-%d" % (app, n), said)
        return hermes.use("how_we_work", folder=its_name or folder, what="reaction", asked="A sign", did="made one", owner_words=said)

    def read_back():
        now = int(time.time()) + 5
        st = lambda app: dict(m.kept_patterns(mem), last={app: now - 9 * DAY})
        return [sorted(r["words"] for r in m.gather(mem, st(a), a, "near", now)) for a in ("cursor", "antigravity", "tools-hermes")]

    both = sorted([OURS, THEIRS])
    typed(1, b.folder, OURS)
    typed(2, clinic, THEIRS, "/sessions/one/mnt/shop/clients/clinic")
    before = json.loads(read(left))
    check("with nothing switched off, all of it is read", read_back() == [both] * 3, read_back())
    b.run("setup", "--own", cwd=clinic)
    b.run("patterns", "off", "here", cwd=clinic)
    check("what was typed in the client's folder is known in every app", read_back() == [[OURS]] * 3, read_back())
    check("and gone from what is waiting", [r["words"] for r in json.loads(read(left))] == [OURS, OURS], read(left))

    b.run("patterns", "on", "here", cwd=clinic)  # and now as 6.1.0 wrote it, which kept no folder
    write(left, json.dumps([{k: v for k, v in r.items() if k not in ("folder", "project")} for r in before]))
    for p in glob.glob(os.path.join(b.home, "chats", "*.json")):
        write(p, json.dumps({k: v for k, v in json.loads(read(p)).items() if k != "folder"}))
    got = read_back()
    check("where nobody wrote it down, it is still read with nothing switched off", got == [both, both, []], got)
    b.run("patterns", "off", "here", cwd=clinic)
    got = read_back()
    check("and left alone as soon as something in there is", got == [[], [], []] and json.loads(read(left)) == [], (got, read(left)))

    b.run("setup", "--undo", cwd=clinic)
    r = typed(3, clinic, THEIRS)
    check("taken out while it was switched off, nothing more is kept from there", "switched off" in r and json.loads(read(left)) == [], (r, read(left)))
    typed(4, b.folder, OURS)
    check("nor read, and the owner's own is", read_back() == [[OURS]] * 3, read_back())


def no_more_than_theirs():
    """Something is switched off for one client. What has nothing to do with them stays as it is."""
    b = Computer("no-more")
    bakery, garden = b.folder_beside("bakery"), b.folder_beside("garden")
    m, mem = b.memory()
    tree = a_worktree(b, "june")
    for n, folder in enumerate((b.folder, tree, bakery)):
        as_claude(b, folder, CHAT % n, OURS + " %d" % n, 3 + n)
        codex_record(b, n, [(3 + n, "agent", "Here is a sign."), (3 + n, "owner", OURS + " %d" % n)], folder)

    def read_back():
        st, now = m.kept_patterns(mem), int(time.time())
        return ["".join(sorted(r["words"][-1] for r in m.gather(mem, st, a, "first", now))) for a in ("claude", "codex")]

    check("chats in a worktree and in another project are read", read_back() == ["012"] * 2, read_back())
    shutil.rmtree(os.path.join(bakery, ".bimri"))
    check("also when that one's memory has been deleted by accident", read_back() == ["012"] * 2, read_back())
    shutil.rmtree(tree)
    check("and when the worktree is tidied away", read_back() == ["012"] * 2, read_back())
    b.run("patterns", "off", "here", cwd=garden)
    check("something else being switched off changes nothing about that", read_back() == ["012"] * 2, read_back())

    b.run("patterns", "on", "here", cwd=garden)  # what 6.1.0 took doesn't say whose it is
    old = [{k: v for k, v in dict(q, chat=CHAT % i, app="claude").items() if k != "project"} for i, q in enumerate(lines_of(SAME)["from"])]
    patterns_on_it(b, dict(lines_of(SAME), **{"from": old}), shelf=old[:1])
    b.run("lookback", "first")
    os.remove(m.patterns_file(mem, "job.json"))
    for p in glob.glob(os.path.join(b.claude, "projects", "*", "*.jsonl")):
        os.remove(p)  # Claude Code clears its chats after a month
    b.run("patterns", "off", "here", cwd=garden)
    st = state_of(b)
    well = [len(p["from"]) for p in st["patterns"]] == [len(old)] and len(st["shelf"]) == 1
    check("what 6.1.0 took is written down as whose it is while the app can still tell", well, st)

    letters, clients = os.path.join(b.folder, "letters"), [os.path.join(b.folder, "clients", x) for x in ("clinic", "nova")]
    for folder in clients + [letters]:
        os.makedirs(folder)
    for folder in clients:
        b.run("setup", "--own", cwd=folder)
    b.run("patterns", "off", "here", cwd=clients[0])
    p = lines_of(SAME)
    p["from"] = [dict(p["from"][0], chat=CHAT % i, folder=letters, project=mem.id, words=OURS + " %d" % i) for i in range(3)]
    patterns_on_it(b, p, off=state_of(b)["off"])
    os.rename(letters, letters + "-2026")
    b.run("lookback", "first")
    left = [len(p["from"]) for p in state_of(b)["patterns"]]
    check("what was ours when it was taken stays, also when its folder gets another name", left == [3], state_of(b))
    b.run("patterns", "off", "here", cwd=clients[1])
    left = [len(p["from"]) for p in state_of(b)["patterns"]]
    check("and goes when it can have been the one that's switched off now", left == [], state_of(b))


def taken_before():
    """Switched off for a client: what was taken from their chats before that goes as well."""
    b, clinic = a_clinic("taken")
    m, mem = b.memory()
    left, job = (m.patterns_file(mem, x) for x in ("left.json", "job.json"))
    sub = os.path.join(clinic, "letters")

    def row(n, how):
        """A reply from one of the three chats, with what a version kept of whose it was."""
        folder, words = ((b.folder, OURS), (clinic, THEIRS), (sub, THEIRS))[n - 1]
        q = dict(chat=CHAT % n, at=int(time.time() - (39 + n) * DAY), app="claude", did="made a sign", words=words, note="")
        # back then the clinic had no memory of its own, so a hook wrote down the one above it
        return dict(q, **{"6.1.0": {}, "folder": dict(folder=folder), "hook": dict(folder=folder, project=mem.id)}[how])

    def as_it_was(how, **more):
        three = [lines_of(SAME, id="hunch"), lines_of(PLAIN, id="agreed", agreed=1), lines_of(SAME + " Again.", id="ours")]
        for p, ns in zip(three, ((1, 2, 3), (1, 2, 3), (1, 1, 2))):
            p["from"] = [row(n, how) for n in ns]
        patterns_on_it(b, *three, shelf=[row(n, how) for n in (1, 2, 3)], **more)
        write(left, json.dumps([dict(row(n, how), app="cowork") for n in (1, 2)]))

    def gone(name):
        st = state_of(b)
        got = {p["id"]: [q["words"] for q in p["from"]] for p in st["patterns"]}
        well = got == {"agreed": [OURS], "ours": [OURS, OURS]} and [q["words"] for q in st["shelf"]] == [OURS]
        page = read(m.patterns_file(mem, "patterns.md"))
        check(name, well and THEIRS not in page, (got, st["shelf"]))
        froms = [x for x in page.split("\n") if "From: " in x]
        well = len(froms) == 2 and all("from a project where patterns were switched off" in x and OURS in x for x in froms)
        check("and the owner's page says some of it came from there (%s)" % name[-9:], well, froms)
        check("an agent that looks back isn't given that as a quote", "switched off" not in m.pattern_in_full(st["patterns"][0], "claude"), "")

    b.run("setup", "--own", cwd=clinic)
    for how in ("hook", "folder", "6.1.0"):
        b.run("patterns", "on", "here", cwd=clinic)
        as_it_was(how)
        r = b.run("patterns", "off", "here", cwd=clinic)
        gone("switched off, their quotes go, and a guess that rested on those (%s)" % how)
        well = THEIRS not in read(left) and (how != "hook" or OURS in read(left))  # with no project it's nobody's
        check("and so does what an app left for the next look back", well, read(left))
    check("the answer says so", "Quotes from them are gone" in r and "agreed to stays" in r and "their page says where" in r, r)
    as_it_was("6.1.0", off=[m.project_id(clinic)])
    b.run("lookback", "first")
    gone("what an earlier version took although it was switched off goes with the next look back")
    os.remove(os.path.join(b.claude, "projects", re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(b.folder)), CHAT % 1 + ".jsonl"))
    as_it_was("6.1.0", off=[m.project_id(clinic)])
    os.remove(job)
    b.run("lookback", "first")
    check("and one nobody can say it of any more", [p["id"] for p in state_of(b)["patterns"]] == ["agreed"], state_of(b)["patterns"])
    page = read(m.patterns_file(mem, "patterns.md"))
    check("an agreed one that has nothing left says why", "From: chats that are, or may be, from a project" in page, page)

    b.run("patterns", "on", "here", cwd=clinic)
    for n, stays in ((1, True), (2, False)):
        write(job, json.dumps(dict(at=int(time.time()), app="claude", kind="near", tries=0, counted=1, replies=[row(n, "folder")])))
        b.run("patterns", "off", "here", cwd=clinic)
        what = "a look back that is going on goes on without them" if stays else "and is over when it has replies of theirs in it"
        check(what, os.path.isfile(job) == stays, "")


def off_is_off():
    """An agent can have been asked for a look back just before the owner switches all of it off."""
    b = Computer("off")
    for n in range(4):
        as_claude(b, b.folder, CHAT % n, OURS, 3 + n)
    m, mem = b.memory()
    job = m.patterns_file(mem, "job.json")
    for here in ((), ("here",)):
        b.run("lookback", "first")
        going = os.path.isfile(job)
        b.run("patterns", "off", *here)
        check("one that is going on is over", going and not os.path.exists(job), going)
        got = [b.run("lookback", *x) for x in (("first",), (), ("2",), ("second",))]
        well = all(OURS not in x and "switched off" in x and " ".join(("patterns on",) + here) + "`" in x for x in got)
        check("nothing is read any more, and the answer says how it's switched on", well, got)
        write(job, json.dumps(dict(at=int(time.time()), app="claude", kind="near", tries=1, counted=1, replies=[])))
        said = m.LookBack(mem, "claude").file(NEW_ONE)
        check("and a result that comes in late stays out", said.startswith("Not filed") and not state_of(b)["patterns"], said)
        os.remove(job)
        b.run("patterns", "on", *here)
        check("on again, it is read again", OURS in b.run("lookback", "first"), "")

    b, clinic = a_clinic("meanwhile")
    b.run("setup", "--own", cwd=clinic)
    m, mem = b.memory()
    job = m.patterns_file(mem, "job.json")

    def just_after(name, *here):
        """They switch it off, for the client or everywhere, in the moment that this has just been done."""
        real = getattr(m.LookBack if name == "held_to_the_rules" else m, name)

        def both(*a, **k):
            got = real(*a, **k)
            b.run("patterns", "off", *here, cwd=clinic)
            return got

        return patch.object(m.LookBack if name == "held_to_the_rules" else m, name, both)

    look = m.LookBack(mem, "claude")
    with just_after("gather", "here"):
        r = look.text(kind="first")
    check("switched off for a client while the chats are read, theirs stay out", OURS in r and THEIRS not in r + read(job), r[-600:])
    b.run("patterns", "on", "here", cwd=clinic)
    os.remove(job)
    with just_after("gather"):
        r = look.text(kind="first")
    check("switched off everywhere, all of it does", "switched off" in r and OURS not in r and not os.path.exists(job), r[-600:])
    b.run("patterns", "on")
    look.text(kind="first")
    rows = [dict(q, at=q["at"] - 9 * DAY * i, chat=CHAT % i) for i, q in enumerate([json.loads(read(job))["replies"][0]] * 3)]
    for r in rows:
        r.update(words=THEIRS + " %d" % r["at"], folder=clinic)
    look.keep_job(dict(json.loads(read(job)), kind="near", replies=rows))
    froms = "; ".join('1 Dec, a sign, "%s"' % r["words"] for r in rows)
    with just_after("held_to_the_rules", "here"):
        r = look.file(NEW_ONE % froms)
    check("and when it comes in at that moment, nothing of theirs is kept", state_of(b)["patterns"] == [] == state_of(b)["shelf"], (r, state_of(b)))


def while_it_is_busy():
    """Another agent is at the same thing for longer than a command waits. It says so, and doesn't fall over."""
    b = Computer("busy")
    m, _ = b.memory()
    with m.OneAtATime("patterns"):
        with ThreadPoolExecutor(3) as pool:
            said = list(pool.map(lambda x: b.run(*x), (["patterns", "off", "here"], ["patterns", "off"], ["lookback", "first"])))
    check("switched off or read back, it says to try again", all("Try again in a minute" in r and "Traceback" not in r for r in said), said)
    check("and nothing was switched", state_of(b).get("off", []) == [], state_of(b))


def in_one_app():
    """What was typed in one app goes to no other, also on a command line. And one look back goes on at a time."""
    b, a = in_codex("in-one-app")
    claudes, codexs, coworks = "I said this in Claude Code.", "I said this in Codex.", "I said this in Cowork."
    for n in range(4):
        as_claude(b, b.folder, CHAT % n, claudes, 3 + n)
        codex_record(b, n, [(3 + n, "owner", "Write the sign."), (3 + n, "agent", "Here is a sign."), (3 + n, "owner", codexs)])
    m, mem = b.memory()
    m.leave_reaction(mem, "asked: a sign\ndid: made one\nsaid: " + coworks, "cowork", "", "", b.folder)
    job = m.patterns_file(mem, "job.json")
    all_of_them = lambda r: [x for x in (claudes, codexs, coworks) if x in r]
    codex = dict(CODEX_THREAD_ID=a.chat)

    m.change_patterns(mem, lambda st: st.update(told=True, asked=dict(app="cowork", chat="", at=int(time.time()), tries=1)))
    for chat in ("", CHAT % 1):  # not every app says in there which it is
        r = b.run("lookback", "first", chat=chat)
        check("asked for in Claude Code, it is that app's, whatever another has just been asked (%s)" % chat[-1:], all_of_them(r) == [claudes], all_of_them(r))
        os.remove(job) if not chat else None
    r = b.run("lookback", "first", **codex) + b.run("lookback", "2", **codex) + b.run("lookback", **codex)
    check("while that goes on, a command in Codex gets none of it", not all_of_them(r) and "only for that one" in r, r)
    check("and it goes on", json.loads(read(job))["app"] == "claude" and b.run("lookback", "done", **codex) == "There is no look back going on.", "")
    m.change_patterns(mem, lambda st: st.update(last={"codex": int(time.time()) - 5 * DAY}, wide={"codex": int(time.time())}, asked={}))
    write(m.patterns_file(mem, "count-codex"), "." * 25)
    r = a.says("Write the sign for the window.")
    check("nor does its hook ask for one now", "time to look back" not in r and json.loads(read(job))["app"] == "claude", r)
    os.remove(job)
    r = b.run("lookback", "first", **codex)
    check("after that it gets its own", all_of_them(r) == [codexs], all_of_them(r))

    os.remove(job)
    r = m.LookBack(mem, "cowork", tools=True).text()
    check("the same in an app that only has the tools", all_of_them(r) == [coworks], all_of_them(r))
    for chat in ("", CHAT % 1):
        r = "".join(b.run("lookback", *x, chat=chat) for x in (("first",), (), ("2",), ("second",)))
        check("and nobody gets that on a command line (%s)" % chat[-1:], not all_of_them(r) and r.count("only for that one") == 4, r)
    write(b.waiting("look-back.md"), NEW_ONE)
    r = b.wrote("c", b.waiting("look-back.md"), NEW_ONE)
    check("a file that is dropped is no answer to it either", "Not filed" in r and os.path.isfile(job), r)
    j = json.loads(read(job))
    write(job, json.dumps(dict(j, at=int(time.time()) - 2 * 3600 - 60)))
    r = b.run("lookback", "first", chat=CHAT % 1)
    check("two hours later nobody waits for it any more", all_of_them(r) == [claudes], all_of_them(r))


def many_chats():
    """Some computers hold thousands of chats, and a hook has a few seconds."""
    b, a = in_codex("many-chats")
    m, mem = b.memory()
    zstd = lambda whole: whole
    for n in range(30):
        rows = [(3, "owner", "Write the sign."), (3, "agent", "Here is a sign."), (3, "owner", "Fine, number %d." % n)]
        codex_record(b, n, rows, os.path.join(b.folder, "window%d" % n), squeezed=zstd if n % 3 == 0 else None)
        os.makedirs(os.path.join(b.folder, "window%d" % n))
        write(os.path.join(b.home, "chats", (ID % n).replace("-", "") + ".json"), json.dumps(dict(project=mem.id, log="gone.jsonl")))
    st = m.kept_patterns(mem)
    listed, looks = m.glob.glob, []
    with patch.object(m.glob, "glob", lambda p, **k: looks.append(p) or listed(p, **k)):
        got = m.chats_since(mem, st, "codex", 0)
    check("the records of thirty chats are looked up in one go", len({c for _, c, _ in got}) == 30 and len(looks) <= 3, (len(got), looks))
    known, reads = m.known_projects, []
    with patch.object(m, "known_projects", lambda: reads.append(1) or known()):
        whose = m.WhoseChat(mem, st)
        may = [whose.may_read(os.path.join(b.folder, "window%d" % n)) for n in range(30)]
    check("and so are the projects of thirty folders", all(may) and len(reads) <= 4, (may, len(reads)))
    slow = lambda p: time.sleep(0.2) or whole_day(p)
    whole_day = m.codex_chat_folder
    for x in glob.glob(os.path.join(b.home, "chats", "*.json")):
        os.remove(x)
    with patch.object(m, "codex_chat_folder", slow):
        since = time.time()
        j = m.LookBack(mem, "codex").start("wide", seconds=1)
    well = time.time() - since < 3 and not j["replies"] and j["cut"] == 1
    check("a disk that is slow holds nobody up: whoever has more time goes on", well, (time.time() - since, j))
    check("and then all of it is read", len(m.LookBack(mem, "codex").start("wide")["replies"]) == 20, "")


def cant_be_read():
    """A chat's record can go while the program is looking, or be a link to nothing. That stops nobody."""
    b = Computer("cant-be-read")
    m, mem = b.memory()
    name = sorted(m.claude_names(b.folder))[0]
    folders = [os.path.join(b.claude, "projects", x) for x in (name, name + "-more")]
    row = dict(type="user", cwd=b.folder, message=dict(role="user", content="Hi."))
    for d in folders:
        write(os.path.join(d, "there.jsonl"), json.dumps(row, separators=(",", ":")) + "\n")
    listed = m.glob.glob
    also_gone = lambda p, **k: listed(p, **k) + [p.replace("*", "gone")] * p.endswith("*.jsonl")
    with patch.object(m.glob, "glob", also_gone):
        found = m.every_chat(mem, m.kept_patterns(mem), "claude")
        said = m.about_looking_back(b.folder)
        read_back = m.gather(mem, m.kept_patterns(mem), "claude", "first", int(time.time()))
    check("the others are found all the same", len([x for x in found if x[0].endswith("there.jsonl")]) == 2, found)
    check("setting up goes on, and so does a look back", len(said) >= 1 and read_back == [], (said, read_back))


GROUPS = [
    shut_out,
    settled_from_there,
    hidden_from_it,
    which_folder,
    set_up_from_there,
    squeezed,
    under_another_name,
    more_time,
    nothing_yet,
    a_folder_within,
    kept_apart,
    renamed_around_them,
    in_an_old_place,
    a_link,
    where_it_was_typed,
    no_more_than_theirs,
    taken_before,
    off_is_off,
    while_it_is_busy,
    in_one_app,
    many_chats,
    cant_be_read,
]

if __name__ == "__main__":
    main(GROUPS)
