"""What a look back can get at: commands that aren't let into the owner's own folder, chats Codex has squeezed, and
chats an app keeps under another name than the folder's."""
import io
import json
import os
import re
import stat
import subprocess
import sys
import time
import types
import unicodedata
from unittest.mock import patch

from helpers import ENGINE, PYTHON, WINDOWS, Apps, Computer, check, link_folder, main, read, text_in, write
from test_apps import READING_ONLY, ev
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
    set_up_from_there,
    squeezed,
    under_another_name,
    more_time,
    cant_be_read,
]

if __name__ == "__main__":
    main(GROUPS)
