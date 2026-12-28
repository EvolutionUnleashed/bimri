"""How it lives on a computer: the Python it starts, folders with two names, git, updates, two agents at once, and
what happens when something goes wrong in a hook."""
import ast
import glob
import json
import os
import re
import subprocess
import threading
import time
import unicodedata

from helpers import (
    number_of,
    ENGINE,
    PYTHON,
    WINDOWS,
    Apps,
    Computer,
    check,
    link_folder,
    network_name,
    load,
    main,
    read,
    text_in,
    unlink_folder,
    write,
)


def python_name():
    """What an agent has to type to start it, whatever this computer calls Python."""
    b = Computer("name")
    m = load(b.home, b.claude, b.codex)
    real = m.shutil.which
    whole = m.shell_quoted(m.short_path(m.python_program()).replace("\\", "/"))
    kept = os.path.join(b.home, "python")
    other = write(os.path.join(b.base, "other", "python"), "another Python")
    try:
        m.shutil.which = lambda name: None
        check("no short name here: the whole path", m.settle_python() == whole, m.settle_python())
        m.shutil.which = lambda name: other
        check("the short name is another Python: the whole path", m.settle_python() == whole)
        m.shutil.which = lambda name: m.python_program()
        first = "python" if WINDOWS else "python3"
        check("the short name is this very Python: that", m.settle_python() == first, m.settle_python())
        check("and it is kept for the hooks", read(kept).strip() == first)
        m.shutil.which = lambda name: None  # an app often starts a hook without the owner's own PATH
        m.python_command.cache_clear()
        check("a hook that can't look it up says the same", m.engine_command().startswith(first + " "))
        gone = os.path.join(b.base, "gone", "python3").replace("\\", "/")
        write(kept, gone + "\n")
        m.python_command.cache_clear()
        check("one that has gone since is settled anew", m.python_command() == whole, m.python_command())
    finally:
        m.shutil.which = real
    odd = "/opt/my python/it's here/python3"
    if not WINDOWS:
        check("a path with a space and an apostrophe survives the shell", _echo(m.shell_quoted(odd)) == odd)
    check(
        "times are read whatever the number of digits after the second",
        [m.parse_time("2026-12-23T10:00:00%s+07:00" % x).isoformat() for x in ("", ".1", ".1234", ".1234567")]
        == [
            "2026-12-23T10:00:00+07:00",
            "2026-12-23T10:00:00.100000+07:00",
            "2026-12-23T10:00:00.123400+07:00",
            "2026-12-23T10:00:00.123456+07:00",
        ],
    )
    if not WINDOWS:
        mode = lambda p: os.stat(p).st_mode & 0o777
        b.say("c", "hello there, how are the gift boxes doing")
        check("nobody else on this computer can look in", mode(b.home) == 0o700, oct(mode(b.home)))
        check("nor read the key", mode(os.path.join(b.home, "key")) == 0o600)


def _echo(line):
    return subprocess.run(["sh", "-c", "printf %s " + line], capture_output=True, text=True).stdout


def two_names():
    """One folder can be reached by more than one name."""
    b = Computer("two names")
    m = load(b.home, b.claude, b.codex)
    shop = b.folder
    link = os.path.join(b.base, "also-the-shop")
    if not link_folder(link, shop):
        return
    inside = os.path.join(link, "src", "page.html")
    check("a file through a link is inside the project", m.is_inside(inside, shop))
    check("and the other way round", m.is_inside(os.path.join(shop, "src"), link))
    check("the folder is inside itself", m.is_inside(shop, shop) and m.is_inside(link, shop))
    check("a longer name isn't inside", not m.is_inside(shop + "2", shop))
    check("nor is the folder above", not m.is_inside(b.base, shop))
    check("nor is a folder beside it", not m.is_inside(os.path.join(b.base, "home"), shop))
    b.run("save", "boxes", "Gift boxes cost 5.")
    r = b.drop("c", "van", "The van is blue.", os.path.join(link, ".bimri", "in"), cwd=link, project=link)
    check("a chat opened through the link saves into the same memory", "Saved as van" in r, r)
    r = b.run("find", "gift boxes", cwd=link)
    check("so does a command", "Gift boxes" in r, r)
    b.run("setup", cwd=link)
    known = os.listdir(os.path.join(b.home, "known"))
    check("set up through the link, it is still one memory", len(known) == 1, known)
    if os.path.isdir(shop.upper()):  # Windows, and a Mac as it comes
        check("so is one written in capitals", m.is_inside(os.path.join(shop.upper(), "src"), shop))
        loud = os.path.join(shop.upper(), ".bimri", "in")
        r = b.drop("d", "till", "The till is new.", loud, cwd=shop.upper(), project=shop.upper())
        check("and a chat opened that way saves into it too", "Saved as till" in r and len(b.files()) == 3, r)
    unlink_folder(link)


def network():
    """A project on a network drive, called by its name on the network. This computer's own drive has one too."""
    b = Computer("network")
    far = network_name(b.folder)
    if not far:
        return
    b.run("save", "boxes", "Gift boxes cost 5.")
    r = b.run("find", "gift boxes", cwd=far)
    check("a command given there finds the memory", "Gift boxes" in r, r)
    r = b.drop("c", "van", "The van is blue.", os.path.join(far, ".bimri", "in"), cwd=far, project=far)
    check("a chat there saves into it", "Saved as van" in r and len(b.files()) == 2, r)
    copy = os.path.join(b.base, "copy")
    told = os.path.join(b.folder, ".git", "worktrees", "copy")
    write(os.path.join(told, "gitdir"), network_name(b.base).replace("\\", "/") + "/copy/.git\n")
    write(os.path.join(copy, ".git"), "gitdir: %s\n" % network_name(told).replace("\\", "/"))
    there = network_name(copy)
    r = b.hook("start", {"session_id": "w", "cwd": there}, project=there)
    check("a git worktree beside it has the same memory", "# Memory" in r, r[:300])
    r = b.hook("start", {"session_id": "x", "cwd": copy}, project=copy)
    check("a file on this computer never sends it off to another one", r == "", r[:300])
    apps = Apps(b, "cursor")
    b.run("setup", cwd=far)
    said = far[len("\\\\localhost") :].replace("\\", "/")  # Cursor leaves the server out
    event = {"conversation_id": "y", "session_id": "y", "workspace_roots": [said]}
    r = text_in(apps.fire("cursor", "sessionStart", event, cwd=b.base))
    check("Cursor finds it too, with only half of its name", "# Memory" in r, (r[:300], apps.err))
    event = {"conversation_id": "z", "session_id": "z", "workspace_roots": [said + "-two"]}
    r = apps.fire("cursor", "sessionStart", event, cwd=b.base)
    check("and never one with a longer name", "# Memory" not in str(r), r)


def far_away():
    """A drive so far away that nobody waits until every folder on it is looked at."""
    b = Computer("far away")
    for i in range(6):
        b.run("save", "box.n%d" % i, "Box number %d is blue." % i)
    b.run("health")
    folders = glob.glob(os.path.join(b.home, "cache", "*", "folders.json"))[0]
    told = json.loads(read(folders))
    check("how long the last look at everything took is on record", 0 <= told["took"] < 60, told)
    for x in b.files():  # so that none of them counts as changed a moment ago
        for p in (os.path.join(b.folder, x), os.path.dirname(os.path.join(b.folder, x))):
            os.utime(p, (time.time() - 90,) * 2)
    b.run("health")
    told = dict(json.loads(read(folders)), took=30, full=time.time() - 9 * 86400)
    write(folders, json.dumps(told))
    by_hand = os.path.join(b.folder, next(x for x in b.files() if "/box.n3/" in x))
    text = read(by_hand).replace("blue", "green")
    with open(by_hand, "r+b") as f:  # changed in its place: the folder looks the same as before
        f.write(text.encode("utf-8"))
        f.truncate()
    write(os.path.join(b.folder, ".bimri", "notes", "box.n9", "01-ab2d.md"), "Box number 9 is yellow.\n")
    r = b.run("find", "box number")
    check("what was added there is seen at once", "yellow" in r, r)
    check("and not every folder is opened for it", "green" not in r, r)
    b.run("health")
    r = b.run("find", "box number")
    check("health looks at everything there is", "green" in r and "yellow" in r, r)
    check("and finds out how long that takes now", json.loads(read(folders))["took"] < 30)


def git():
    """What is made for this computer alone never goes along with a commit."""
    b = Computer("git", setup=False)
    line = "/.claude/settings.local.json"
    exclude = write(os.path.join(b.folder, ".git", "info", "exclude"), "# mine\n*.log\n")
    b.run("setup", program=ENGINE)
    check("the settings of this computer are kept out", read(exclude) == "# mine\n*.log\n%s\n" % line)
    b.run("setup", program=ENGINE)
    check("once", read(exclude).count(line) == 1, read(exclude))
    b.run("setup", "--undo")
    check("and undo leaves the list as it was", read(exclude) == "# mine\n*.log\n", read(exclude))

    b = Computer("git2", setup=False)  # the project is one folder of a bigger one
    top = os.path.join(b.base, "all")
    shop = os.path.join(top, "the shop")
    os.makedirs(os.path.join(top, ".git"))
    os.makedirs(shop)
    b.run("setup", cwd=shop, program=ENGINE)
    exclude = os.path.join(top, ".git", "info", "exclude")
    check("in a folder of a bigger project", read(exclude) == "/the shop%s\n" % line, read(exclude))

    b = Computer("git3", setup=False)
    write(os.path.join(b.folder, ".git"), "gitdir: ../main/.git/worktrees/shop\n")
    r = b.run("setup", program=ENGINE)
    check("a git worktree is left alone", r.startswith("Set up") and os.path.isfile(b.folder + "/.git"), r)


def inner_folders():
    """A folder inside the project. Claude Code reads the CLAUDE.md above it there, but neither the pages nor the hooks."""
    b = Computer("inner", project="agency")
    lines = lambda folder=b.folder, f="CLAUDE.md": read(os.path.join(folder, f))
    where = "opened in a folder inside this one"
    was = lines()
    check("a chat further in is told where the memory is", was.count(where) == 1, was)
    check("only in Claude Code, the one app that needs it", where not in lines(f="AGENTS.md"))
    b.run("setup")
    check("setting up again changes nothing", lines() == was, lines())
    old = "\n".join(x for x in was.split("\n") if where not in x)  # as version 6.1 left it
    write(os.path.join(b.folder, "CLAUDE.md"), old)
    new = os.path.join(b.folder, "clients", "new")
    os.makedirs(new)
    r = b.run("setup", cwd=new)
    check("what was set up earlier is set up again first", "in that folder first" in r and b.folder in r, r)
    beside = b.folder_beside("bakery")
    r = b.run("setup", cwd=beside).partition("Run this once in each")[2]
    check(
        "setting up elsewhere names that folder, and only that one", "/agency." in r and "bakery" not in r, r
    )
    b.run("setup")
    check("then the sentence is there", lines() == was, lines())
    r = b.run("setup", cwd=beside) + b.run("setup", cwd=new)
    check("and nobody is sent there any more", "earlier version" not in r, r)
    b.run("setup", "--undo")
    check("undo takes the sentence out", not os.path.exists(os.path.join(b.folder, "CLAUDE.md")))


def record_of(b, folder, chat, *typed, **more):
    """What Claude Code itself writes down of a chat. In a folder further in no hook runs, so this is all there is of it."""
    name = re.sub(r"[^A-Za-z0-9]", "-", unicodedata.normalize("NFC", os.path.realpath(folder)))
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    line = lambda t: dict(
        dict(type="user", cwd=folder, sessionId=chat, entrypoint="cli", timestamp=now),
        message=dict(role="user", content=t),
        **more
    )
    lines = [json.dumps(line(t), separators=(",", ":")) for t in typed]
    return write(os.path.join(b.claude, "projects", name, chat + ".jsonl"), "\n".join(lines) + "\n")


def left_from_further_in():
    """One memory in the work folder, and a folder in there for each client. No hook runs in a chat opened in one of those,
    so its note waits until anything else runs. Whoever that is, what the owner typed in there is theirs."""
    b = Computer("left", project="agency")
    mill, cafe = (os.path.join(b.folder, "clients", x) for x in ("mill", "caf\u00e9"))
    os.makedirs(mill)
    os.makedirs(cafe)
    b.start("top")
    b.say("top", "Good morning, what is there to do today?")
    whose = lambda about: [(n["said"], n["kind"], n["quote"]) for n in b.memory()[1].current_on(about)]

    def leave(about, words, typed=None, folder=mill, chat="", **more):
        """A chat in a client's folder writes a note: nothing runs there."""
        record_of(b, folder, chat or "in-" + about, "Hello", typed or words, **more)
        write(b.waiting(about + ".md"), "%s\n> %s\nrule: yes\n" % (words, words))

    bash = lambda chat, **k: b.hook(
        "wrote", dict({"session_id": chat, "tool_name": "Bash", "tool_input": {"command": "git status"}}, **k)
    )
    ways = {
        "a command": lambda: b.run("find", "mill", chat="top"),
        "a command nobody knows the chat of": lambda: b.run("find", "mill"),
        "a shell command": lambda: bash("top"),
        "a helper's": lambda: bash("top", agent_id="a1", agent_type="general-purpose"),
        "the end of a turn": lambda: b.hook("said", {"session_id": "top", "last_assistant_message": "Done."}),
        "a scheduled job": lambda: b.run(
            "find", "mill", chat="job", CLAUDE_CODE_ENTRYPOINT="sdk-cli", BIMRI_TYPED=""
        ),
    }
    for i, (who, files) in enumerate(ways.items()):
        words = "Never ring the mill before %d in the morning." % (i + 7)
        leave("mill.ring%d" % i, words)
        r = files()
        check("%s files it: still their rule" % who, whose("mill.ring%d" % i) == [("owner", "rule", words)], r)
    for who, files in (("a new chat", lambda: b.start("new")), ("a message", lambda: b.say("top", "And now?"))):
        words = "Always send %s to the mill by post." % who
        leave("mill.post", words)
        os.utime(b.waiting("mill.post.md"), (time.time() - 9,) * 2)  # the newest are left to whoever is writing them
        r = files()
        check("%s files it: theirs too" % who, ("owner", "rule", words) in whose("mill.post"), r)
    words = "The caf\u00e9 never wants an invoice on a Friday."
    leave("cafe.friday", words, folder=cafe)
    r = b.run("find", "invoice", chat="top")
    check("a folder with an accent", whose("cafe.friday") == [("owner", "rule", words)], r)

    # what nobody typed there stays the agent's
    words = "Always call the mill by its first name."
    leave("mill.name", words, typed="Call the mill, will you?")
    r = b.run("find", "mill", chat="top")
    check("other words than they typed aren't theirs", whose("mill.name")[0][0] == "agent", r)
    for i, more in enumerate((dict(entrypoint="sdk-cli"), dict(origin={"kind": "session"}), dict(isMeta=True))):
        words = "Always copy the bookkeeper in on letter %d to the mill." % i
        leave("mill.copy%d" % i, words, **more)
        r = b.run("find", "mill", chat="top")
        check("nor what a program put in there: %s" % more, whose("mill.copy%d" % i)[0][0] == "agent", r)

    # a client who is kept apart, a project beside this one, and a chat of days ago
    apart = os.path.join(b.folder, "clients", "bank")
    os.makedirs(apart)
    b.run("setup", "--own", cwd=apart)
    beside = os.path.join(b.base, "agency-two")
    os.makedirs(beside)
    for i, (who, folder, days) in enumerate(
        (("a client kept apart", apart, 0), ("a folder beside", beside, 0), ("a chat of last week", mill, 7))
    ):
        words = "Never tell anybody about loan number %d." % (i + 40)
        p = record_of(b, folder, "far-%d" % i, "Hello", words)
        os.utime(p, (time.time() - days * 86400,) * 2)
        write(b.waiting("loan%d.md" % i), "%s\n> %s\nrule: yes\n" % (words, words))
        r = b.run("find", "loan", chat="top")
        check("%s isn't looked into" % who, whose("loan%d" % i)[0][0] == "agent", r)

    # an answer there, with its question in the same record
    p = record_of(b, mill, "answers", "Hello")
    asked = "Shall I remember that the mill never pays by card?"
    say = lambda kind, t: json.dumps(
        dict(
            type=kind,
            cwd=mill,
            entrypoint="cli",
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
            message=dict(role=kind, content=[dict(type="text", text=t)]),
        ),
        separators=(",", ":"),
    )
    with open(p, "a", encoding="utf-8") as f:
        f.write(say("assistant", asked) + "\n" + say("user", "Yes please, do that for the mill.") + "\n")
    write(
        b.waiting("mill.card.md"), "The mill never pays by card.\n> Yes please, do that for the mill.\nrule: yes\n"
    )
    r = b.run("find", "card", chat="top")
    n = b.memory()[1].current_on("mill.card")[0]
    check("a yes in there answers the question asked in there", n["said"] == "owner" and "card" in n["text"], r)


def shut_out(folder):
    """What Claude Code is told to leave out of the chats in this folder."""
    p = os.path.join(folder, ".claude", "settings.local.json")
    return json.loads(read(p)).get("claudeMdExcludes") if os.path.isfile(p) else None


def kept_apart():
    """A client's folder with a memory of its own: nothing from the folder above it comes in, whatever the owner answers
    when Claude Code asks about the files that folder's CLAUDE.md names."""
    b = Computer("apart", project="Agency (new) [x] caf\u00e9")
    client = os.path.join(b.folder, "clients", "mill")
    os.makedirs(client)
    page = lambda folder, name="page": os.path.join(folder, ".bimri", name + ".md").replace("\\", "/")
    # a star in there stands for anything but a slash
    like = lambda x: re.escape(x).replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
    fits = lambda rules, p: any(re.fullmatch(like(x), p) for x in rules)
    # a Mac's folder for passing things has two names, and either will do
    shuts = lambda rules, p: fits(rules, p) or fits(rules, os.path.realpath(p).replace("\\", "/"))
    check("a folder with nothing above it shuts nothing out", shut_out(b.folder) is None, shut_out(b.folder))
    mine = json.dumps({"claudeMdExcludes": ["**/old/CLAUDE.md"]}, indent=2) + "\n"
    write(os.path.join(client, ".claude", "settings.local.json"), mine)
    r = b.run("setup", "--own", cwd=client)
    check(
        "the answer says from which one it is kept apart",
        "kept apart from the one in" in r and "caf\u00e9:" in r,
        r,
    )
    names = "kept apart from this one, for a client for instance: `clients/mill`."
    check(
        "the page above names the folder at once", names in read(page(b.folder)), read(page(b.folder))[:900]
    )
    rules = shut_out(client)
    check("the owner's own line stays", rules[0] == "**/old/CLAUDE.md" and len(rules) == 3, rules)
    check(
        "both pages above are shut out",
        shuts(rules, page(b.folder)) and shuts(rules, page(b.folder, "now")),
        rules,
    )
    check("its own are not", not shuts(rules, page(client)) and not shuts(rules, page(client, "now")), rules)
    check(
        "nor the owner's words above",
        not shuts(rules, os.path.join(b.folder, "CLAUDE.md").replace("\\", "/")),
    )
    check("no letter in there means something else", not re.search(r"[^ -~]|[()\[\]{}!]", rules[1]), rules)
    b.run("setup", "--own", cwd=client)
    check("set up again: no line twice", shut_out(client) == rules, shut_out(client))
    b.run("save", "fee", "The mill pays 500 a month.", cwd=client)
    b.run("save", "vans", "We have two vans.")
    told = "It is for chats opened in this folder"
    pages = [read(page(client, x)) for x in ("page", "now")]
    check(
        "both its pages say whom they are for", all(told in x.split("\n")[1] for x in pages), pages[0][:900]
    )
    check("those above don't", told not in read(page(b.folder)) + read(page(b.folder, "now")))
    m = load(b.home, b.claude, b.codex)
    mem = m.Memory(client)
    check(
        "nor what a chat opened in there is handed",
        told not in m.page_text(mem) and "500" in m.page_text(mem),
    )
    check(
        "and nobody takes it for a note",
        [n["about"] for n in mem.live] == ["fee"],
        [n["about"] for n in mem.live],
    )
    deeper = os.path.join(client, "archive")
    os.makedirs(deeper)
    b.run("setup", "--own", cwd=deeper)
    r = shut_out(deeper)
    check(
        "two folders above: four pages",
        len(r) == 4 and shuts(r, page(client)) and shuts(r, page(b.folder)),
        r,
    )
    check("still not its own", not shuts(r, page(deeper)), r)
    b.run("setup", "--undo", cwd=client)
    check(
        "undo leaves the owner's settings as they were", read(client + "/.claude/settings.local.json") == mine
    )
    r = read(page(b.folder))
    check(
        "and the page above names only the one that's left",
        "for instance: `clients/mill/archive`." in r,
        r[:900],
    )

    b = Computer("apart2", project="work/mill")  # the client's folder had its memory before the one above it
    above = os.path.dirname(b.folder)
    settings = os.path.join(b.folder, ".claude", "settings.local.json")
    check("nothing above yet", shut_out(b.folder) is None)
    b.start("a")
    b.run("setup", cwd=above)
    check("and none of its own above either", shut_out(above) is None, shut_out(above))
    b.start("b")
    r = shut_out(b.folder) or []
    check("the next chat that opens puts them in", len(r) == 2 and shuts(r, page(above)), r)
    b.run("save", "fee", "The mill pays 500 a month.")
    check("and the pages say it from the next note on", "kept apart" in b.page(), b.page()[:600])
    was = read(settings)
    os.utime(settings, (time.time() - 900,) * 2)
    stamp = os.stat(settings).st_mtime_ns
    b.start("c")
    check(
        "once: the one after it writes nothing",
        os.stat(settings).st_mtime_ns == stamp and read(settings) == was,
    )
    b.run("setup", "--undo", cwd=above)
    b.start("d")
    check("and they go again with the memory above", shut_out(b.folder) is None, shut_out(b.folder))
    b.run("save", "fee", "The mill pays 600 a month.")
    check("and so does the line", "kept apart" not in b.page() and "600" in b.page(), b.page()[:600])
    m = load(b.home, b.claude, b.codex)
    m.find_project = lambda *a: b.folder  # at the top of a drive the folder above is the folder itself
    check("a memory at the top of a drive never shuts itself out", m.pages_above(b.folder) == [])


def versions():
    """Newer replaces older, never the other way round, and only the published file gets in."""
    b = Computer("versions")
    m = load(b.home, b.claude, b.codex)
    order = (
        "6.0.0-dev.1 6.0.0-dev.2 6.0.0-dev.10 6.0.0-rc.1 6.0.0 6.0.1 6.0.10 6.1.0 7.0.0-dev.1 7.0.0".split()
    )
    mixed = sorted(reversed(order), key=m.version_order)
    check("versions in the right order", mixed == order, mixed)

    def made(version, name="new.py"):
        """The program as it is, under another version."""
        text = re.sub(r'(?m)^VERSION = "[^"]+"', 'VERSION = "%s"' % version, read(ENGINE))
        p = write(os.path.join(b.base, name), text)
        return p, number_of(p)

    installed = lambda: m.version_of(read(b.program))
    now = installed()
    new, number = made("6.98.0")
    r = b.run("update")
    check("without a file it says how", "Download" in r and b.code == 1 and installed() == now, r)
    r = b.run("update", new)
    check("without the number it goes nowhere", "long number" in r and installed() == now, r)
    r = b.run("update", new, "0" * 64)
    check("nor with another number", "isn't the file" in r and b.code == 1 and installed() == now, r)
    r = b.run("update", os.path.join(b.base, "nothing.py"), number)
    check("a file that isn't there", "nothing to read" in r and installed() == now, r)
    b.run("save", "boxes", "Gift boxes cost 5.")
    r = b.run("update", new, number.upper())
    check("the published file goes in", r.startswith("Updated from") and installed() == "6.98.0", r)
    named = re.search(r"Now run `(.+?) setup` once in the project's folder", r)
    check("and it says what comes next", named and "bimri.py" in named.group(1), r)
    old, _ = made("6.0.0-dev.1", "old.py")
    b.run("setup", program=old)
    check("setting up with an older one doesn't bring it back", installed() == "6.98.0")
    early, _ = made("6.98.0-dev.7", "early.py")
    b.run("setup", program=early)
    check("nor does one from before that release", installed() == "6.98.0")
    late, _ = made("6.98.1-dev.1", "late.py")
    b.run("setup", program=late)
    check("one from before the next release does", installed() == "6.98.1-dev.1")
    back = os.path.join(b.home, "before", "bimri-%s.py" % now)
    check("the one it took over from is kept", os.path.isfile(back), os.listdir(os.path.dirname(back)))
    r = b.run("update", back)
    check("and goes back in without a number", r.startswith("Updated from") and installed() == now, r)
    check("with every note there", "Gift boxes" in b.run("find", "gift boxes"))
    r = b.run("setup", AI_AGENT="claude-code_2-1-120_agent")
    check("a Claude Code that is too old is told", "2.1.120" in r and "2.1.147" in r, r)
    r = b.run("setup", AI_AGENT="claude-code_2-1-354_agent")
    check("one that is new enough isn't", "needs" not in r and r.startswith("Set up"), r)


def together():
    """Two agents set something up in the same second."""
    b = Computer("together", setup=False)
    apps = Apps(b, "codex")
    folders = [os.path.join(b.base, "project%d" % i) for i in range(5)]
    said = {}

    def go(folder):
        r = subprocess.run(
            [PYTHON, "-I", ENGINE, "setup"],
            cwd=folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=b.env,
        )
        said[folder] = (r.returncode, r.stdout, r.stderr)

    for folder in folders:
        os.makedirs(folder)
    threads = [threading.Thread(target=go, args=(x,)) for x in folders]
    [t.start() for t in threads]
    [t.join() for t in threads]
    check("five at once all go through", all(x[0] == 0 for x in said.values()), said)
    check("every project is known", len(os.listdir(os.path.join(b.home, "known"))) == 5)
    hooks = json.loads(read(apps.file("codex")))["hooks"]
    check("and what they share has everything once", all(len(x) == 1 for x in hooks.values()), hooks)
    m = load(b.home, b.claude, b.codex)
    with m.OneAtATime("setup"):
        t = threading.Thread(target=go, args=(folders[0],))
        said.clear()
        t.start()
        time.sleep(2)
        waits = not said
        try:
            m.OneAtATime("setup", 0.3).__enter__()
            why = "it got in"
        except m.Stopped as x:
            why = str(x)
    t.join()
    check("while one is at it, the next waits", waits and said[folders[0]][0] == 0, (waits, said))
    check("and says so when that takes too long", why.startswith("Nothing was changed. Another agent"), why)
    b = Computer("alone", setup=False)
    r = b.run("move-in", program=ENGINE)
    check("nothing is left behind by one that didn't go ahead", not os.path.exists(b.home), r)


def failing():
    """Something goes wrong inside a hook. The chat never notices, and `health` says it."""
    b = Computer("failing")
    b.start("c")
    b.env.pop("BIMRI_LOUD")

    def broken(kind="message"):
        return subprocess.run(
            [PYTHON, "-I", "-c", b.guard(), "hook", kind],
            cwd=b.folder,
            input=b'{"session_id": "c", "prompt": "my secret plan is to open on Sunday"',
            capture_output=True,
            env=dict(b.env, CLAUDE_PROJECT_DIR=b.folder),
        )

    r = b.run("health")
    check("all is well before", b.code == 0 and "error" not in r, r)
    r = broken()
    check("the chat never notices", (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r)
    r = b.run("health")
    check(
        "health says so, and where",
        b.code == 1
        and "stopped with an error 1 time in" in r
        and "ValueError" in r
        or "JSONDecodeError" in r,
        r,
    )
    broken()
    r = json.loads(b.run("health", "--json"))
    check("it counts them", len(r["hooks_failed"]) == 2 and r["well"] is False, r)
    check("never with a word of what was typed", not b.holding("secret plan"), b.holding("secret plan"))
    p = os.path.join(b.home, "cache", "failed.json")
    rows = json.loads(read(p))
    write(p, json.dumps([dict(x, when=x["when"] - 4 * 86400) for x in rows]))
    b.run("health")
    check("four days later it is over", b.code == 0)
    write(p, json.dumps([dict(x, version="5.9") for x in rows]))
    b.run("health")
    check("and so it is with a newer version", b.code == 0)


def endless():
    """Some apps never close their end of the line. The answer comes as soon as the whole of it is there."""
    b = Computer("endless")
    b.run("save", "boxes", "Gift boxes cost 5.")
    apps = Apps(b, "codex", "cursor", "antigravity")
    b.run("setup")
    b.start("c")

    def ask(command, pieces, env=None):
        """Send it, keep the line open, and see how long the answer takes."""
        p = subprocess.Popen(
            command,
            cwd=b.folder,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=dict(b.env, CLAUDE_PROJECT_DIR=b.folder, **(env or {})),
        )
        began = time.time()
        for x in pieces:
            try:
                p.stdin.write(x)
                p.stdin.flush()
            except OSError:  # it has answered already, and gone
                break
            time.sleep(0.2)
        got = {}
        t = threading.Thread(target=lambda: got.update(out=p.stdout.read()))
        t.start()
        t.join(20)
        took = time.time() - began
        p.kill()
        t.join()
        p.stderr.close()
        p.wait()
        try:
            p.stdin.close()
        except OSError:
            pass
        return got.get("out", b"").decode("utf-8"), took

    said = json.dumps({"session_id": "c", "prompt": "What do the gift boxes } cost?", "cwd": b.folder})
    said = said.encode("utf-8")
    line = [PYTHON, "-I", "-c", b.guard(), "hook", "message"]
    r, took = ask(line, [said])
    check("Claude Code: it answers", "additionalContext" in r and took < 10, (r, took))
    said = said.replace(b'"c"', b'"d"')
    cut = said.index(b"}") + 1  # a piece that ends in a bracket isn't the end of it
    r, took = ask(line, [said[:cut], said[cut:], b"\r\n"])
    check("sent in pieces, with an empty line after it", "additionalContext" in r and took < 10, (r, took))
    for app, event, data in (
        ("codex", "UserPromptSubmit", {"session_id": "x", "prompt": "hello there"}),
        ("cursor", "beforeSubmitPrompt", {"conversation_id": "y", "prompt": "hello there"}),
        ("antigravity", "PreInvocation", {"conversationId": "z", "lastUserInput": "hello there"}),
    ):
        data = dict(data, cwd=b.folder, workspace_roots=[b.folder], workspacePaths=[b.folder])
        command = apps.command(app, apps.entry(app, event))
        r, took = ask(command, [json.dumps(data).encode("utf-8")], {"BIMRI_TYPED": "codex"})
        check("%s: it answers" % app, r.strip() and took < 12, (r[:300], took))


def mistyped():
    """A command that isn't right says so, and does nothing."""
    b = Computer("mistyped")
    r = b.run("chekc", "x.md")
    check("a command there isn't", b.code == 2 and "no command called chekc" in r, r)
    r = b.run("setup", "--undoo")
    check("an option setup doesn't have", b.code == 2 and "--undoo" in r and "Taken out" not in r, r)
    r = b.run("find", "boxes", "--quick")
    check("an option find doesn't have", b.code == 2 and "--quick" in r, r)
    r = b.run("save", "boxes", "Gift boxes cost 5.", "--rul")
    check("or save: nothing is saved", b.code == 2 and not b.files(), (r, b.files()))
    r = b.run("check")
    check("check without a file", b.code != 0 and "Traceback" not in r and "check" in r, r)
    r = b.run("help")
    check("help lists them", b.code == 0 and "find WORDS" in r, r)
    r = b.run("version")
    check("version is only that", re.fullmatch(r"\d+\.\d+\.\d+(-\w+\.\d+)?", r), r)


def spellings():
    """Most Macs don't tell Shop from shop, nor an accent in one piece from one in two. Here is a pretend disk."""
    b = Computer("spellings")
    m = load(b.home, b.claude, b.codex)
    in_two = lambda p: unicodedata.normalize("NFD", p)
    shop = os.path.abspath(os.path.join(os.sep, "Users", "Ana", "Caf\u00e9", "Shop"))
    ways = [
        shop,
        os.path.join(os.path.dirname(shop), "SHOP"),
        in_two(shop),
        in_two(shop).replace("Caf", "CAF"),
    ]
    m.real_path = lambda p: p
    m.same_place = lambda a, b: a == b
    names = {m.one_name(p) for p in ways}
    check("a disk that tells them apart has four folders", names == set(ways), names)
    check("and none is inside another", not m.is_inside(os.path.join(in_two(shop), "drafts"), shop))
    m.same_place = (
        lambda a, b: unicodedata.normalize("NFC", a).lower() == unicodedata.normalize("NFC", b).lower()
    )
    names = {m.one_name(p) for p in ways}
    check("a Mac has one, with one name", len(names) == 1, names)
    check(
        "a folder in it is in it, whichever way",
        all(m.is_inside(os.path.join(p, "drafts"), shop) for p in ways),
    )
    check("and the other way round", all(m.is_inside(os.path.join(shop, "drafts"), p) for p in ways))
    check("a longer name still isn't", not any(m.is_inside(p + "s", shop) for p in ways))


def one_name_each():
    """Two things with one name, and the later one quietly takes the place of the first."""
    seen = {}
    for part in ast.walk(ast.parse(read(ENGINE))):
        if not isinstance(part, (ast.Module, ast.ClassDef)):
            continue
        for x in part.body:
            names = [x.name] if isinstance(x, (ast.FunctionDef, ast.ClassDef)) else []
            if isinstance(x, ast.Assign):
                names = [t.id for t in x.targets if isinstance(t, ast.Name)]
            for name in names:
                seen.setdefault((getattr(part, "name", ""), name), []).append(x.lineno)
    twice = {k: v for k, v in seen.items() if len(v) > 1}
    check("no two things in the program share a name", len(seen) > 500 and not twice, (len(seen), twice))


GROUPS = [
    python_name,
    one_name_each,
    two_names,
    spellings,
    network,
    far_away,
    git,
    inner_folders,
    left_from_further_in,
    kept_apart,
    versions,
    together,
    failing,
    endless,
    mistyped,
]

if __name__ == "__main__":
    main(GROUPS)
