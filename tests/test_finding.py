"""Finding things: the names of everything there is no room for, what a message calls by its name, and several
look-ups in one plain command."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

from helpers import ENGINE, Computer, check, in_days, main, read, seed, write


def names():
    b = Computer("names")
    b.start("c")
    two = lambda: open(os.path.join(b.folder, ".bimri", "now.md"), encoding="utf-8").read()
    seed(
        b,
        "oven.manual",
        "The manual of the oven is in the blue folder.",
        said="agent",
        when="2026-11-02T10:00:00+00:00",
    )
    b.run("page")
    check(
        "nothing is listed by name while everything has its line",
        "Everything else it keeps" not in two(),
        two()[-400:],
    )
    for i in range(420):
        seed(
            b,
            "%s.job-%d" % (("mill", "stall", "van", "till")[i % 4], i),
            "Job %d at the %s was done as it should be, and the next one is on the list by the door "
            "of the store room." % (i, ("mill", "stall", "van", "till")[i % 4]),
            said="agent",
            when="2026-12-%02dT10:00:00+00:00" % (1 + i % 20),
        )
    b.start("c")
    t = two()
    e = t.split("## Everything else it keeps")[-1]
    onpage = set(re.findall(r"\(([a-z.\d-]+)/\d\d-", t.split("## Everything else")[0]))
    listed = {
        m.group(1) + "." + x for m in re.finditer(r"(?m)^- (\w+): (.*)$", e) for x in m.group(2).split(", ")
    }
    check("what has no room is listed by its name", "- oven: manual" in e and len(listed) > 40, e[:600])
    check(
        "and nothing is in both places, or in neither",
        not listed & onpage and len(listed | onpage) >= 421,
        (len(listed), len(onpage), sorted(listed & onpage)[:5]),
    )
    check(
        "with the command that opens them, two names in it", re.search(r"show [\w.-]+ [\w.-]+`", e), e[:300]
    )
    m = re.search(r"bimri\.py\"? show ([\w.-]+) ([\w.-]+)`", e)
    r = b.run("show", m.group(1), m.group(2))
    check("which works as it stands", m.group(1) + "/" in r and m.group(2) + "/" in r, r)
    b.room(rules=34000, facts=11000, notes=7000, names=3000, else_=300)
    b.run("save", "door.key", "The key of the door is with Karim.")
    e = two().split("## Everything else it keeps")[-1]
    k = re.search(r"And (\d+) older ones, on (.*)\.", e)
    listed = sum(len(m.group(1).split(", ")) for m in re.finditer(r"(?m)^- \w+: (.*)$", e))
    check(
        "when even the names are too many, the older ones are counted by area",
        k and sum(int(x) for x in re.findall(r"\((\d+)\)", k.group(2))) == int(k.group(1)) and len(e) < 900,
        (e[:900]),
    )


def called():
    b = Computer("called")
    b.start("c")
    [
        seed(
            b,
            "misc.n%d" % i,
            "The delivery note of box %d was filed with the others of that week, an hour before we "
            "were open, and open for all to read." % i,
            said="agent",
            when="%sT10:00:00+00:00" % in_days(i % 3 - 5),
        )
        for i in range(70)
    ]
    old = "2026-10-01T10:00:00+00:00"
    for a, t in (
        ("crumbcake.site-plan", "The plan is five pages, and the shop goes first."),
        ("tasting.open-hour-friday", "Four people came, and the walnut one was gone first."),
        ("price-list.printer", "It is printed at the copy shop next to the bank."),
        ("stall.queue", "Two people serve from ten."),
    ):
        seed(b, a, t, said="agent", when=old)
    b.room(rules=0, facts=0, notes=600, names=0, else_=0)
    b.start("c")
    r = b.say(
        "a1",
        "Could you have another look at the Crumb Cake thing we talked about, with everything that "
        "was in it at the time, and then tell me where that has got to by now?",
    )
    check("two words for what the note writes as one", "five pages" in r, r)
    r = b.say(
        "a2",
        "I was thinking about last month, and I would like to do an open hour again before the "
        "holidays start and everybody goes away for a while.",
    )
    check("two everyday words side by side are a name", "walnut" in r, r)
    r = b.say(
        "a3",
        "The hour is late and the shop was open for a long time today, so tell me something nice "
        "about bread and butter before we both go home tonight.",
    )
    check("the same two words apart are not", "walnut" not in r, r)
    r = b.say("a4", "Where does the pricelist come from?")
    check("one word for what the note writes as two", "copy shop" in r, r)


def several():
    b = Computer("several")
    b.start("c")
    [
        seed(b, a, t, said="agent")
        for a, t in (
            ("mill.day", "The mill delivers on Tuesdays."),
            ("salt.from", "The salt comes from Guerande."),
            ("oven.new", "The new oven comes on 9 January."),
            ("oven.old", "The old oven goes to the school."),
        )
    ]
    r = b.run("find", "mill", "delivers", "+", "Guerande", "salt")
    check(
        "two searches in one command",
        "### mill delivers" in r
        and "Tuesdays" in r.split("### Guerande salt")[0]
        and "Guerande." in r.split("### Guerande salt")[1],
        r,
    )
    r = b.run("find", "oven", "January", "+", "oven school")
    check(
        "a note both of them find is shown once, and named the second time",
        r.count("9 January") == 1 and r.count("goes to the school") == 1 and "from above" in r,
        r,
    )
    r = b.run("find", "one", "+", "one", "is", "two")
    check("a search with nothing in it says so", "Nothing matches" in r, r)
    r = b.run("show", "mill.day", "salt.from")
    check("two notes in one command", "Tuesdays" in r and "Guerande" in r, r)
    s = json.load(open(os.path.join(b.folder, ".claude", "settings.local.json"), encoding="utf-8"))
    al = s["permissions"]["allow"]
    check("no permission for a short form that would be another file", not [x for x in al if "~/" in x], al)
    # where the memory lives in the home folder itself, the short form is the same file, and agents write it that way
    real = os.path.join(os.path.expanduser("~"), ".bimri", "known")
    stamps = (
        lambda: sorted((e.name, e.stat().st_mtime) for e in os.scandir(real)) if os.path.isdir(real) else []
    )
    was = stamps()
    h = os.path.join(b.base, "user")
    d = os.path.join(b.base, "user shop")
    os.makedirs(h)
    os.makedirs(d)
    env = {k: v for k, v in b.env.items() if k != "BIMRI_HOME"}
    env.update(USERPROFILE=h, HOME=h)
    r = subprocess.run(
        [sys.executable, ENGINE, "setup"], cwd=d, env=env, capture_output=True, text=True, encoding="utf-8"
    )
    al = json.load(open(os.path.join(d, ".claude", "settings.local.json"), encoding="utf-8"))["permissions"][
        "allow"
    ]
    check(
        "and one where it is the same file",
        "Bash(python ~/.bimri/bimri.py find *)" in al or [x for x in al if "~/.bimri/bimri.py find" in x],
        (al, r.stdout[-200:], r.stderr[-300:]),
    )
    check(
        "nothing of it lands in the real home folder",
        os.path.isfile(os.path.join(h, ".bimri", "bimri.py")) and stamps() == was,
        os.listdir(h),
    )
    r = subprocess.run(
        [sys.executable, ENGINE, "setup", "--undo"],
        cwd=d,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    s = (
        json.load(open(os.path.join(d, ".claude", "settings.local.json"), encoding="utf-8"))
        if os.path.isfile(os.path.join(d, ".claude", "settings.local.json"))
        else {}
    )
    check("taken out again with the rest", "bimri" not in json.dumps(s), s)


def scripts():
    b = Computer("scripts")
    b.start("c")
    run = lambda *a: subprocess.run(
        [sys.executable, os.path.join(b.home, "bimri.py")] + list(a),
        cwd=b.folder,
        env=b.env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    seed(
        b,
        "oven.old",
        "The old oven went to the school.",
        said="agent",
        when="%sT10:00:00+00:00" % in_days(-53),
    )
    b.run("save", "mill.day", "The mill delivers on Tuesdays.")
    b.run("save", "stall.permit", "Ask the town for the stall permit.")
    b.run("save", "stall.permit", "The permit is in.", "--done")
    r = run("health", "--json")
    j = json.loads(r.stdout)
    check(
        "a script asks how the memory is, and gets a yes",
        r.returncode == 0 and j["well"] is True and j["notes"] == 2 and j["page"] == "up to date",
        (r.returncode, r.stdout),
    )
    check("with when its hooks last ran", "T" in (j["hooks_last_ran"] or ""), j)
    r = run("changes")
    t = r.stdout
    check(
        "what was saved lately, newest first, one line a subject",
        t.count("\n") == 2 and t.index("stall.permit") < t.index("mill.day"),
        t,
    )
    check("what is finished says so", re.search(r"(?m)^- finished: .*stall\.permit", t), t)
    check("and nothing older", "oven" not in t, t)
    check("further back when asked", "oven" in run("changes", "4000").stdout)
    r = run("changes", "0")
    check("nothing lately is said in words", "Nothing was saved in the last 0 hours" in r.stdout, r.stdout)
    shutil.move(os.path.join(b.folder, ".bimri", "notes", "mill.day"), os.path.join(b.base, "away"))
    r = run("health", "--json")
    j = json.loads(r.stdout)
    check(
        "a note that has gone makes it a no",
        r.returncode == 1 and j["well"] is False and any("mill.day" in x for x in j["missing"]),
        (r.returncode, r.stdout),
    )
    check("the same in words", run("health").returncode == 1)
    r = run("five", "status")
    check(
        "and for version 5's word for it", r.returncode == 1 and "gone" in r.stdout, (r.returncode, r.stdout)
    )
    run("bring-back")
    r = run("health", "--json")
    check(
        "brought back, it is a yes again",
        r.returncode == 0 and json.loads(r.stdout)["well"],
        (r.returncode, r.stdout),
    )


def earlier():
    """What was true before is found as well, and not by opening a thousand files one by one."""
    b = Computer("earlier")
    for i in range(30):
        seed(b, "box.n%d" % i, "Box number %d is made of %s." % (i, "bamboo" if i == 7 else "card"))
        seed(b, "box.n%d" % i, "Box number %d is made of tin." % i, n=2, replaces="01-bbb")
    asked = "bamboo box"
    b.run("health")
    r = b.run("find", asked)
    check("an earlier version is found", "earlier" in r and "bamboo" in r and "tin" in r, r)
    r = b.run("find", "tin box", "--history")
    check("every earlier version, when they ask for it", r.count("earlier: ") >= 5 and "tin" in r, r)
    r = b.run("find", "bamboo", "+", "box", "--history")
    check("for several at once too", "bamboo" in r and r.count("earlier: ") >= 4, r)
    named = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(b.folder))
    where = os.path.join(b.claude, "projects", named, "memory")
    write(os.path.join(where, "box-of-oak.md"), "The oak box is for the mayor.\n")
    r = b.run("find", "oak box")
    check("and what the app itself has written down about it", "the mayor" in r and "tin" in r, r)
    program, memory = b.memory()
    real, opened = program.read_text, []
    program.read_text = lambda p, *a: (opened.append(str(p)), real(p, *a))[1]
    found = program.find_notes(memory, asked)
    opened = [p for p in opened if "notes" in p.replace("\\", "/").split("/")]
    check("out of one file on this computer", "bamboo" in str(found) and not opened, opened[:3])
    copy = glob.glob(os.path.join(b.home, "cache", "*", "copy.jsonl"))[0]
    text = read(copy)
    write(copy, text.replace("bamboo", "silver"))
    r = b.run("find", asked)
    check("only when it says what the note says", "bamboo" in r and "silver" not in r, r)
    os.remove(copy)
    r = b.run("find", asked)
    check("and without it all the same", "bamboo" in r, r)


GROUPS = [names, called, several, scripts, earlier]

if __name__ == "__main__":
    main(GROUPS)
