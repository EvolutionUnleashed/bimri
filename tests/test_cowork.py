"""Claude in Cowork: the memory as tools, the one file that brings them, and the program at work inside Cowork's own
machine, where nothing may be deleted."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from unittest.mock import patch

from helpers import ENGINE, PYTHON, Computer, check, main, number_of, pages, read, seed, write
from test_patterns import DAY, NEW_ONE, PLAIN, SAME, lines_of, patterns_on_it, quotes, state_of

LINUX = sys.platform.startswith("linux")  # what Cowork's own machine always is, on a Mac and on Windows too


class Tools:
    """Claude's own app, as far as the memory can tell: it starts the server and sends it a line for each thing."""

    def __init__(self, computer, *folders, program=ENGINE, line=None, stamp="", app=""):
        self.computer = computer
        self.line = line or [PYTHON, "-I", program, "serve", *folders]
        self.stamp = stamp
        self.app = app  # what it calls itself
        self.count = 0

    def ask(self, *messages):
        """What comes back for some messages, in the order it came."""
        raw = "".join(
            (m if isinstance(m, str) else json.dumps(m, ensure_ascii=False)) + "\n" for m in messages
        )
        r = subprocess.run(
            self.line,
            input=raw.encode("utf-8"),
            capture_output=True,
            env=self.computer.env,
            cwd=self.computer.base,
        )
        self.code, self.err = r.returncode, r.stderr.decode("utf-8", "replace")
        return [json.loads(x) for x in r.stdout.decode("utf-8").splitlines()]

    def request(self, method, **asks):
        self.count += 1
        meta = {"protocolVersion": self.stamp, "clientInfo": self.app and {"name": self.app}}
        if any(meta.values()):
            asks["_meta"] = {"io.modelcontextprotocol/" + k: v for k, v in meta.items() if v}
        return {"jsonrpc": "2.0", "id": self.count, "method": method, "params": asks}

    def use(self, name, **given):
        """One tool, and the text it gives back. Whether it went well is in `well`."""
        answer = self.ask(self.request("tools/call", name=name, arguments=given))[0]
        self.well = not answer["result"]["isError"]
        return answer["result"]["content"][0]["text"]


def speaking():
    """Both ways an app can speak to it, the older and the newest, and what it does with anything else."""
    b = Computer("speaking")
    t = Tools(b)
    hello = t.request("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "app"})
    ready = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    got = t.ask(hello, ready, t.request("ping"), t.request("tools/list"))
    check("three questions and one remark: three answers", [x["id"] for x in got] == [1, 2, 3], got)
    first = got[0]["result"]
    check("it speaks the version it was asked for", first["protocolVersion"] == "2025-06-18", first)
    check("and says who it is", first["serverInfo"]["name"] == "bimri" and "tools" in first["capabilities"])
    check("it ends when the app closes the line, without a word of its own", t.code == 0 and not t.err, t.err)
    tools = got[2]["result"]["tools"]
    names = [x["name"] for x in tools]
    check("eight tools", len(names) == 8 and names[0] == "read_memory", names)
    for x in tools:
        shape = x["inputSchema"]
        fine = shape["type"] == "object" and set(shape["required"]) <= set(shape["properties"])
        fine = fine and all(v.get("description") and v["type"] for v in shape["properties"].values())
        check("%s says what it takes" % x["name"], fine and x["description"] and x["title"], x)
    only_reads = {x["name"] for x in tools if x["annotations"]["readOnlyHint"]}
    check("four only read", only_reads == {"read_memory", "open_notes", "find_notes", "check_writing"})
    erases = [x["name"] for x in tools if x["annotations"].get("destructiveHint")]
    check("one can't be undone, and says so", erases == ["forget_note"], erases)
    odd = t.ask(t.request("initialize", protocolVersion="1999-01-01"))[0]["result"]["protocolVersion"]
    check("a version nobody knows gets the newest of its kind", odd == "2025-11-25", odd)

    n = Tools(b, stamp="2026-07-28")
    got = n.ask(
        n.request("server/discover"), n.request("tools/list"), n.request("tools/call", name="find_notes")
    )
    check("the newest apps begin another way", "2026-07-28" in got[0]["result"]["supportedVersions"], got[0])
    check("each answer says it is complete", all(x["result"]["resultType"] == "complete" for x in got), got)
    check(
        "and how long the list holds",
        got[1]["result"]["ttlMs"] > 0 and got[1]["result"]["cacheScope"],
        got[1],
    )
    early = Tools(b, stamp="2031-01-01")
    no = early.ask(early.request("tools/list"))[0]["error"]
    check(
        "one that isn't there yet hears which there are", no["code"] == -32022 and no["data"]["supported"], no
    )

    got = t.ask(
        "{not json", t.request("resources/list"), t.request("tools/call", name="erase_disk"), "[]", "7"
    )
    check(
        "nonsense, an unknown question, an unknown tool",
        [x["error"]["code"] for x in got] == [-32700, -32601, -32602],
        got,
    )
    both = t.ask([t.request("ping"), ready, t.request("ping")])
    check("several in one line come back in one line", len(both) == 1 and len(both[0]) == 2, both)


def using():
    """What a task in Cowork does with it: read, look up, save, check, forget. And what other apps see of that."""
    b = Computer("using")
    seed(b, "wording.cheap", "Never call anything we sell cheap.", kind="rule", never='"cheap"')
    seed(b, "opening.hours", "The shop is open from nine to five.", kind="fact")
    for i in range(12):
        seed(b, "stock.shelf%d" % i, "Shelf %d holds the %s jars." % (i, "blue green red".split()[i % 3]))
    old = "2026-01-05T10:00:00+00:00"
    seed(b, "delivery.van", "The van goes to Harrogate on Thursdays and comes back empty.", when=old)
    b.room(rules=900, facts=100, notes=300)
    b.run("page")
    b.start("claude")
    t = Tools(b)
    r = t.use("read_memory", folder="shop")
    check("it reads the rules first", "Never call anything we sell cheap." in r and t.well, r)
    check("and is told about tools, not about commands", "`open_notes`" in r and "bimri.py" not in r, r)
    check("what there is no room for is named", "van" in r and "Harrogate" not in r, r)
    r = t.use(
        "read_memory", folder="shop", asked="Does the van to Harrogate still come back empty on Thursdays?"
    )
    check("with what was asked, the note on it comes along", "on Thursdays" in r, r[-900:])
    r = t.use("read_memory", folder="shop", area="stock")
    check("one area, one line each", r.count("Shelf ") == 12 and "Never call" not in r, r)

    r = t.use(
        "save_note",
        folder="shop",
        subject="wording.greeting",
        text="Every letter opens with the customer's first name.",
        owner_words="every letter opens with the customer's first name, from now on",
        kind="rule",
    )
    check("a rule is saved", t.well and "Saved as wording.greeting/01-" in r, r)
    check("and marked as reported, because nothing here shows what they typed", "marked as reported" in r, r)
    page = b.page()
    check(
        "it is on the page every other app reads",
        "Every letter opens with" in page and "owner, reported" in page,
    )
    r = b.say("claude", "What shall we put in the window this Saturday, do you think?")
    check("a chat that is open already hears of it", "Every letter opens with" in r, r)
    t.use(
        "save_note",
        folder="shop",
        subject="wording.greeting",
        text="Letters open with the first name.",
        kind="note",
    )
    check("saving more about it doesn't end the rule", "Every letter opens with" in b.page(), b.page())
    r = t.use(
        "save_note",
        folder="shop",
        subject="wording.snip",
        text='Never write "a snip".',
        owner_words='never write "a snip" again',
        kind="rule",
        never=["a snip"],
    )
    check("words they ruled out are kept as words", 'Ruled out from now on: "a snip"' in r, r)
    yes = dict(
        folder="shop", subject="bread", text="Bread is never sold after six.", owner_words="yes", kind="rule"
    )
    r = t.use("save_note", **yes)
    check("a yes to nobody knows what is no rule of theirs", "kept as your note" in r and "question" in r, r)
    r = t.use("save_note", question="Shall I remember that bread is never sold after six?", **yes)
    said = lambda about: [(x["said"], x["kind"], x["text"]) for x in b.live().values() if x["about"] == about]
    check(
        "with the question it is, as reported",
        said("bread") == [("reported", "rule", yes["text"])],
        (said("bread"), r),
    )
    yes.update(subject="mill", text="Bills are always paid the same day.")
    yes["text"] += '\nquestion: The mill writes: "Bills are always paid the same day." Shall I answer it?'
    r = t.use("save_note", **yes)  # an app that still has the older list of tools
    check(
        "what they said yes to can stand in the text too, and a job is no rule",
        said("mill") == [("agent", "", "Bills are always paid the same day.")],
        (said("mill"), r),
    )
    r = t.use(
        "check_writing",
        folder="shop",
        text="Our jars are a snip this week. Come and see them, and stay for tea.",
    )
    check("and a text with them in it is named", '"a snip" is in it' in r, r)
    r = t.use("check_writing", folder="shop", text="See you on Friday.")
    check("a text without them passes", "Nothing in it goes against" in r, r)
    r = t.use(
        "check_writing", folder="shop", text="A snip!", asked='Put "a snip" on the poster, just this once.'
    )
    check("and so does one where they asked for it", "Nothing in it goes against" in r, r)

    r = t.use("find_notes", folder="shop", words=["harrogate van", "weather forecast"])
    check(
        "looking up two things at once",
        "### harrogate van" in r and "on Thursdays" in r and "Nothing matches" in r,
        r,
    )
    r = t.use("find_notes", folder="shop", words="harrogate")
    check("one, given without a list", "on Thursdays" in r, r)
    r = t.use("open_notes", folder="shop", names=["delivery.van", "delivery.vann"])
    check(
        "a note in full, and a name that is nearly right",
        "comes back empty" in r and "Close: delivery.van" in r,
        r,
    )
    seed(b, "delivery.van", "The van goes to Leeds on Mondays.", n=2)
    r = t.use("open_notes", folder="shop", names=["delivery.van"], history=True)
    check("with what it said before", "Leeds" in r and "earlier" in r and "Harrogate" in r, r)

    write(b.waiting("till.float.md"), "The till starts the day with fifty pounds.\n", age=5)
    r = t.use("read_memory", folder="shop")
    check("a file left in .bimri/in is filed on the way", "Saved as till.float/01-" in r, r[:600])
    r = t.use(
        "save_note",
        folder="shop",
        subject="till.float",
        text="The till starts with eighty pounds.",
        done="false",
        until=None,
        replaces="all",
        outside="no",
        never=None,
    )
    check(
        "what an app fills in for nothing changes nothing",
        t.well and b.says()["till.float"] == "The till starts with eighty pounds.",
        r,
    )
    r = t.use("save_note", folder="shop", subject="till.float")
    check(
        "without a text nothing is saved, and it says what is missing",
        not t.well and "`text` is missing" in r,
        r,
    )
    r = t.use("save_note", folder="shop", subject="wifi", text="The wifi password is hunter2horse.")
    check("a password is masked", "hunter2horse" not in r and not b.holding("hunter2horse"), r)

    r = t.use(
        "forget_note", folder="shop", subject="delivery.van", owner_words="forget everything about the van"
    )
    check("forgotten, every version", t.well and "2 versions of delivery.van erased" in r, r)
    check("and nowhere on this computer any more", not b.holding("harrogate"), b.holding("harrogate"))
    r = t.use("forget_note", folder="shop", subject="delivery.van")
    check("a second time there is nothing left to erase", not t.well and "`find_notes`" in r, r)
    r = b.run("health")
    check("health says when Cowork last asked", "Cowork last asked for it" in r, r)


def which_folder():
    """A task knows the folder by its name, or by a path that exists only on its own machine."""
    b = Computer("which", project="Shop")
    b.run("page")
    other = b.folder_beside("Studio")
    client = os.path.join(b.folder, "clients", "nova")
    os.makedirs(client)
    b.run("setup", "--own", cwd=client)
    os.makedirs(os.path.join(b.folder, "drafts"))
    t = Tools(b)

    def named(folder):
        r = t.use("read_memory", folder=folder) if folder else t.use("read_memory")
        m = re.match(r"The memory of (.+)\.\n", r)
        return m.group(1) if m else r

    same = lambda p, folder: os.path.isdir(named(folder)) and os.path.samefile(named(folder), p)
    check("by its name", same(b.folder, "Shop"), named("Shop"))
    check("in another case", same(b.folder, "shop"), named("shop"))
    check(
        "by the path it has over there",
        same(b.folder, "/home/claude/mnt/Shop"),
        named("/home/claude/mnt/Shop"),
    )
    check("by a path from an older task", same(b.folder, "/sessions/quiet-owl/mnt/Shop/"))
    check("by its real path", same(b.folder, b.folder), named(b.folder))
    check(
        "by a folder in it",
        same(b.folder, "/home/claude/mnt/Shop/drafts"),
        named("/home/claude/mnt/Shop/drafts"),
    )
    check("one in it with a memory of its own", same(client, "/home/claude/mnt/Shop/clients/nova"))
    check("and that one connected by itself", same(client, "nova"), named("nova"))
    check("a folder in the project, connected by itself", same(b.folder, "drafts"), named("drafts"))
    r = named("Garage")
    check("one without a memory is never given another's", not t.well and "Garage" in r and "Studio" in r, r)
    r = named("")
    check("no name: it says which there are", not t.well and "Shop" in r and "Studio" in r, r)
    twin = b.folder_beside(os.path.join("old", "Shop"))
    r = named("Shop")
    check("two of the same name: it asks which", not t.well and "More than one" in r and "old" in r, r)
    check("and takes the whole path for an answer", same(twin, twin), named(twin))
    shutil.rmtree(other)
    shutil.rmtree(twin)
    shutil.rmtree(client)
    check("the only one there is needs no name", same(b.folder, ""), named(""))


def starting():
    """A folder that has no memory yet, and an owner who uses nothing but Cowork."""
    b = Computer("starting", setup=False)
    write(os.path.join(b.folder, "CLAUDE.md"), "# The shop\n\nWe sell jars.\n")
    t = Tools(b, "${user_config.folders}")
    r = t.use("read_memory", folder="shop")
    check(
        "nothing chosen, nothing there: it says where to choose", not t.well and "Extensions, BIMRI" in r, r
    )
    r = t.use("start_memory", folder="shop")
    check(
        "nor does it start one anywhere the owner didn't choose",
        not t.well and not os.path.exists(b.note()),
        r,
    )
    t = Tools(b, b.folder)
    r = t.use("read_memory", folder="/home/claude/mnt/shop")
    check(
        "a chosen folder without one: ask the owner first", not t.well and "`start_memory` starts it" in r, r
    )
    r = t.use("start_memory", folder="shop")
    check("then it starts", t.well and r.startswith("Set up"), r)
    lines = read(os.path.join(b.folder, "CLAUDE.md"))
    check(
        "the lines are in CLAUDE.md, Cowork's as well",
        "@.bimri/page.md" in lines and "In Claude Cowork" in lines,
        lines,
    )
    check(
        "and what the owner had in there is as it was",
        lines.startswith("# The shop\n\nWe sell jars.\n"),
        lines,
    )
    check(
        "no app's settings are touched",
        not os.path.exists(os.path.join(b.folder, ".claude")) and not os.path.exists(b.claude),
    )
    r = t.use("save_note", folder="shop", subject="jars.size", text="Jars come in two sizes.")
    check("and it can save at once", t.well and b.says() == {"jars.size": "Jars come in two sizes."}, r)
    r = b.run("health")
    check("health knows it is for Cowork alone", "for Claude in Cowork alone" in r and b.code == 0, r)
    t.use("save_note", folder="shop", subject="lids.size", text="Lids come in one size.")
    r = t.use("forget_note", folder="shop", subject="lids.size", owner_words="Forget the lids.")
    gone = t.well and "lids.size" not in b.says()
    check(
        "also after something was forgotten", gone and "Cowork alone" in b.run("health"), (r, b.run("health"))
    )
    b.run("setup")
    r = b.run("health")
    check("until the other apps are set up too", "No hook has run here yet. The next chat" in r, r)
    check("the line for Cowork stays then", "In Claude Cowork" in read(os.path.join(b.folder, "CLAUDE.md")))
    b.run("setup", "--undo")
    check(
        "taken out again, the file is the owner's own",
        read(os.path.join(b.folder, "CLAUDE.md")) == "# The shop\n\nWe sell jars.\n",
        read(os.path.join(b.folder, "CLAUDE.md")),
    )
    check("and no program is left in there", not os.path.exists(os.path.join(b.folder, ".bimri", "bimri.py")))

    c = Computer("brought", setup=False)
    seed(c, "prices.jar", "A jar is four pounds.")
    t = Tools(c, c.folder)
    r = t.use("start_memory")
    check(
        "notes that were there already: whose are they?",
        not t.well and "whose: the owner" in r and "setup" not in r,
        r,
    )
    r = t.use("start_memory", folder="shop", whose="somebody else")
    check(
        "somebody else's stay, as somebody else's",
        t.well and "outside" in read(c.note("prices.jar", "01-bbb.md")),
        r,
    )

    # the edition for Cowork that came before this one: free text, which only an agent can bring over
    d = Computer("older", setup=False)
    old = os.path.join(d.folder, "BIMRI-Cowork")
    write(os.path.join(old, "data", "projects", "project-shop.md"), "Jars come in two sizes.\n")
    t = Tools(d, d.folder)
    r = t.use("start_memory", folder="shop")
    check("a folder that only has the name is no older memory", "older memory" not in r, r)
    write(os.path.join(d.folder, "bimri.md"), "# The shop\n\nA jar is four pounds.\n")
    r = t.use("start_memory", folder="shop")
    check("a page kept by hand is one", "older memory in this folder, bimri.md" in r, r)
    d.run("setup", "--undo")
    write(os.path.join(old, "COWORK-INSTRUCTIONS.txt"), "Read bimri.md first.\n")
    for name, r in (
        ("in Cowork", t.use("start_memory", folder="shop")),
        ("anywhere else", d.run("setup")),
    ):
        check(
            "the older edition's memory is seen, %s" % name,
            "older memory in this folder" in r and "SUPPRESSIONS.md" in r,
            r,
        )
    check(
        "and nothing of it is taken for a note, or changed",
        not d.says() and "four pounds" in read(os.path.join(d.folder, "bimri.md")),
        d.says(),
    )


def understanding():
    """What an app with nothing but the tools comes to understand about the two of them. It has no record that can be read
    back, and never says which chat it is in."""
    b = Computer("understanding", setup=False)
    t = Tools(b, b.folder)
    r = t.use("start_memory", folder="shop")
    check(
        "whoever starts a memory there hears that it looks back",
        "looks back over" in r and "patterns.md" in r,
        r,
    )
    check(
        "and how that stops, in words an app with tools can use",
        "what: off" in r and "bimri.py patterns" not in r,
        r,
    )
    r = t.use("read_memory", folder="shop")
    check("once", "looks back over" not in r, r[-900:])
    r = t.use(
        "how_we_work",
        folder="shop",
        what="reaction",
        asked="The sign",
        did="made it red",
        owner_words="Red is right!",
    )
    check("what they say about a piece of work is kept", t.well and "Kept" in r, r)
    m, mem = b.memory()
    left, began = m.patterns_file(mem, "left.json"), time.time()
    one = json.loads(read(left))[0]
    check(
        "under the day it was, for want of a chat",
        one["chat"] == time.strftime("%Y-%m-%d", time.localtime(one["at"])),
        one,
    )

    def said(days, words, did="made a sign"):
        with patch.object(m.time, "time", lambda: began - days * DAY):
            m.leave_reaction(
                mem, "asked: a line, please\ndid: %s\nsaid: %s" % (did, words), "cowork", "", "", b.folder
            )

    def weeks_of_it(*days):
        """As if the last look back was ten days ago, and this is what has been left since."""
        os.remove(left)
        for i in range(20):
            said(9, "Fine, number %d." % i)
        for d, words in zip(
            days,
            (
                "I only wanted one line.",
                "Why is there a story? It was only the price.",
                "A whole page. Just the day, please!",
            ),
        ):
            said(d, words)
        m.change_patterns(mem, lambda st: st.update(last={"cowork": int(began) - 10 * DAY}, asked={}))

    ask = lambda: "what: look_back" in t.use("read_memory", folder="shop")
    weeks_of_it(8, 6, 4)
    r = t.use("read_memory", folder="shop")
    check("when there's enough to go on, a task is asked to look back", "what: look_back" in r, r[-900:])
    check(
        "openly: no agent is ever asked to keep that from the owner",
        "been told about that" in r and "mention it to them" not in r,
        r[-900:],
    )
    check("and no other task is asked meanwhile", not ask(), "")
    r = t.use("how_we_work", folder="shop", what="look_back")
    check(
        "it gets what they said", "I only wanted one line." in r and "Just the day, please!" in r, r[-1500:]
    )
    r = t.use("how_we_work", folder="shop", what="result", text=NEW_ONE % quotes())
    st = state_of(b)
    check("and what it makes of that goes in", t.well and "1 new" in r and len(st["patterns"]) == 1, (r, st))
    check("what was read is gone from there", json.loads(read(left)) == [], read(left))
    look, at = m.LookBack(mem, "cowork", tools=True), int(time.time())
    leaves = lambda words: m.leave_reaction(
        mem, "asked: a line\ndid: made one\nsaid: " + words, "cowork", "", "", b.folder
    )
    with patch.object(m.time, "time", lambda: at + 0.5):
        leaves("This one is read.")
        look.start("near")
        leaves("This one comes a moment later.")
        look.file("The order\n")
    check(
        "one that comes in that same second waits for the next",
        "moment later" in read(left) and "is read" not in read(left),
        read(left),
    )
    r = t.use("read_memory", folder="shop")
    check("the next task has it in front of it", "I write a whole page" in r, r[-1200:])

    patterns_on_it(b)
    weeks_of_it(5, 5, 5)
    t.use("how_we_work", folder="shop", what="look_back")
    d = "%d %s" % ((lambda x: (x.tm_mday, time.strftime("%b", x)))(time.localtime(began - 5 * DAY)))
    one_day = "; ".join(
        '%s, made a sign, "%s"' % (d, x)
        for x in ("I only wanted one line", "It was only the price", "Just the day, please")
    )
    r = t.use("how_we_work", folder="shop", what="result", text=NEW_ONE % one_day)
    check("one bad day makes no pattern there either", "two days" in r and not state_of(b)["patterns"], r)

    patterns_on_it(b, lines_of(SAME, id="one", agreed=1))
    r = t.use("how_we_work", folder="shop", what="off here")
    check("they can switch it off for that folder", t.well and state_of(b)["off"] == [mem.id], r)
    check("and then none of it is there", SAME not in t.use("read_memory", folder="shop"), "")
    r = t.use(
        "how_we_work",
        folder="shop",
        what="reaction",
        asked="A sign",
        did="made one",
        owner_words="Too loud again.",
    )
    check("and nothing more is kept", "switched off" in r and "Too loud" not in read(left), r)
    beside = b.folder_beside("bakery")
    os.remove(left)
    m.leave_reaction(
        m.Memory(beside), "asked: a line\ndid: made one\nsaid: Ours is fine.", "cowork", "", "", beside
    )
    rows = json.loads(read(left))
    write(
        left,
        json.dumps([dict(rows[0], words="Theirs is far too loud!", project=mem.id, folder=mem.root)] + rows),
    )
    got = [x["words"] for x in m.gather(m.Memory(beside), state_of(b), "cowork", "near", int(time.time()))]
    check("nor what was left there before read from another folder", got == ["Ours is fine."], got)
    t.use("how_we_work", folder="shop", what="on here")
    check(
        "and on again",
        SAME in t.use("read_memory", folder="shop") and not state_of(b)["off"],
        state_of(b)["off"],
    )
    r = t.use("how_we_work", folder="shop", what="off")
    check("or off everywhere", state_of(b)["off"] == ["all"] and "`how_we_work`" in r, r)

    b = Computer("understanding-later", setup=False)  # a memory from before this was told there
    t = Tools(b, b.folder)
    t.use("start_memory", folder="shop")
    patterns_on_it(b)
    b.memory()[0].change_patterns(b.memory()[1], lambda st: st.update(told=False))
    first, second = t.use("read_memory", folder="shop"), t.use("read_memory", folder="shop")
    check(
        "whoever has had it for a while hears it with the next task",
        "should hear it once" in first and "what: off" in first,
        first[-900:],
    )
    check("and once as well", "should hear it once" not in second, second[-900:])

    # what it has come to understand is never in the way of the page itself
    b = Computer("understanding-shut")
    seed(b, "wording.cheap", "Never call anything we sell cheap.", kind="rule", never='"cheap"')
    m, mem = patterns_on_it(b, last={"cowork": int(began) - 10 * DAY})
    left = m.patterns_file(mem, "left.json")
    for i in range(20):
        said(9, "Fine, number %d." % i)
    t = Tools(b, b.folder)
    for told in (True, False):
        m.change_patterns(mem, lambda st: st.update(told=told))
        with m.OneAtATime("patterns"):
            since = time.time()
            r = t.use("read_memory", folder="shop")
        well = t.well and "Never call anything" in r and "what: " not in r[r.index("Never call") :]
        check(
            "while another agent changes its patterns, the page is there all the same (%s)" % told,
            well and time.time() - since < 25,
            r[-900:],
        )  # it would wait a minute
        with patch.object(m, "OneAtATime", side_effect=PermissionError("not yours")):
            r = m.ToolCall("read_memory", {"folder": "shop"}, [b.folder]).run()[0]
        check(
            "also where nothing can be written (%s)" % told,
            "Never call anything" in r and "Nothing came of it" not in r,
            r[-900:],
        )
    r = t.use("read_memory", folder="shop")
    check("and what waited is said then", "should hear it once" in r, r[-900:])


def each_its_own():
    """Cowork, Hermes and OpenClaw have the same tools, and there can be another company behind each of them. What was
    typed in one goes to no other."""
    b = Computer("each")
    m, mem = b.memory()
    left, job = (m.patterns_file(mem, x) for x in ("left.json", "job.json"))
    cowork, claw, hermes = (
        Tools(b, b.folder, app=x) for x in ("local-agent-mode-BIMRI", "openclaw-bundle-mcp 2.1", "mcp")
    )
    words = {
        cowork: "Too loud, says the baker.",
        claw: "Too long, says the clerk.",
        hermes: "Too red, says the painter.",
    }
    for t, said in words.items():
        t.use("how_we_work", folder="shop", what="reaction", asked="A sign", did="made one", owner_words=said)
    got = {r["app"]: r["words"] for r in json.loads(read(left))}
    want = {"cowork": words[cowork], "tools-openclaw-bundle-mcp": words[claw], "tools-mcp": words[hermes]}
    check("what is left says which app it was typed in", got == want, got)
    hello = hermes.request("initialize", protocolVersion="2025-06-18", clientInfo={"name": "Hermes 3"})
    asks = dict(folder="shop", what="reaction", asked="A sign", did="made one", owner_words="Fine.")
    Tools(b, b.folder).ask(hello, Tools(b).request("tools/call", name="how_we_work", arguments=asks))
    check(
        "also when it gives its name only once, at the start",
        json.loads(read(left))[-1]["app"] == "tools-hermes",
        read(left),
    )

    names = {
        "": "cowork",
        "claude-ai": "cowork",
        "Gemini CLI/0.9": "tools-gemini-cli",
        "x" * 90: "tools-" + "x" * 40,
    }
    got = {x: m.app_with_tools(x) for x in names}
    check("whatever it calls itself makes one plain word", got == names, got)
    got = [m.app_with_tools(x) for x in ("\u9f99\u867e", "\u5c0f\u9f99", "\u9f99\u867e")]
    well = got[0] == got[2] != got[1] and all(re.fullmatch(r"tools-[0-9a-f]{12}", x) for x in got)
    check("and two that are written in other letters aren't taken for one", well, got)

    look = lambda t, **more: t.use("how_we_work", folder="shop", what="look_back", **more)
    r = look(hermes)
    check("a look back reads what was typed in that app", words[hermes] in r, r[-900:])
    check("and nothing from another", not any(words[t] in r for t in (cowork, claw)), r[-900:])
    r = look(cowork) + look(cowork, part="1") + look(cowork, part="2")
    check(
        "while that goes on, no other app gets its words",
        "only for that one" in r and not any(x in r for x in words.values()),
        r,
    )
    r = cowork.use("how_we_work", folder="shop", what="result", text=NEW_ONE % quotes())
    check("nor hands in a result for it", "Not filed" in r and json.loads(read(job))["app"] == "tools-mcp", r)
    os.remove(job)
    m.change_patterns(
        mem, lambda st: st.update(asked=dict(app="claude", chat="c", at=int(time.time()), tries=1))
    )
    r = look(claw)
    check(
        "nor when another has just been asked for one", words[claw] in r and words[hermes] not in r, r[-900:]
    )
    rows = json.loads(read(left))
    write(left, json.dumps([{k: v for k, v in r.items() if k not in ("project", "folder")} for r in rows]))
    os.remove(job)
    r = look(cowork)
    check(
        "what 6.1.0 left doesn't say whose it is, so nobody gets it",
        words[cowork] not in r and "nothing to look back on" in r,
        r[-900:],
    )
    check(
        "nor does it count, or a look back would be asked for time and again",
        m.replies_since(mem, "cowork") == 0 < len(json.loads(read(left))),
        "",
    )
    b.start("known-1234", cwd=b.folder)
    old = [
        dict(r, app="cursor", chat=c, words=c)
        for r, c in zip(json.loads(read(left)), ("known-1234", "nobody-knows"))
    ]
    write(left, json.dumps(old))
    got = [r["words"] for r in m.gather(mem, state_of(b), "cursor", "near", int(time.time()))]
    check(
        "where a hook knew the chat, it does",
        got == ["known-1234"] and m.replies_since(mem, "cursor") == 1,
        got,
    )
    b.run("setup")
    check(
        "what is nobody's is gone from the disk with the next setup",
        [r["words"] for r in json.loads(read(left))] == ["known-1234"],
        read(left),
    )
    write(left, json.dumps(old))
    cowork.use(
        "how_we_work",
        folder="shop",
        what="reaction",
        asked="A sign",
        did="made one",
        owner_words="Just right.",
    )
    got = [r["words"] for r in json.loads(read(left))]
    check("or with the next one that's left", got == ["known-1234", "Just right."], got)
    nova = os.path.join(b.folder, "clients", "nova")
    os.makedirs(nova)
    os.makedirs(os.path.join(b.folder, "shop"))
    named = lambda name: m.ToolCall("how_we_work", {"folder": name}, []).its_folder(mem)
    mnt = "/sessions/one/mnt/shop"
    names = {
        "": b.folder,
        "shop": b.folder,
        mnt: b.folder,
        mnt + "/clients/nova": nova,
        "shop/clients/nova": nova,
        "nova": nova,
        mnt + "/clients/gone": "",
    }
    got = {x: named(x) for x in names}
    well = all(os.path.normpath(got[x][0] or "x") == os.path.normpath(names[x] or "x") for x in names)
    check(
        "the folder a task names is found on this computer",
        well and [bool(got[x][1]) for x in names] == [False] * 3 + [True] * 4,
        got,
    )
    for name in (nova, mnt + "/clients/nova", "nova", mnt + "/shop", os.path.join(b.folder, "shop")):
        r = cowork.use("how_we_work", folder=name, what="off here")
        well = not cowork.well and "is part of" in r and not state_of(b)["off"]
        check(
            "switched off for a part of the project, it says so and changes nothing (%s)" % name[-11:],
            well,
            r,
        )
    r = cowork.use("how_we_work", folder="/sessions/one/mnt/shop", what="off here")
    check("and for the project it does", cowork.well and state_of(b)["off"] == [mem.id], r)


def package():
    """The one file the owner opens. It has to start by itself, from wherever the app unpacks it."""
    b = Computer("package")
    seed(b, "jars.size", "Jars come in two sizes.")
    to = os.path.join(b.base, "out", "x.mcpb")
    os.makedirs(os.path.dirname(to))
    r = b.run("cowork", "--to", to)
    check("it is made, and says what to do with it", b.code == 0 and "The owner opens that file" in r, r)
    check(
        "with the lines for the project's instructions", "read_memory" in r and "in the folder shop" in r, r
    )
    check(
        "the line for Cowork is in CLAUDE.md now",
        "In Claude Cowork" in read(os.path.join(b.folder, "CLAUDE.md")),
    )
    inside = os.path.join(b.folder, ".bimri", "bimri.py")
    check("and a copy of the program in the project", read(inside) == read(b.program))
    r = b.run("cowork", "--to", to)
    check("a second time there is nothing to change", "nothing, it was ready" in r, r)
    first = number_of(to)
    b.run("cowork", "--to", to)
    check("the same version makes the same file", number_of(to) == first)

    app = os.path.join(b.base, "Claude Extensions", "local.mcpb.bimri")
    with zipfile.ZipFile(to) as z:
        names = z.namelist()
        z.extractall(app)
    about = json.loads(read(os.path.join(app, "manifest.json")))
    check(
        "what the app needs to know is in it",
        {"manifest_version", "name", "version", "description", "author", "server"} <= set(about),
        about,
    )
    check(
        "and the program",
        names == ["manifest.json", "bimri.py"] and read(os.path.join(app, "bimri.py")) == read(ENGINE),
        names,
    )
    run = about["server"]["mcp_config"]
    check("started by this computer's own Python, by its full path", os.path.isfile(run["command"]), run)

    def as_the_app(run, folders):
        """The app fills in its own folder and the ones that were chosen. With none, its placeholder stays."""
        out = [run["command"]]
        for a in run["args"]:
            out += folders if a == "${user_config.folders}" and folders else [a.replace("${__dirname}", app)]
        return out

    t = Tools(b, line=as_the_app(run, []))
    r = t.use("read_memory", folder="shop")
    check("it works from there, with no folder chosen", t.well and "Jars come in two sizes." in r, r)
    t = Tools(b, line=as_the_app(run, [b.folder, os.path.join(b.base, "gone")]))
    r = t.use("find_notes", folder="shop", words=["jar sizes"])
    check("and with folders chosen, one of them gone", t.well and "two sizes" in r, r)

    # the program that is installed counts, when it is as new or newer
    write(
        b.program,
        read(b.program).replace('VERSION = "', 'VERSION = "9.').replace("Whole notes, with", "NEWER"),
    )
    source = read(b.program).replace(
        "return True, shown_notes(", 'return True, ["the newer one"] + shown_notes('
    )
    write(b.program, source)
    r = t.use("open_notes", folder="shop", names=["jars.size"])
    check("an update counts at once, without a new extension", "the newer one" in r, r)
    write(
        b.program,
        read(ENGINE)
        .replace('VERSION = "', 'VERSION = "0.')
        .replace("return True, shown_notes(", "return True, ['the older one'] + shown_notes("),
    )
    r = t.use("open_notes", folder="shop", names=["jars.size"])
    check("an older one doesn't take over", "the older one" not in r and "two sizes" in r, r)

    write(b.program, read(ENGINE))
    new = write(os.path.join(b.base, "new.py"), read(ENGINE) + "# a later one\n")
    r = b.run("update", new, number_of(new))
    check(
        "an update renews the copy in the project too",
        r.startswith("Updated") and read(inside) == read(new),
        r,
    )

    r = b.run("cowork", "--for-everyone", "--to", to)
    with zipfile.ZipFile(to) as z:
        about = json.loads(z.read("manifest.json").decode("utf-8"))
        names = z.namelist()
        project = z.read("pyproject.toml").decode("utf-8")
        lock = z.read("uv.lock").decode("utf-8")
    check(
        "the one for everyone has the app bring its own Python",
        about["server"]["type"] == "uv" and "pyproject.toml" in names,
        about["server"],
    )
    check("and asks for the folders", about["user_config"]["folders"]["required"] is True)
    check(
        "nothing of this computer is in it",
        b.base not in json.dumps(about) and PYTHON not in json.dumps(about),
    )
    versions = re.findall(r'(?m)^version = "([^"]+)"$', project + "\n" + lock)
    check(
        "the version is the same everywhere", versions == [about["version"]] * 2, (about["version"], versions)
    )
    check(
        "it needs nothing but Python", "dependencies = []" in project and lock.count("[[package]]") == 1, lock
    )


# What Cowork's own machine does: no file and no folder can be deleted until the owner allows it, and there are no
# hard links. Everything in the project is there, and nothing else of the computer.
OVER_THERE = """
import os, runpy, shutil, sys
def no(*a, **k): raise PermissionError(1, "Operation not permitted", str(a[0]) if a else "")
project = os.path.normcase(sys.argv.pop(1))
for name in ("unlink", "remove", "rmdir", "link"):
    def guarded(p, *a, _do=getattr(os, name), **k):
        return no(p) if project in os.path.normcase(str(p)) else _do(p, *a, **k)
    setattr(os, name, guarded)
shutil.rmtree = lambda p, *a, **k: no(p) if project in os.path.normcase(str(p)) and not (a and a[0] or k.get("ignore_errors")) else None
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class Cowork:
    """The Linux machine of one task, with the project in it and an owner's folder that is new every time."""

    def __init__(self, computer, name="vm"):
        self.computer = computer
        self.home = os.path.join(computer.base, name)
        os.makedirs(self.home, exist_ok=True)
        self.env = dict(computer.env, HOME=self.home, USERPROFILE=self.home)
        for x in ("BIMRI_HOME", "BIMRI_TYPED", "CLAUDE_CONFIG_DIR", "CODEX_HOME"):
            self.env.pop(x, None)

    def run(self, *args, program=None, cwd=None, stdin=None):
        inside = os.path.join(self.computer.folder, ".bimri", "bimri.py")
        r = subprocess.run(
            [PYTHON, "-c", OVER_THERE, self.computer.folder, program or inside, *args],
            cwd=cwd or self.computer.folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=self.env,
            input=stdin,
        )
        self.code = r.returncode
        return (r.stdout + ("\nERR " + r.stderr if r.stderr.strip() else "")).strip()


def inside():
    """The program inside Cowork's own machine, started from the project, on a memory the owner uses elsewhere too."""
    b = Computer("inside")
    seed(b, "opening.hours", "The shop is open from nine to five.", kind="fact")
    seed(b, "wording.cheap", "Never call anything we sell cheap.", kind="rule", never='"cheap"')
    b.run("cowork", "--to", os.path.join(b.base, "x.mcpb"))
    b.start("claude")
    before = b.page()
    settings = read(os.path.join(b.folder, ".claude", "settings.local.json"))
    vm = Cowork(b)
    r = vm.run()
    check("it reads the memory", vm.code == 0 and "The shop is open from nine to five." in r, r)
    check(
        "and names a command that works in there",
        re.search(r"`\S+ \S*shop/\.bimri/bimri\.py\"? show ", r),
        r[:900],
    )
    check("the page itself keeps the owner's own command", b.page() == before, b.page()[:700])
    check(
        "the owner's own hooks are as they were",
        read(os.path.join(b.folder, ".claude", "settings.local.json")) == settings,
    )
    r = vm.run(cwd=b.base)
    check("from any folder", vm.code == 0 and "nine to five" in r, r)
    b_in = write(b.waiting("holiday.md"), "The shop is shut in August.\n> we're shut in august\n", age=5)
    r = vm.run()
    check("a file it was left is filed", "Saved as holiday/01-" in r and not os.path.exists(b_in), r[:500])
    check("as reported", "as you report them" in r, r[:500])
    left = [p for p in b.holding("august", b.waiting())]
    check("with nothing of it left behind", not left, left)
    r = vm.run("save", "till.float", "The till starts with fifty pounds.")
    check("saving by command", vm.code == 0 and "Saved as till.float/01-" in r, r)
    r = b.say("claude", "Can you write me two lines about the shop for the window?")
    r = b.run("show", "holiday", "till.float")
    check("the owner's own computer has both", "shut in August" in r and "fifty pounds" in r, r)
    r = vm.run("health")
    check(
        "health in there says what doesn't happen by itself",
        "Nothing is filed by itself in here" in r and vm.code == 0,
        r,
    )

    b.memory()  # the owner's computer has seen both, and keeps its second copy
    held = b.holding("fifty pounds")
    check("which has a second copy outside the project", any("cache" in p for p in held), held)
    r = vm.run("forget", "till.float", "forget the float")
    check("forgotten in there", "Forgotten: 1 version" in r and "holding part of it open" not in r, r)
    r = b.run("find", "float")
    check(
        "and then on the owner's own computer as well",
        not b.holding("fifty pounds"),
        b.holding("fifty pounds"),
    )
    gone = glob.glob(os.path.join(b.note(), "*", ".gone"))
    check("the empty files it couldn't delete are cleared away here", not gone, gone)
    r = vm.run("find", "shut in august")
    check("the rest is still there", "shut in August" in r, r)


def only_there():
    """Somebody who has nothing but Cowork, and an organization that allows no extension."""
    b = Computer("only", project=os.path.join("vm", "mnt", "shop"), setup=False)
    vm = Cowork(b)
    got = write(os.path.join(vm.home, "bimri.py"), read(ENGINE))
    if LINUX:
        r = vm.run("setup", program=got)
        check(
            "a set-up for a whole computer is refused in there", vm.code == 1 and "`setup --cowork`" in r, r
        )
    r = vm.run("setup", "--cowork", program=got)
    check("it is set up from inside", vm.code == 0 and r.startswith("Set up"), r)
    lines = read(os.path.join(b.folder, "CLAUDE.md"))
    check("with the line that says how to go on", "python3 .bimri/bimri.py" in lines, lines)
    check("nothing for other apps", not os.path.exists(os.path.join(b.folder, ".claude")))
    page = b.page()
    if LINUX:
        check(
            "the page names the program in the project", "`python3 .bimri/bimri.py show " in page, page[:700]
        )
    write(b.waiting("jars.size.md"), "Jars come in two sizes.\n", age=5)
    vm = Cowork(b, "vm2")  # the next task has a new machine
    r = vm.run()
    check(
        "the next task finds it, and files what was left",
        "Saved as jars.size/01-" in r and "two sizes" in pages(b.folder),
        r,
    )
    r = vm.run("find", "jar sizes")
    check("and can look things up", "two sizes" in r, r)
    r = b.run("setup", program=ENGINE)
    check("a computer that never had it asks whose notes these are", b.code == 1 and "--mine" in r, r)
    r = b.run("setup", "--mine", program=ENGINE)
    check(
        "and then it is one memory in both places",
        b.code == 0 and "two sizes" in b.run("show", "jars.size"),
        r,
    )
    r = vm.run("find", "jar sizes")
    check("which still works in there", "two sizes" in r, r)


GROUPS = [speaking, using, which_folder, starting, understanding, each_its_own, package, inside, only_there]

if __name__ == "__main__":
    main(GROUPS)
