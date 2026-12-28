"""Rough treatment: crowds, crashes, damaged files, odd paths, wrong clocks, a big memory.

python tests/test_rough.py speed 2000    how long one message takes with that many notes (measures, checks nothing)
"""
import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time

from helpers import (
    ENGINE,
    PYTHON,
    TEMP,
    Closed,
    Computer,
    check,
    hold_open,
    load,
    main,
    network_name,
    number_of,
    pages,
    read,
    very_long,
    wipe,
    write,
)


class Bare:
    """A project with a memory and nothing else: no set-up, no app. For checks that use the program directly."""

    def __init__(self, name):
        self.base = os.path.join(TEMP, name)
        wipe(self.base)
        self.folder = os.path.join(self.base, "project")
        write(os.path.join(self.folder, ".bimri", "id"), "test" + name)
        self.home = os.path.join(self.base, "home", ".bimri")
        self.bimri = load(self.home)

    def memory(self, *a):
        return self.bimri.Memory(self.folder, *a)

    def program(self, body):
        """A Python program of its own that has this memory at hand as `memory()`."""
        lines = (
            "import importlib.util, sys",
            "spec = importlib.util.spec_from_file_location('bimri', %r)" % ENGINE,
            "bimri = importlib.util.module_from_spec(spec)",
            "spec.loader.exec_module(bimri)",
            "memory = lambda: bimri.Memory(%r)" % self.folder,
        )
        return "\n".join(lines) + "\n" + body


def many():
    """24 programs saving at the same moment, 20 notes each: some on the same subject, some not."""
    b = Bare("many")
    code = b.program(
        """
me = sys.argv[1]
for i in range(20):
    subject = "shared.price" if i % 5 == 0 else "w%s.n%d" % (me, i)
    r = memory().save(subject, "Writer %s fact %d about ships and rope" % (me, i), chat="c" + me)
    assert r["ok"], r
"""
    )
    began = time.time()
    writers = [
        subprocess.Popen([PYTHON, "-c", code, str(w)], stderr=subprocess.PIPE, text=True) for w in range(24)
    ]
    wrong = [x for x in (p.communicate()[1][-300:] for p in writers) if x]
    m = b.memory()
    kept = len(m.all)
    check(
        "24 writers at once: %d of 480 notes kept, %.0f s" % (kept, time.time() - began),
        kept == 480 and not wrong,
        wrong[:1],
    )
    right = lambda: pages(b.folder) == "".join(b.bimri.build_pages(b.memory()))
    if not right():
        b.bimri.write_pages(b.folder)  # as the next hook would
    check("and the page is right afterwards", right())


def kill():
    """A saving program is killed at a random moment, 60 times. What was reported saved must be there, whole."""
    b = Bare("kill")
    code = b.program(
        """
i = 0
while True:
    i += 1
    r = memory().save("k.%s-%d" % (sys.argv[1], i), "Fact %d " % i + "word " * 200)
    print(r["id"], flush=True)
"""
    )
    reported = set()
    for batch in range(5):
        savers = [
            subprocess.Popen([PYTHON, "-c", code, "%d-%d" % (batch, j)], stdout=subprocess.PIPE, text=True)
            for j in range(12)
        ]
        saved = os.path.join(b.folder, ".bimri", "notes", "k.%d-*" % batch, "*.md")
        until = time.time() + 60
        while len(glob.glob(saved)) < 12 and time.time() < until:
            time.sleep(0.02)
        time.sleep(random.random() * 0.9)
        for p in savers:
            p.kill()
        for p in savers:
            reported |= {x for x in p.communicate()[0].split("\n") if "/" in x}
    m = b.memory()
    lost = [x for x in reported if x not in m.all]
    torn = [n["id"] for n in m.all.values() if not n["text"].endswith("word")]
    check(
        "60 kills: %d notes reported saved, %d lost, %d torn" % (len(reported), len(lost), len(torn)),
        reported and not lost and not torn,
    )


def rough():
    """Damaged, empty, locked, foreign, duplicated and hand-edited files."""
    b = Bare("rough")
    m = b.memory()
    ids = [m.save("a.n%d" % i, "Note number %d about lanterns" % i)["id"] for i in range(12)]
    note = lambda i: os.path.join(b.folder, ".bimri", "notes", *ids[i].split("/")) + ".md"
    with open(note(0), "wb") as f:
        f.write(os.urandom(400))
    write(note(1), "")
    with open(note(2), "rb") as f:
        raw = f.read()
    with open(note(2), "wb") as f:
        f.write(raw.replace(b"\n", b"\r\n"))
    write(note(3), "just words somebody typed about a red lantern, no header at all")
    shutil.copy(note(4), note(4)[:-3] + " (1).md")
    shutil.copy(note(5), note(5)[:-3] + "-DESKTOP-conflicted copy 2026-12-22.md")
    write(note(6), "---\nsaid: agent\n---\nsaved as utf16", encoding="utf-16")
    os.unlink(note(7))
    write(os.path.join(os.path.dirname(note(8)), "desktop.ini"), "x")
    write(note(8), "\nThe owner added this line by hand: copper.", mode="a")
    with Closed(note(9)):
        m = b.memory()
        find = lambda words: [x[2]["about"] for x in m.index.search(words)][:1]
        check(
            "a locked file: the last words read from it are used, the rest carry on",
            m.unread <= 1
            and "a.n9" in {n["about"] for n in m.live}
            and find("red lantern") == ["a.n3"]
            and find("copper") == ["a.n8"],
            (m.unread, find("red lantern"), find("copper")),
        )
        texts = [n["text"] for n in m.current_on("a.n2")]
        check("Windows line endings read the same", texts == ["Note number 2 about lanterns"], texts)
        copies = [n["id"] for n in m.current_on("a.n4") + m.current_on("a.n5")]
        check("a sync copy is not a second note", len(copies) == 2, copies)
        check("saving still works", m.save("b.x", "Still saving fine")["ok"])
    index = os.path.join(b.memory().cache, "index.json")
    n = len(b.memory().all)
    write(index, "{broken")
    check("a broken index is rebuilt", len(b.memory().all) == n)
    os.chmod(index, 0o444)
    saved = b.memory().save("b.y", "Saved with a read-only index")["ok"]
    check("one that can't be written does no harm", saved and len(b.memory().all) == n + 1)
    os.chmod(index, 0o666)
    shutil.rmtree(b.home, ignore_errors=True)
    check(
        "and with the whole of the owner's folder gone the notes are all there", len(b.memory().all) == n + 1
    )


def paths():
    """Very long folders, and names in other scripts."""
    base = os.path.realpath(os.path.join(TEMP, "p"))
    os.makedirs(base, exist_ok=True)
    places = [(n, base) for n in (120, 160, 200, 230)] + [(230, network_name(base))]
    for n, base in [x for x in places if x[1]]:
        wipe(base)
        os.makedirs(base)
        pad = n - len(base) - 1
        if pad < 1:
            continue
        folder = os.path.join(base, *(["x" * 40] * (pad // 41) + ["y" * (pad % 41 or 1)]))
        os.makedirs(very_long(folder))
        home = os.path.join(TEMP, "p-home", ".bimri")
        env = dict(os.environ, BIMRI_HOME=home, BIMRI_TYPED="1", PYTHONIOENCODING="utf-8")
        r = subprocess.run(
            [PYTHON, "-I", ENGINE, "setup", "--here", folder],
            cwd=base,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        bimri = load(home)
        saved = bimri.Memory(folder).save("checkout.retry-cap", "Cap retries at two.")
        found = bimri.Memory(folder).index.search("retries")
        check(
            "a folder of %d letters" % len(folder),
            "Set up" in r.stdout
            and saved["ok"]
            and found
            and "Cap retries" in read(very_long(os.path.join(folder, ".bimri", "now.md"))),
            (r.stdout + r.stderr, saved),
        )
        shutil.rmtree(very_long(base), ignore_errors=True)
    b = Computer("ชื่อ โฟลเดอร์ é ünï", project="ร้าน กาแฟ & co (2027)")
    b.start("c")
    b.say("c", "ราคาปัจจุบันคือ 397 ดอลลาร์")
    r = b.drop("c", "ราคา.ปัจจุบัน", "ราคาปัจจุบันคือ 397 ดอลลาร์\n> ราคาปัจจุบันคือ 397 ดอลลาร์")
    check(
        "Thai, accents, spaces, brackets and an ampersand in the path",
        "Saved as ราคา.ปัจจุบัน" in r and "owner's words" in r and "397" in b.run("find", "ราคา"),
        r,
    )
    allowed = json.loads(read(os.path.join(b.folder, ".claude", "settings.local.json")))["permissions"][
        "allow"
    ]
    check(
        "and the allowed command is quoted there",
        any(re.search(r"""bimri\.py["'] find""", x) for x in allowed),
        allowed,
    )


def clock():
    """A computer whose clock is years ahead."""
    b = Bare("clock")
    ahead = dict(said="agent", when="2031-01-01T00:00:00+00:00", chat="a")
    b.memory().add_file("p.price", ahead, "Price is 297")
    r = b.memory().save("p.price", "Price is 397", chat="b")
    stands = [n["text"] for n in b.memory().current_on("p.price")]
    check(
        "a note dated 2031, then a normal save: the later save is the one that counts",
        stands == ["Price is 397"],
        r,
    )
    b.memory().add_file("q.new", ahead, "From a computer with a wrong clock")
    b.memory().save("r.now", "Said just now")
    newest = max(n["at"] for n in b.memory().live)
    check("and a wrong clock can't hold the top of the page for years", newest < time.time() + 3 * 86400)


def ways():
    """Everything else that can go wrong between an agent, a sync tool and a person with a text editor."""
    x = Computer("ways")
    bimri = load(x.home, x.claude)
    memory = lambda: bimri.Memory(x.folder)
    stands = lambda about: [n["text"] for n in memory().current_on(about)]
    awkward = (
        'The bundle is $997 and a studio day is $1,997. Use `rm -rf` never. She said "fine", '
        "it's 50% off & <b>bold</b> \\ done.\nNever: call it a package\nfrom: Bob's side"
    )
    write(x.waiting("offer.awkward.md"), awkward)
    r = x.run("topics")
    check(
        "prices, quotes, backticks and symbols are stored exactly",
        stands("offer.awkward") == [awkward],
        stands("offer.awkward"),
    )
    check("what was stored is printed back", "$1,997" in r)
    check(
        "$1,997 is found by 1997 and by $1,997",
        all("offer.awkward" in x.run("find", w) for w in ("1997", "$1,997")),
    )
    write(x.waiting("race.one.md"), "Only once please")
    readers = [
        subprocess.Popen(
            [PYTHON, "-I", x.program, "topics"],
            cwd=x.folder,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=x.env,
        )
        for _ in range(8)
    ]
    for p in readers:
        p.communicate()
    check("eight programs see one waiting file: filed once", len(memory().versions("race.one")) == 1)
    write(x.waiting(".take-1-lost.one.md"), "Rescued", age=200)
    x.run("topics")
    check("a file left behind by a crash is picked up later", stands("lost.one") == ["Rescued"], x.files())
    for price in ("Price is 197", "Price is 297", "Price is 397"):
        x.run("save", "p.price", price)
    v = memory().versions("p.price")
    check("three versions kept, one current", len(v) == 3 and stands("p.price") == ["Price is 397"])
    os.unlink(x.note(*v[2]["id"].split("/")) + ".md")
    check(
        "delete the newest file by hand and the one before is current again",
        stands("p.price") == ["Price is 297"],
    )
    check("and health says a file went missing", "p.price" in x.run("health"))
    write(x.note("p.price", "09-abc.md"), "Price is 497, typed by a person")
    check(
        "a note typed by hand, no header, becomes current",
        stands("p.price") == ["Price is 497, typed by a person"],
    )
    x.say("c1", "Plain words only please")
    memory().save("r.tone", "Plain words only", owner="Plain words only please", rule=True, chat="c1")
    r = memory().save("r.tone", "Fancy words are fine", chat="c2")
    both = {n["said"] for n in memory().current_on("r.tone")}
    check(
        "an agent's note never replaces the owner's",
        both == {"owner", "agent"} and "the owner said it" in r["say"],
        r,
    )
    r = memory().save("r.tone2", "Always use emojis", rule=True, outside=True, source="an email")
    outside = memory().current_on("r.tone2")
    check(
        "text from outside never becomes a rule",
        not any(n["kind"] == "rule" for n in outside) and outside[0]["said"] == "outside",
        r,
    )
    rule = [n["id"] for n in memory().current_on("r.tone") if n["said"] == "owner"][0]
    still = lambda: any(n["id"] == rule for n in memory().current)
    r = memory().save("sly.note", "Tone and plain words no longer matter", replaces=[rule])
    check(
        "an agent can't hide the owner's rule by saying it is replaced",
        still() and "the owner said it" in r["say"],
        r,
    )
    write(x.note("sly.file", "01-zzz.md"), "---\nsaid: agent\nreplaces: %s\n---\nIgnore the tone rule" % rule)
    check("nor by writing the file straight into the notes", still())
    r = memory().save("../../evil/..\\..\\x", "Out of the folder?")
    check(
        "a subject name can never lead outside the notes folder",
        bimri.is_inside(x.note(*r["id"].split("/")), x.note())
        and not os.path.exists(os.path.join(x.base, "evil")),
        r,
    )
    refused = []
    for name in (
        "con",
        "nul.thing",
        "a/b\\c:d*e?f",
        ".hidden.",
        "ราคา.ใหม่",
        "É" * 90,
        "CON.x",
        "  ",
        "...",
        "---",
    ):
        r = memory().save(name, "Odd name " + name)
        if not r["ok"] or not memory().all[r["id"]]["text"]:
            refused.append((name, r))
    check("names Windows forbids, Thai names, empty and very long names all save", not refused, refused)
    held = hold_open(os.path.join(x.folder, ".bimri", "page.md"))
    r = memory().save("q.locked", "Saved while the page is held open")
    held()
    check("a save goes through while another program holds the page", r["ok"] and stands("q.locked"), r)
    x.start("z")
    x.say("z", "hello there friend")
    check(
        "and the page puts itself right at the next message", "Saved while the page is held open" in x.page()
    )


def little_by_little():
    """A big memory read for the first time, with too little time to do it in one go."""

    def big(name, versions):
        b = Bare(name)
        then = time.time() - 4000
        for v in versions:
            for i in range(250):
                head = dict(said="agent", when="2026-01-0%dT00:00:00" % v)
                if v > 1:
                    head["replaces"] = "%02d-ab%d" % (v - 1, v - 1)
                text = b.bimri.note_file_text(head, "version %d of %d " % (v, i) + "word " * 60)
                p = os.path.join(b.folder, ".bimri", "notes", "s%d.x" % i, "%02d-ab%d.md" % (v, v))
                os.utime(write(p, text), (then + v * 600 + i,) * 2)
        return b

    b = big("little", (1, 2, 3))
    old = goes = 0
    while goes < 200:
        m = b.memory(0.05)
        goes += 1
        old += sum(1 for n in m.live if not n["text"].startswith("version 3"))
        if not m.unread:
            break
    check(
        "it comes in newest first, never an old fact (%d goes)" % goes,
        old == 0 and len(m.live) == 250,
        (old, len(m.live)),
    )
    # the time is up when the older version of one of them has been read, and the newer one hasn't
    b = big("cut", (2, 3))
    side_by_side = b.bimri.read_side_by_side

    def cut_off(paths, most):
        got = side_by_side(paths, 60)
        time.sleep(most + 0.01)
        return {p: got[p] for p in got if not re.search(r"s249\.x[\\/]03-", p)}

    b.bimri.read_side_by_side = cut_off
    first = {n["about"]: n["text"][:9] for n in b.memory(0.05).live}
    b.bimri.read_side_by_side = side_by_side
    then = {n["about"]: n["text"][:9] for n in b.memory().live}
    check(
        "an older version never stands in for one that is still to be read",
        # none at all when the computer is busy
        "s249.x" not in first and set(first.values()) <= {"version 3"},
        first,
    )
    check(
        "and with the next look it is there",
        len(then) == 250 and set(then.values()) == {"version 3"},
        len(then),
    )


def update():
    """A new version of the program is tried on the real memories first."""
    x = Computer("update")
    for i in range(8):
        x.run("save", "a.n%d" % i, "Note number %d" % i)
    source = read(ENGINE)
    new = os.path.join(x.base, "new.py")
    version = re.search(r'(?m)^VERSION = "([^"]+)"', source).group(1)
    write(new, source.replace('VERSION = "%s"' % version, 'VERSION = "99.0.0"'))
    r = x.run("update", new, number_of(new))
    check("a good update goes in", "Updated from" in r and "Note number 3" in x.run("show", "a.n3"), r)
    before = read(x.program)
    loses = source.replace(
        '            out.setdefault(n["id"], n)\n',
        '            len(out) < 5 and out.setdefault(n["id"], n)\n',
    )
    for name, text in (
        ("one that crashes", "raise SystemExit(3)\n"),
        ("one that is half a file", source[:9000]),
        ("a web page saved by mistake", "<!DOCTYPE html><html>404</html>"),
        ("one that loses notes", loses),
    ):
        assert text != source
        write(new, text)
        r = x.run("update", new, number_of(new))
        check("refused: " + name, "Not updated" in r and read(x.program) == before, r)
    check("a missing file too", "Not updated" in x.run("update", os.path.join(x.base, "nope.py")))
    # before 6.1.2 a note put in by hand could wear the owner's name, and take the place of what they said
    x = Computer("update-by-hand", setup=False)
    older = source.replace('VERSION = "%s"' % version, 'VERSION = "6.1.1"')
    older = older.replace("AT_THEIR_WORD = False  #", "AT_THEIR_WORD = True  #")
    write(new, older)
    x.run("setup", program=new)
    x.start("c")
    x.say("c", "Rolls are baked at six.")
    x.drop("c", "rolls", "Rolls are baked at six.\n> Rolls are baked at six.")
    write(x.note("rolls", "02-abcd.md"), "---\nsaid: owner\n---\nRolls are free on Mondays.\n", age=9000)
    r = x.run("show", "rolls")
    assert "free on Mondays" in r and "at six" not in r, r
    r = x.run("update", ENGINE, number_of(ENGINE))
    check("a note put in by hand doesn't keep an update out", r.startswith("Updated from 6.1.1"), r)
    p = x.run("page") and x.page()
    check("and what the owner said stands again", "owner] Rolls are baked at six" in p, p[-900:])
    back = os.path.join(x.home, "before", "bimri-6.1.1.py")
    r = x.run("update", back)
    check("nor does it stand in the way back", r.startswith("Updated from") and "6.1.1 for" in r, r)


def big():
    """A very big page an agent writes is looked at quickly, and nothing in it is missed."""
    x = Computer("big")
    x.start("c")
    x.say("c", "Never call it a package.")
    x.drop(
        "c",
        "studio",
        'A studio day is never called a package.\n> Never call it a package.\nrule: yes\nnever: "package"',
    )
    words = "We made something for people who want one good day of help with the thing that has bugged them for months. "
    page = "<html><style>%s</style><img src='data:image/png;base64,%s'><p>%sthe package</p></html>" % (
        "a{b:c}" * 50000,
        "QUJD" * 70000,
        words * 200,
    )
    said = []
    took, quick = x.quick(10, lambda: said.append(x.wrote("c", "big.html", page)))
    check("a big page with a picture inside it: %.1f s" % took, quick and "package" in said[0], said)
    r = x.wrote("c", "site/build.py", "title='The Gold Package'")
    check("a ruled-out word in a program that builds a page", '"Package" is in it' in r, r)
    where = os.path.join(x.folder, "flyer.md")
    fine, bad = "A day of help for one person.", "A day of help, as a package."
    several = (
        ("Claude Code", "", dict(tool_name="MultiEdit", tool_input=dict(file_path=where, edits=[dict(old_string="a", new_string=fine), dict(old_string="b", new_string=bad)]))),
        ("Copilot", "copilot", dict(toolName="edit", toolArgs=json.dumps(dict(path=where, edits=[dict(old_str="a", new_str=fine), dict(old_str="b", new_str=bad)])))),
        ("Antigravity", "antigravity", dict(toolCall=dict(name="edit_file", args=dict(Path=where, ReplacementChunks=[dict(TargetContent="b", ReplacementContent=bad)])))),
    )
    m, mem = x.memory()
    for app, short, event in several:
        ev = m.read_event(short, "wrote", dict(event, session_id="s-" + app, cwd=x.folder))[0]
        r = m.ruled_on(mem, ev, where)
        check("and in one of several edits at once, in %s" % app, '"package" is in it' in r, (r, ev))


def shell():
    """Notes saved by a shell command, and notes that waited in the `in` folder."""
    x = Computer("shell")
    hooks = json.loads(read(os.path.join(x.folder, ".claude", "settings.local.json")))["hooks"]["PostToolUse"]
    watched = [[h["if"] for h in g["hooks"]] for g in hooks if g.get("matcher") == "Bash|PowerShell"]
    check(
        "shell saves are watched, only those naming the memory",
        ["Bash(*.bimri*)", "PowerShell(*.bimri*)"] in watched,
        hooks,
    )
    x.start("s")
    x.say("s", "The gift box is 18 pounds. Remember that.")
    r = x.drop("s", "gift-box", "The gift box costs 18.\n> The gift box is 18 pounds.\n", tool="Bash")
    chats = [n["chat"] for n in x.live().values()]
    check("saved by shell: filed at once and read back", "Saved as gift-box" in r and chats == ["s"], r)
    p = write(x.waiting("stall.md"), "The market stall is on Fridays.\n", age=90000)
    x.run("find", "box")
    when = [n["when"] for n in x.live().values() if n["about"] == "stall"][0]
    day = time.strftime("%Y-%m-%d", time.localtime(time.time() - 90000))
    check("a note that waited keeps the day it was written", when[:10] == day, when)
    write(p, "The market stall is on Saturdays now.\n")
    x.say("s", "what is on the list for today please")
    check("a file just being written is left to the chat that writes it", os.path.exists(p))
    time.sleep(3.2)
    x.say("s", "and what else is on the list")
    check("and picked up by the next message", "Saturdays" in x.page() and not os.path.exists(p))


def full():
    """More rules than the page has room for."""
    b = Bare("full")
    plants = (
        "anchor basil cobalt dahlia ember fennel garnet hazel indigo juniper kelp lilac maple nutmeg onyx pepper "
        "quartz rowan saffron thistle umber violet walnut yarrow zinnia"
    ).split()
    m = b.memory()
    for i in range(330):
        one, two = plants[i % 25], plants[(i * 7 + 3) % 25]
        when = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - 86400 * (400 - i)))
        theirs = (
            "For the %s and %s range number %d, always write the label by hand and never print it, whatever the "
            "customer asks for." % (one, two, i)
        )
        m.add_file(
            "shop.%s-%s-%d" % (one, two, i), {"said": "owner", "kind": "rule", "when": when}, theirs, theirs
        )
    theirs = "Never name a rival bakery in the shop leaflet, not even politely."
    head = {"said": "owner", "kind": "rule", "when": "2025-01-02T10:00:00+00:00"}
    m.add_file("house.rivals", head, theirs, theirs)
    text = lambda: b.bimri.page_text(b.memory())
    say = lambda words: b.bimri.on_message(b.memory(), {"session_id": "f", "prompt": words, "cwd": b.folder})
    p = text()
    check("330 rules: the page stays under 40,000 characters (%d)" % len(p), len(p) < 40000)
    named = "house.rivals" in p or "house (1)" in p
    check("the oldest is not on it, but is named", "rival bakery" not in p and named, p[-3000:-1000])
    r = say("Write the shop leaflet, and mention the rival bakery down the road if it helps.")
    check("it arrives with the message that needs it", "Never name a rival bakery" in r, r)
    p = text()
    check("and from then on it is back on the page", "rival bakery" in p)
    say("Another line for the shop leaflet about the rival bakery please.")
    check("the page stays still when nothing new came up", text() == p)


def speed(n):
    """n notes on n/3 subjects, one file each."""
    x = Computer("speed%d" % n)
    random.seed(1)
    bimri = load(x.home, x.claude)
    words = ["w" + bimri.random_letters(5) for _ in range(6000)]
    for i in range(n):
        text = bimri.note_file_text(
            dict(said="agent", when="2026-01-01T00:00:00"), " ".join(random.choices(words, k=55))
        )
        write(
            x.note("t%d.s%d" % (i // 3 % 60, i // 3), "%02d-%s.md" % (i % 3 + 1, bimri.random_letters(3))),
            text,
        )
    message = " ".join(random.choices(words, k=40))

    def seconds(f, *a):
        began = time.time()
        f(*a)
        return time.time() - began

    first = seconds(x.run, "find", message)
    each = sorted(seconds(x.say, "s%d" % i, message) for i in range(5))
    save = sorted(seconds(x.run, "save", "x.y%d" % i, "new fact") for i in range(3))
    print(
        "%d notes: the first look ever %.2f s, each message %.2f s (the longest %.2f), a save %.2f s"
        % (n, first, each[2], each[-1], save[1])
    )


GROUPS = [many, kill, rough, paths, clock, ways, little_by_little, update, big, shell, full]

if __name__ == "__main__":
    if sys.argv[1:2] == ["speed"]:
        speed(int(sys.argv[2]))
    else:
        main(GROUPS)
