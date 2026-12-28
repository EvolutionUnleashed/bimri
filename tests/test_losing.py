"""Nothing that was saved gets lost: odd file names, crashes, a full disk, a folder that is cleaned out by
mistake, a Python that is gone."""
import contextlib
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

from helpers import ENGINE, TODAY, WINDOWS, Closed, Computer, check, in_days, main, pages, read, wipe, write


def late():
    b = Computer("late")
    b.start("c")
    b.say("c", "Nova costs 497 dollars now.")
    b.drop("c", "nova.price", "Nova costs 497 dollars.\n> Nova costs 497 dollars now.")
    write(b.waiting("nova.price.md"), "Nova costs 397 dollars.\n", age=5 * 86400)
    b.say("c", "what is on today then")
    L = [n for n in b.live().values() if n["about"] == "nova.price"]
    check(
        "a file written days ago does not retire a newer fact",
        "Nova costs 497 dollars." in [n["text"] for n in L],
        L,
    )
    check(
        "and carries the day it was written",
        any(
            "397" in n["text"] and n["when"][:10] == (TODAY - datetime.timedelta(days=5)).isoformat()
            for n in L
        ),
        L,
    )
    p = b.page()
    check("the newer one comes first on the page", p.index("costs 497") < p.index("costs 397"), p)
    n = len(b.files())
    write(b.waiting(".take-99-nova.size.md"), "Nova is small.\n", age=1)
    b.run("save", "nova.size", "Nova is small.")
    os.utime(b.waiting(".take-99-nova.size.md"), (time.time() - 90,) * 2)
    b.say("c", "and what else is on today")
    check(
        "what a crash left behind is not filed twice",
        len(b.files()) == n + 1 and not os.path.exists(b.waiting(".take-99-nova.size.md")),
        b.files(),
    )
    b2 = Computer("late2")
    b2.start("c")
    b2.say("c", "Nova costs 497 dollars. For Christmas it is 397 dollars.")
    b2.drop("c", "nova.price", "Nova costs 497 dollars.\n> Nova costs 497 dollars.")
    b2.drop(
        "c",
        "nova.price",
        "Nova costs 397 dollars for Christmas.\n> For Christmas it is 397 dollars.\nuntil: %s" % in_days(3),
    )
    f = [x for x in b2.files() if "/02-" in x][0]
    q = os.path.join(b2.folder, f)
    t = open(q, encoding="utf-8").read()
    write(q, t.replace("until: %s" % in_days(3), "until: %s" % in_days(-1)))
    b2.say("c", "right then")
    check(
        "the standing price is back when the offer ends",
        "costs 497" in b2.page() and "costs 397" not in b2.page(),
        b2.page(),
    )
    r = b2.run("show", "nova.price")
    check("show says the offer has ended", "ended" in r and "costs 497" in r, r)
    r = b2.drop(
        "c",
        "nova.price",
        "Nova costs 397 dollars for Christmas.\n> For Christmas it is 397 dollars.\nuntil: %s" % in_days(9),
    )
    check("the same offer again next year", "Saved as" in r and "costs 397" in b2.page(), r)


def names():
    b = Computer("names")
    b.start("c")
    b.say(
        "c",
        "No exclamation marks in anything you write for me please. Always spell it the American way "
        "when you write for me.",
    )
    b.drop(
        "c",
        "writing.style",
        "No exclamation marks.\n> No exclamation marks in anything you write for me please.\nrule: yes",
    )
    r = b.drop(
        "c",
        "writing.style",
        "Use American spelling.\n> Always spell it the American way when you write for me.\nrule: yes",
    )
    p = b.page().split("## What")[0]
    check("two rules under one name both stay", "No exclamation marks" in p and "American spelling" in p, p)
    check("and the reply says how to settle it", "Still in force beside it" in r and "`replaces:`" in r, r)
    check("both carry their date", len(re.findall(r"- \[[^\]]*owner\] ", p)) == 2, p)
    b.say("c", "Actually exclamation marks are fine.")
    r = b.drop(
        "c",
        "writing.style",
        "Exclamation marks are fine. American spelling everywhere.\n> Actually exclamation marks are "
        "fine.\nreplaces: all\nrule: yes",
    )
    check(
        "replaces: all settles it",
        "No exclamation" not in b.page() and "Exclamation marks are fine" in b.page(),
        (r, b.page()),
    )
    check(
        "and what the note says again itself isn't lost with it",
        "American spelling" in b.page(),
        (r, b.page()),
    )
    b.run("save", "prices", "Quote prices in dollars.")
    r = b.run("save", "prices2", "Quote prices in pounds.", "--replaces", "prices")
    check("replaces takes a subject name", "dollars" not in b.page() and "pounds" in b.page(), r)
    r = b.run("save", "prices3", "Quote prices in euros.", "--replaces", "nothing-here")
    check("and says when it names nothing", '"nothing-here"' in r and "nothing was struck out" in r, r)
    for i, t in enumerate(
        (
            "Rule: yes\nTea at four.",
            "Tea at four.\nrule: Yes",
            "Tea at four.\n- rule: yes",
            "Tea at four.\n**rule**: yes",
            "Tea at four.\n**Rule:** yes",
            "Tea at four.\n* **rule: yes**",
            "Tea at four.\nrule: true",
            "Tea at four.\nkind: rule",
            "Tea at four.\n**Kind:** Rule",
        )
    ):
        b.say("c", "Always have tea at four.")
        r = b.drop("c", "tea%d" % i, t + "\n> Always have tea at four.")
        check(
            "a rule however it is written (%d)" % (i + 1),
            b.live()[re.search(r"Saved as (\S+):", r).group(1)]["kind"] == "rule",
            r,
        )
    r = b.drop("c", "tea.shop", "The tea shop closes at five.\nkind: fact")
    n = [(n["kind"], n["text"]) for n in b.live().values() if n["about"] == "tea.shop"]
    check("and so is a fact", n == [("fact", "The tea shop closes at five.")], (n, r))
    r = b.drop("c", "tea.kinds", "Two are left.\nkind: green\n")
    n = [n["text"] for n in b.live().values() if n["about"] == "tea.kinds"]
    check("a line that only looks like it stays in the text", n == ["Two are left.\nkind: green"], (n, r))
    r = b.drop("c", "email.bob", "Bob wrote on Monday.\nabout: the invoice\nfrom: 5pm to 6pm he is out\n")
    n = [n for n in b.live().values() if n["about"] == "email.bob"]
    check(
        "lines that only look like options stay in the text",
        n and "about: the invoice" in n[0]["text"] and "from: 5pm" in n[0]["text"],
        r,
    )
    b.say("c", "The big box costs 21 now.")
    b.say("c", "Send the order when Marta replies.")
    b.run("save", "big.box", "The big box costs 18.")
    r = b.drop(
        "c",
        "big.box",
        "The big box costs 21.\n> The big box costs 21 now.\n**replaces:** The big box costs 18.\n",
    )
    check(
        "what is over, in bold letters",
        "costs 18" not in b.page() and "costs 21" in b.page() and "**" not in b.page(),
        r,
    )
    r = b.drop(
        "c",
        "order",
        "Send the order when Marta replies.\n> Send the order when Marta replies.\n**Waits:** Marta replies\n",
    )
    n = [n for n in b.live().values() if n["about"] == "order"]
    check(
        "and what something waits for",
        n and n[0]["waits"] == "Marta replies" and "**" not in n[0]["text"],
        (r, n),
    )
    b.run("save", "x.done", "Call the printer.", chat="c")
    r = b.drop("c", "x.done", "Call the printer.\ndone: yes")
    check("the same words with done: yes", "Call the printer" not in b.page(), r)
    b.say("c", "A studio day is a day, never a package.")
    b.drop("c", "studio", "A studio day is a day.\n> A studio day is a day, never a package.")
    r = b.drop(
        "c", "studio", 'A studio day is a day.\n> A studio day is a day, never a package.\nnever: "package"'
    )
    check("the same words with never:", "Ruled out from now on" in r, r)


@contextlib.contextmanager
def still_writing(p):
    """Another chat is at work on this file for as long as it takes, on a slow computer too."""
    done = threading.Event()

    def write_on():
        while not done.wait(0.2):
            with contextlib.suppress(OSError):
                os.utime(p)

    t = threading.Thread(target=write_on)
    t.start()
    try:
        yield
    finally:
        done.set()
        t.join()


def taken():
    b = Computer("taken")
    b.start("c")
    b.start("z")
    p = write(b.waiting("deposit.md"), "The deposit is 4,200.\n", age=9)
    with Closed(p):
        b.say("z", "hello there again")
    time.sleep(0.1)
    left = os.listdir(os.path.dirname(p))
    [os.utime(os.path.join(os.path.dirname(p), x), (time.time() - 90,) * 2) for x in left]
    b.say("z", "hello there once more")
    check(
        "a file that cannot be read is kept and filed later",
        b.says().get("deposit") == "The deposit is 4,200.",
        (left, b.says()),
    )
    p = write(b.waiting("slow.md"), "")
    b.run("find", "x")
    check("an empty file is given a minute", os.path.exists(p))
    write(p, "The slow one arrived.\n", age=5)
    b.say("z", "and once more")
    check("and filed when it has words", "slow" in b.says(), b.says())
    p = write(b.waiting("other.md"), "half of a no")
    write(b.waiting("mine.md"), "This one is mine.\n")
    with still_writing(p):
        r = b.hook(
            "wrote",
            {
                "session_id": "c",
                "tool_name": "Bash",
                "tool_input": {"command": "cat > .bimri/in/mine.md <<EOF"},
            },
        )
    check(
        "a shell save files its own file and leaves another chat's alone",
        "Saved as mine" in r and "half of a no" not in r and os.path.exists(p),
        r,
    )
    [n for n in b.live().values() if n["about"] == "mine"][0]["chat"] == "c" or check(
        "with the right chat", False
    )
    os.chmod(write(b.waiting("ro.md"), "Read only: 5,000.\n", age=5), 0o444)
    b.say("z", "one more time")
    check(
        "a read-only file is filed once and gone",
        "ro" in b.says() and not os.path.exists(b.waiting("ro.md")),
        b.says(),
    )
    for i, f in enumerate(
        ("noext", "UP.MD", "long.markdown", "sub/deep.md", "sub2/03-new.md", "q" * 230 + ".md")
    ):
        write(b.waiting(*f.split("/")), "Name number %d.\n" % i, age=5)
    b.say("z", "file them all please")
    t = set(b.says().values())
    check(
        "every kind of file name is taken",
        all("Name number %d." % i in t for i in range(6)),
        (sorted(t), sorted(os.listdir(os.path.join(b.folder, ".bimri", "in")))),
    )
    for i in range(60):
        write(b.waiting("pile%d.md" % i), "Pile number %d.\n" % i, age=9)
    s, quick = b.quick(20, lambda: b.say("z", "is that everything"))
    check("a pile of 60 never holds a message long (%.1f s)" % s, quick)
    for _ in range(12):
        b.say("z", "is that everything %d" % _)
    check(
        "and all of it is filed in the end",
        sum(x.startswith("Pile") for x in b.says().values()) == 60,
        len(b.says()),
    )
    m, x = b.memory()
    real = m.Memory.add_file

    def boom(*a, **k):
        raise OSError(28, "No space left on device")

    m.Memory.add_file = boom
    p = write(b.waiting("full.md"), "Disk is full.\n")
    r = m.file_waiting(m.Memory(b.folder), "c", "", b.folder, only=p)
    m.Memory.add_file = real
    check(
        "a full disk is said and nothing is lost",
        "Not saved yet" in " ".join(r) and any("full" in f for f in os.listdir(os.path.dirname(p))),
        r,
    )


def folder():
    b = Computer("folder")
    b.start("c")
    for i in range(6):
        b.run("save", "n%d.x" % i, "Fact number %d about ropes." % i)
    b.run("save", "n0.x", "Fact number 0 about knots.")
    n = len(b.files())
    wipe(os.path.join(b.folder, ".bimri"))
    r = b.start("d")
    check(
        "a deleted memory folder is said at the next start",
        "has been deleted" in r and "bring-back" in r,
        r,
    )
    r = b.run("bring-back")
    check(
        "and one command puts every note back, history too",
        len(b.files()) == n and "ropes" in b.page(),
        (r, b.files()),
    )
    check("and the memory works again", "Saved as" in b.drop("c", "new.one", "Works again.\n"))
    for i in range(5):
        wipe(b.note("n%d.x" % i))
    r = b.start("e")
    check("notes that vanished are said at the start", "note files are gone" in r, r[:300])
    b.run("bring-back")
    check("and come back", len([f for f in b.files() if re.search(r"/n\d\.x/", f)]) == n, b.files())
    b.run("forget", "n3.x")
    wipe(b.note("n4.x"))
    b.start("f")
    b.run("bring-back")
    f = b.files()
    check(
        "but nothing that was forgotten",
        any("n4.x" in x for x in f)
        and not any("n3.x" in x for x in f)
        and not [h for h in b.holding("number 3") if "claude-config" not in h],
        (f, b.holding("number 3")),
    )
    g = lambda *a: subprocess.run(["git", *a], cwd=b2.folder, capture_output=True, text=True).stdout
    b2 = Computer("folder2")
    g("init", "-q")
    g("config", "user.email", "t@example.test")
    g("config", "user.name", "t")
    for i in range(6):
        b2.run("save", "m%d" % i, "Fact %d." % i)
    g("add", "-A")
    g("commit", "-qm", "x")
    g("checkout", "-q", "-b", "other")
    g("clean", "-fd")
    g("stash", "-u")
    check("git clean and git stash leave it alone", len(b2.files()) == 6, b2.files())
    g("stash", "pop")
    check("and it is never committed", ".bimri" not in g("ls-files"), g("ls-files"))
    x = Computer("outer", project="agency")
    x.run("save", "retainer", "The agency retainer is 2,000.")
    c = os.path.join(x.folder, "clientx")
    os.makedirs(c)
    r = x.run("setup", cwd=c)
    check(
        "setup inside a project points at the memory that is there",
        "has a memory already" in r and not os.path.exists(os.path.join(c, ".bimri")),
        r,
    )
    r = x.run("setup", "--own", cwd=c)
    check("unless it should have its own", "Set up" in r, r)
    x.run("save", "fee", "Client X pays 500.", cwd=c)
    wipe(os.path.join(c, ".bimri"))
    write(os.path.join(c, ".bimri", "in", "fee.md"), "Client X pays 650.\n")
    r = x.hook(
        "wrote",
        {
            "session_id": "k",
            "tool_name": "Write",
            "tool_input": {"file_path": os.path.join(c, ".bimri", "in", "fee.md")},
            "cwd": c,
        },
        project=c,
    )
    check(
        "a client's note never lands in the agency's memory",
        "pays 650" not in x.page() and "pays 650" not in r,
        r,
    )
    y = Computer("two-projects", project="a")
    b_ = os.path.join(y.base, "b")
    os.makedirs(b_)
    y.run("setup", cwd=b_)
    y.start("k")
    r = y.hook(
        "wrote",
        {
            "session_id": "k",
            "tool_name": "Write",
            "tool_input": {"file_path": write(y.waiting("fee.md"), "Client A pays 650.\n")},
            "cwd": b_,
        },
    )
    check(
        "the shell has moved: still filed in the chat's own project",
        "pays 650" in y.page() and "pays 650" not in pages(b_),
        r,
    )
    r = y.hook(
        "wrote",
        {
            "session_id": "k",
            "tool_name": "Write",
            "tool_input": {
                "file_path": write(os.path.join(b_, ".bimri", "in", "note.md"), "Client B pays 900.\n")
            },
        },
    )
    check(
        "left in another project's folder on purpose: filed there, and said",
        "In the memory of b" in r and "pays 900" in pages(b_) and "pays 900" not in y.page(),
        r,
    )
    r = y.run("find", "pays", "--in", b_)
    check("and another project can be searched by name", "pays 900" in r and "pays 650" not in r, r)


def gone_():
    b = Computer("gone")
    b.start("c")
    b.say("c", "The alarm code word is walrus. Forget the alarm code.")
    b.drop("c", "alarm.code", "The alarm word is walrus.\n> The alarm code word is walrus.")
    f = b.files()[0]
    raw = open(os.path.join(b.folder, f), encoding="utf-8").read()
    write(b.waiting(".take-7-alarm.code.md"), "The alarm word is walrus.\n")
    write(os.path.join(b.folder, ".bimri", "page (1).md"), b.page())
    r = b.run("forget", "alarm.code", "Forget the alarm code.", chat="c")
    left = [h for h in b.holding("walrus") if "claude-config" not in h]
    check(
        "forgotten everywhere, waiting copies and page copies too", "Forgotten" in r and not left, (r, left)
    )
    stem, ext = os.path.splitext(os.path.basename(f))
    D = os.path.dirname(os.path.join(b.folder, f))
    for nm in (
        stem + " (1)",
        stem + "-DESKTOP-AB12",
        stem + " (conflicted copy 2026-12-22)",
        stem + ".sync-conflict-20261222-101010-ABCDEFG",
        stem + " 2",
        stem + "-Nina's MacBook",
        stem + "_REMOTE_123",
        stem,
    ):
        write(os.path.join(D, nm + ext), raw)
    os.path.isdir(D + " (1)") or write(os.path.join(D + " (1)", stem + ext), raw)
    b.say("c", "hello again you")
    check(
        "a synced copy stays gone, whatever it is called",
        "walrus" not in b.page() and not [h for h in b.holding("walrus") if "claude-config" not in h],
        b.holding("walrus"),
    )
    # one whose file went away by accident is still in the second copy
    for name, text in (
        ("till.code", "The till code is heron nine."),
        ("till.spare", "A spare till code is heron ten."),
    ):
        b.say("c", text)
        b.drop("c", name, "%s\n> %s" % (text, text))
        wipe(b.note(name))
    b.start("d")
    r = b.run("find", "till code heron nine")
    check(
        "a search says so when only the second copy has it", "bring-back" in r and "forget till.code" in r, r
    )
    r = b.run("forget", "till.code")
    check(
        "it takes the owner's own words, like any other of theirs",
        "Not erased" in r and b.holding("heron nine"),
        r,
    )
    b.say("d", "Forget the till code, please.")
    r = b.run("forget", "till.code", "Forget the till code, please.", chat="d")
    left = [h for h in b.holding("heron nine") if "claude-config" not in h]
    check(
        "and it's forgotten there as well", "Forgotten: 1 version of till.code" in r and not left, (r, left)
    )
    check("one that says the same is named", "till.spare" in r, r)
    lost = glob.glob(os.path.join(b.home, "cache", "*", "missing.json"))[0]
    was = read(lost)
    write(lost, json.dumps([[n, at - 60 * 86400, f] for n, at, f in json.loads(was)]))
    r = b.run("find", "till code heron ten")
    check(
        "after a month it can't be brought back, and nobody says it can",
        "heron ten" in r and "bring-back" not in r,
        r,
    )
    write(lost, was)
    there = b.folder + " renamed"
    os.rename(b.folder, there)
    r = b.run("health", cwd=there)
    check(
        "a folder that got another name still knows what went missing",
        "till.spare" in r and "bring-back" in r,
        r,
    )
    os.rename(there, b.folder)
    b.run("bring-back")
    r = b.run("health")
    check(
        "it doesn't come back, and nobody misses it, while the other does",
        [f for f in b.files() if "till." in f and "spare" not in f] == []
        and "till.spare" in b.page()
        and "gone" not in r,
        (r, b.files()),
    )
    for text in ("The gate shuts at nine.", "The gate shuts at ten.", "The gate shuts at eleven."):
        b.say("c", text)
        b.drop("c", "gate", "%s\n> %s\nreplaces: all" % (text, text))
    first = sorted(os.listdir(b.note("gate")))[0]
    os.remove(b.note("gate", first))
    b.start("e")
    b.say("e", "Forget the earlier versions of the gate.")
    r = b.run("forget", "gate", "Forget the earlier versions of the gate.", "--older", chat="e")
    check(
        "earlier versions go with the one whose file had gone, and the newest stays",
        "2 versions" in r
        and "eleven" in b.page()
        and not [h for h in b.holding("gate shuts at nine") if "claude-config" not in h],
        (r, b.holding("gate shuts at nine")),
    )
    p = b.note("gate", sorted(os.listdir(b.note("gate")))[-1])
    write(p, read(p).replace("The gate shuts at eleven", "The gate shuts at midnight"))
    r = b.run("find", "eleven")
    check(
        "what a note said before somebody changed its file is found too",
        "changed by hand" in r and "at eleven" in r,
        r,
    )
    b2 = Computer("gone2")
    import unicodedata

    nfd = unicodedata.normalize("NFD", "café.code")
    write(
        b2.note(nfd, "01-abcd.md"),
        "---\nsaid: agent\nwhen: 2026-12-01T10:00:00+00:00\n---\nThe account number is QZ7781.\n",
    )
    r = b2.run("forget", "café.code")
    check(
        "a name spelt the way a Mac writes it",
        "Forgotten" in r and not b2.holding("QZ7781"),
        (r, b2.holding("QZ7781")),
    )
    write(b2.note("Pricing", "01-abcd.md"), "Hand made: 40 a day.\n")
    r = b2.run("show", "pricing")
    check("a folder made by hand with a capital", "40 a day" in r, r)
    capitals = os.path.join(b2.folder, ".BIMRI", "IN")
    if os.path.isdir(capitals):  # Windows, and most Macs: the same folder
        b2.start("caps")
        b2.say("caps", "We close at noon on Fridays.")
        r = b2.drop(
            "caps",
            "HOURS.FRIDAY",
            "We close at noon on Fridays.\n> We close at noon on Fridays.\n",
            where=capitals,
        )
        check(
            "a note left in the same folder under capitals is filed at once", "Saved as hours.friday/" in r, r
        )


def changed():
    b = Computer("changed")
    b.start("c")
    b.say("c", "The price stays at 397 until the end of December for everybody.")
    b.drop(
        "c",
        "nova.price",
        "Nova stays at 397.\n> The price stays at 397 until the end of December for everybody.\nuntil: "
        "2099-12-31",
    )
    f = os.path.join(b.folder, b.files()[0])
    t = open(f, encoding="utf-8").read()
    write(f, t.replace("397", "497"))
    b.say("c", "carry on then")
    p = b.page()
    check("a search and replace over the notes shows", "its file was changed later" in p, p)
    r = b.run("show", "nova.price")
    check(
        "and what it said before is kept",
        "Before its file was changed it said" in r and "stays at 397" in r,
        r,
    )
    check(
        "health says it too",
        "nova.price" in b.run("health") and "Changed by hand" in b.run("health"),
        b.run("health"),
    )
    p = b.note("cafe", "01-abcd.md")
    os.makedirs(os.path.dirname(p))
    open(p, "wb").write("The café deposit is £50.".encode("cp1252"))
    b.say("c", "next")
    check("an old Windows file reads right", "The café deposit is £50" in b.page(), b.page())
    for i, w in enumerate(
        ("1969-07-20", "1948-03-12T09:00:00", "0001-01-01T00:00:00", "9999-12-31", "last Tuesday")
    ):
        write(b.note("odd%d" % i, "01-abcd.md"), "---\nsaid: agent\nwhen: %s\n---\nOdd date %d.\n" % (w, i))
    b.say("c", "next again")
    check("no date stops the memory", all("odd%d" % i in b.says() for i in range(5)), b.says().keys())


def another_version():
    """The program has been updated. What went missing before that can still be brought back, and what it knew about a
    note it still knows."""
    b = Computer("another")
    b.start("c")
    says = {
        "box": "The gift box costs 18 pounds.",
        "hours": "We open at eight.",
        "flour": "Hodgson brings the flour.",
        "nuts": "Never put nuts in the brownies.",
    }
    b.say("c", " ".join(says.values()))
    for about, t in says.items():
        b.drop("c", about, "%s\n> %s\n%s" % (t, t, "rule: yes" * (about == "nuts")))
    first = {f: read(os.path.join(b.folder, f)) for f in b.files()}
    of = lambda about: next(f for f in first if "/%s/" % about in f)
    there = lambda about: os.path.join(b.folder, of(about))
    cache = os.path.dirname(b.holding('"files"', os.path.join(b.home, "cache"))[0])
    cache = os.path.join(b.base, cache)

    def updated():
        p = os.path.join(cache, "index.json")
        write(p, json.dumps(dict(json.loads(read(p)), v="6.0.1")))

    write(there("flour"), first[of("flour")].replace("Hodgson", "Hodgsons"))
    wipe(b.note("box"))
    b.run("health")
    wipe(b.note("hours"))
    updated()
    r = b.run("health")
    check("what went missing is still named, seen before the update or not", "box/" in r and "hours/" in r, r)
    b.run("bring-back")
    now = {f: read(os.path.join(b.folder, f)) for f in b.files()}
    check(
        "and comes back word for word",
        set(now) == set(first) and all(now[f] == first[f] for f in first if "/flour/" not in f),
        (sorted(now), sorted(first)),
    )
    r = b.run("show", "flour")
    check("what a changed note said before is still known", "it said: Hodgson brings" in r, r)
    # until 6.1.2, one of theirs that somebody had looked at just after it came was filed again as the agent's
    os.remove(there("nuts"))
    b.memory()[1].save("nuts", says["nuts"])
    check("(an agent's now)", "nuts" not in b.run("rules") and len(b.files()) == len(first), b.run("rules"))
    updated()
    r = b.run("rules")
    check(
        "a rule of theirs that an older version took for the agent's is theirs again",
        "nuts" in r and b.files() == sorted(first) and read(there("nuts")) == first[of("nuts")],
        (r, b.files()),
    )
    check("and nothing is said to be missing", "gone" not in b.run("health"), b.run("health"))
    p = os.path.join(cache, "missing.json")
    os.remove(there("nuts"))
    b.memory()[1].save("nuts", says["nuts"])
    write(p, json.dumps([[n, at - 60 * 86400, f] for n, at, f in json.loads(read(p))]))
    mine = next(b.note("nuts", x) for x in os.listdir(b.note("nuts")))
    then = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=60)
    write(mine, re.sub(r"(?m)^when: .*", "when: " + then.isoformat(), read(mine)))
    b.run("health")
    updated()
    r = b.run("rules")
    check(
        "nor does it matter how much later the update comes",
        "nuts" in r and b.files() == sorted(first),
        (r, b.files()),
    )
    os.remove(there("nuts"))
    b.run("health")
    write(p, json.dumps([[n, at - 600, f] for n, at, f in json.loads(read(p))]))
    b.memory()[1].save("nuts", says["nuts"])
    updated()
    check("one somebody deleted themselves stays away", "nuts" not in b.run("rules"), b.run("rules"))
    write(p, json.dumps([[n, at - 40 * 86400, f] for n, at, f in json.loads(read(p))]))
    updated()
    b.run("health")
    kept = read(os.path.join(cache, "copy.jsonl"))
    check(
        "and after a month its words aren't kept either",
        "nuts/01" in kept and of("nuts").split("notes/")[1] not in kept and "18 pounds" in kept,
        kept,
    )


def order():
    b = Computer("order")
    write(b.note("ring", "01-aaaa.md"), "---\nsaid: agent\nreplaces: 02-bbbb\n---\nRing one.\n")
    write(b.note("ring", "02-bbbb.md"), "---\nsaid: agent\nreplaces: 01-aaaa\n---\nRing two.\n")
    write(b.note("self", "01-aaaa.md"), "---\nsaid: agent\n---\nSelf one.\n")
    write(b.note("self", "02-bbbb.md"), "---\nsaid: agent\nreplaces: 02-bbbb\n---\nSelf two.\n")
    write(b.note("caps", "01-aaaa.md"), "---\nsaid: agent\n---\nCaps one.\n")
    write(b.note("caps", "02-bbbb.md"), "---\nsaid: agent\nreplaces: 01-AAAA.md\n---\nCaps two.\n")
    write(b.note("blank", "01-aaaa.md"), "---\nsaid: agent\n---\nStill good.\n")
    write(b.note("blank", "02-bbbb.md"), "")
    write(b.note("nuls", "01-aaaa.md"), "---\nsaid: agent\n---\nNul good.\n")
    write(b.note("nuls", "02-bbbb.md"), "\0" * 300)
    s = b.says()
    check("two notes that replace each other: the later stands", s.get("ring") == "Ring two.", s)
    check("a note that replaces itself", s.get("self") == "Self two.", s)
    check("capitals and .md after replaces", s.get("caps") == "Caps two.", s)
    check(
        "an empty newest file hides nothing",
        s.get("blank") == "Still good." and s.get("nuls") == "Nul good.",
        s,
    )
    b = Computer("order2")
    [b.run("save", "p.price", "Price is %d." % x) for x in (297, 397)]
    m, _ = b.memory()
    wipe(os.path.join(b.home, "cache"))
    real = m.read_text
    m.read_text = lambda p, most=2000000: None if re.search(r"p\.price[\\/]02-", str(p)) else real(p, most)
    x = m.Memory(b.folder)
    check(
        "the newest note cannot be read: said, instead of the old price",
        "can't be read just now" in m.page_text(x) and "is 297" not in m.page_text(x),
        m.page_text(x),
    )
    m.read_text = real
    check("and right again when it can", "is 397" in m.page_text(m.Memory(b.folder)))
    f = [f for f in b.files() if "/02-" in f][0]
    m.Memory(b.folder)
    os.unlink(os.path.join(b.folder, f))
    m.read_text = lambda p, most=2000000: None if re.search(r"p\.price[\\/]01-", str(p)) else real(p, most)
    m.Memory(b.folder)
    m.read_text = real
    check(
        "a failed read is never remembered",
        "Price is 297." in m.page_text(m.Memory(b.folder)),
        m.page_text(m.Memory(b.folder)),
    )
    b = Computer("order3")
    b.run("save", "p.price", "Price is 297.")
    shutil.copytree(b.note("p.price"), b.note("p.price (1)"))
    b.run("save", "p.price", "Price is 397.")
    check(
        "a copy of a subject's folder doesn't keep the old price alive",
        "is 297" not in b.page() and "is 397" in b.page(),
        b.page(),
    )
    write(
        b.note("t", "01-aaaa.md"),
        "---\nsaid: agent\nwhen: 2026-12-01T10:00:00\nreplaces: nothing\n---\nTwice told.\n",
    )
    write(
        b.note("t", "01-bbbb.md"),
        "---\nsaid: agent\nwhen: 2026-12-01T10:00:01\nreplaces: nothing\n---\nTwice told.\n",
    )
    b.say("c", "so")
    check("the same words filed on two computers show once", b.page().count("Twice told.") == 1, b.page())
    m, _ = b.memory()
    real = os.scandir

    class Bad:
        def __call__(s, p="."):
            if str(p).endswith("p.price"):
                raise PermissionError(13, "no")
            return real(p)

    m.Memory(b.folder)
    m.os.scandir = Bad()
    t = m.page_text(m.Memory(b.folder))
    m.os.scandir = real
    check("one folder that cannot be opened hides nothing", "is 397" in t and "Twice told" in t, t)
    b = Computer("order4")
    b.start("c")
    b.run("save", "a.b", "First thing.")
    m, x = b.memory()
    b.run("save", "c.d", "Second thing, newer.")
    m.write_pages(b.folder, x)
    check("a slow hook never puts an older page back", "Second thing" in b.page(), b.page())


def python_():
    b = Computer("py")
    b.start("c")
    [
        write(os.path.join(b.folder, x + ".py"), 'print("You rolled 4")\nraise SystemExit(5)\n')
        for x in ("random", "json", "datetime", "glob", "bisect", "re", "shutil")
    ]
    s = json.load(open(os.path.join(b.folder, ".claude", "settings.local.json")))
    h = s["hooks"]["UserPromptSubmit"][0]["hooks"][0]
    r = subprocess.run(
        [h["command"]] + h["args"],
        cwd=b.folder,
        input=json.dumps(
            dict(session_id="c", prompt="From now on always say guests, never customers.", cwd=b.folder)
        ),
        capture_output=True,
        text=True,
        env=b.env,
    )
    check(
        "project files named like Python's own are never run",
        r.returncode == 0 and "rolled" not in r.stdout and "isn't saved yet" in r.stdout,
        (r.returncode, r.stdout[:200], r.stderr[-300:]),
    )
    eng = os.path.join(b.home, "bimri.py")
    src = open(eng, encoding="utf-8").read()
    write(eng, src[: len(src) // 2])
    r = subprocess.run(
        [h["command"]] + h["args"], cwd=b.folder, input="{}", capture_output=True, text=True, env=b.env
    )
    check(
        "a damaged engine says one plain sentence",
        r.returncode == 0 and "damaged" in r.stdout,
        (r.returncode, r.stdout, r.stderr[-200:]),
    )
    os.unlink(eng)
    r = subprocess.run(
        [h["command"]] + h["args"], cwd=b.folder, input="{}", capture_output=True, text=True, env=b.env
    )
    check(
        "and a missing one nothing at all",
        r.returncode == 0 and not r.stdout and not r.stderr,
        (r.returncode, r.stdout, r.stderr[-200:]),
    )
    write(eng, src)
    p = os.path.join(b.folder, ".claude", "settings.local.json")
    t = open(p, encoding="utf-8").read()
    gone = "C:/gone/pythonw.exe" if WINDOWS else "/gone/bin/python3"
    write(p, t.replace(json.dumps(h["command"])[1:-1], gone))
    r = b.run("find", "anything")
    check(
        "hooks that point at a Python that has gone are put right by the next command",
        "work again" in r and gone not in open(p, encoding="utf-8").read(),
        r,
    )
    v = os.path.join(b.base, "venv")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", v], capture_output=True)
    q = Computer("py2", setup=False)
    r = subprocess.run(
        [
            os.path.join(v, *(("Scripts", "python.exe") if WINDOWS else ("bin", "python"))),
            "-I",
            ENGINE,
            "setup",
        ],
        cwd=q.folder,
        capture_output=True,
        text=True,
        env=q.env,
    )
    h = json.load(open(os.path.join(q.folder, ".claude", "settings.local.json")))["hooks"][
        "UserPromptSubmit"
    ][0]["hooks"][0]["command"]
    check("set up from a .venv, it uses the Python underneath", "venv" not in h and os.path.isfile(h), h)


def owners():
    b = Computer("own", setup=False)
    c = os.path.join(b.folder, "CLAUDE.md")
    write(c, "# Mine\n\nBe brief.\n")
    b.run("setup", program=ENGINE)
    t = open(c, encoding="utf-8").read()
    write(c, t.replace("<!-- bimri end -->", "") + "\nMy later rule: call me Mira.\n")
    b.run("setup", program=ENGINE)
    b.run("setup", program=ENGINE)
    t = open(c, encoding="utf-8").read()
    check(
        "half a block lost, set up twice: their later lines stay",
        "call me Mira" in t
        and "Be brief" in t
        and t.count("@.bimri/page.md") == 1
        and t.count("bimri start") == 1,
        t,
    )
    a = os.path.join(b.folder, "AGENTS.md")
    was = open(a, encoding="utf-8").read()
    write(
        a,
        was.replace("Read both before starting a task if they aren't", "Look at them first when they aren't"),
    )
    b.run("setup", program=ENGINE)
    check(
        "a line as an earlier version put it is replaced, not doubled",
        open(a, encoding="utf-8").read() == was,
    )
    with Closed(c):
        r = b.run("setup", program=ENGINE)
    check(
        "a file that can't be read is never taken for an empty one",
        "can't be read just now" in r and "call me Mira" in open(c, encoding="utf-8").read(),
        r,
    )
    b = Computer("own2", setup=False)
    c = os.path.join(b.folder, "CLAUDE.md")
    a = os.path.join(b.folder, "AGENTS.md")
    write(a, "# One file\n")
    os.link(a, c)
    b.run("setup", program=ENGINE)
    t = open(c, encoding="utf-8").read()
    check(
        "one file under two names stays one file",
        os.path.samefile(a, c) and "@.bimri/page.md" in t and "Read both before" in t and "# One file" in t,
        t,
    )
    r = b.run("setup", "--undo")
    check(
        "and undo leaves it so",
        os.path.samefile(a, c) and open(a, encoding="utf-8").read().strip() == "# One file",
        (r, open(a, encoding="utf-8").read()),
    )
    b = Computer("own3", setup=False)
    c = os.path.join(b.folder, "CLAUDE.md")
    write(c, "# Locked\n")
    os.chmod(c, 0o444)
    r = b.run("setup", program=ENGINE)
    os.chmod(c, 0o666)
    check(
        "what could not be changed is said",
        "NOT CHANGED" in r or "@.bimri" in open(c, encoding="utf-8").read(),
        r,
    )
    b = Computer("own4", setup=False)
    os.makedirs(os.path.join(b.folder, ".bimri", "revisions"))
    r = b.run("setup", program=ENGINE)
    check(
        "setup on a version 5 folder points at move-in",
        "move-in" in r and not os.path.exists(os.path.join(b.folder, "CLAUDE.md")),
        r,
    )
    b = Computer("own5")
    b.run("save", "a", "One.")
    os.makedirs(os.path.join(b.folder, ".bimri", "revisions"))
    os.makedirs(os.path.join(b.folder, ".bimri", "notes-NINA-LAPTOP"))
    write(os.path.join(b.folder, ".bimri", "notes-NINA-LAPTOP", "x.md"), "Only copy.")
    b.run("drop-old")
    check(
        "clearing version 5 away takes only version 5's own files",
        os.path.exists(os.path.join(b.folder, ".bimri", "notes-NINA-LAPTOP", "x.md"))
        and not os.path.exists(os.path.join(b.folder, ".bimri", "revisions")),
    )
    b = Computer("own6")
    b.start("c")
    b.run("save", "a", "One.")
    p = os.path.join(b.folder, ".bimri", "page.md")
    write(p, "Call Ben on Friday.\n" + open(p, encoding="utf-8").read())
    with Closed(p):
        b.run("save", "c", "Two.")
    b.say("c", "hello")
    check(
        "a line typed on the page while it was held open is kept",
        "Call Ben on Friday" in b.page() and "Call Ben on Friday" in " ".join(b.says().values()),
        b.page(),
    )


def chat():
    b = Computer("chat")
    b.start("c")
    [
        b.run("save", "fill.n%d" % i, "Filler fact number %d about garden %s and shed %s." % (i, w, w[::-1]))
        for i, w in enumerate("oak ash elm fir yew bay box fig ivy sloe rose lily".split())
    ]
    b.run("save", "hilton.deposit", "The Hilton deposit is due on 15 January 2027.")
    m, x = b.memory()
    m.remember_given(x, "c", [], page=[])
    q = "when is the Hilton deposit due in January"
    r1 = b.say("c", q)
    r2 = b.say("c", q + " then")
    check(
        "a note arrives once",
        "Hilton deposit is due" in r1 and "Hilton deposit is due" not in r2,
        (r1, r2),
    )
    m.remember_given(
        x, "c", [{"id": i} for i in list(b.live())[:12]] + [{"id": "zz/%02d-aaaa" % i} for i in range(30)]
    )
    b.start("c", source="compact")
    m.remember_given(x, "c", [], page=[])
    st = m.chat_state("c")
    st["given"] = [g for g in st["given"] if "hilton" not in g]
    m.write_over(m.chat_file("c"), json.dumps(st))
    r = b.say("c", "remind me again, when is that Hilton deposit due")
    check("and again after the chat was squeezed", "Hilton deposit is due" in r, r)
    b.start("h")
    m.remember_given(x, "h", [], page=[])
    b.run("find", "Hilton deposit", chat="h")
    r = b.say("h", q)
    check("a helper's search doesn't hide it from the chat", "Hilton deposit is due" in r, r)
    P = []
    for i in range(12):
        c = "race%d" % i
        P += [
            (
                c,
                subprocess.Popen(
                    [sys.executable, "-I", os.path.join(b.home, "bimri.py"), "hook", k],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    env=dict(b.env, CLAUDE_PROJECT_DIR=b.folder),
                ),
                v,
            )
            for k, v in (
                ("start", dict(session_id=c, source="startup", cwd=b.folder)),
                (
                    "message",
                    dict(session_id=c, prompt="Always bring %d flowers on opening days." % i, cwd=b.folder),
                ),
            )
        ]
        for _, p, v in P[-2:]:
            p.communicate(json.dumps(v))
    check(
        "what was typed in the first instant of a chat is always remembered",
        all(
            m.find_typed(x, "Always bring %d flowers on opening days." % i, "race%d" % i)[0] is True
            for i in range(12)
        ),
    )
    paste = " ".join("zq%sxv" % m.random_letters(5) for _ in range(1600))
    s, quick = b.quick(10, lambda: b.say("c", paste))
    check("a long paste of unknown words is quick (%.1f s)" % s, quick)


GROUPS = [late, names, taken, folder, gone_, changed, another_version, order, python_, owners, chat]

if __name__ == "__main__":
    main(GROUPS)
