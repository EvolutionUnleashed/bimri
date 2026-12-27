"""A memory that came along with another product, which looks after it: `setup --kept-by`. The program lies inside that
product's own folder, its hooks go through that product, and nothing outside the memory's own folders is touched."""
import json
import os
import re
import shutil
import subprocess

from helpers import (
    ENGINE,
    PYTHON,
    Apps,
    Computer,
    check,
    link_folder,
    main,
    number_of,
    pages,
    read,
    unlink_folder,
    write,
)
from test_version5 import five, shop, tree

COMMAND = ".host/mem"
KEPT = ("--kept-by", "Fern", "--command", COMMAND)


def keep(b):
    """The product's own folder is the project, and the program lies in a corner of it."""
    b.home = os.path.join(b.folder, ".host", ".bimri")
    b.program = os.path.join(b.home, "bimri.py")
    b.env["BIMRI_HOME"] = b.home
    return b


def kept(name):
    b = keep(Computer(name, setup=False))
    write(os.path.join(b.folder, "CLAUDE.md"), "# Fern\n\n@.bimri/page.md\n@.bimri/now.md\n")
    write(os.path.join(b.folder, "AGENTS.md"), "# Fern\n\nRead .bimri/page.md and .bimri/now.md first.\n")
    write(os.path.join(b.folder, ".claude", "settings.local.json"), '{"permissions": {"allow": ["x"]}}\n')
    b.setup = b.run("setup", *KEPT, program=ENGINE)
    return b


def ask(b, kind, event, *app, **env):
    """The product's own hook passes on what its app said, and gives back what comes out."""
    r = subprocess.run(
        [PYTHON, b.program, "hook", kind, *app],
        cwd=b.folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=dict(b.env, CLAUDE_PROJECT_DIR=b.folder, **env),
        input=json.dumps(dict({"cwd": b.folder}, **event)),
    )
    if r.returncode or r.stderr.strip():
        return "HOOK FAILED %s %s" % (r.returncode, r.stderr[-1500:])
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""


def told(b, chat, message, *app):
    return ask(b, "message", {"session_id": chat, "prompt": message}, *app)


def noted(b, chat, name, text, *app):
    p = write(b.waiting(name + ".md"), text)
    tool = {"tool_name": "Write", "tool_input": {"file_path": p, "content": text}}
    return ask(b, "wrote", dict(tool, session_id=chat), *app)


def set_up():
    b = keep(Computer("new", setup=False))
    apps = Apps(b, "codex", "cursor")
    write(os.path.join(b.codex, "hooks.json"), '{"hooks": {}}\n')
    write(os.path.join(b.folder, "CLAUDE.md"), "# Fern\n\n@.bimri/page.md\n@.bimri/now.md\n")
    write(os.path.join(b.folder, ".claude", "settings.local.json"), '{"permissions": {"allow": ["x"]}}\n')
    before = tree(b.base)
    said = b.run("setup", *KEPT, program=ENGINE)
    now = tree(b.base)
    new = sorted(p.replace("\\", "/") for p in now if now[p] != before.get(p))
    check("it says so in one line", said == "Set up. Fern keeps this memory." and b.code == 0, said)
    check(
        "only the memory's own folders are new, and nothing that was there has changed",
        all(p in now for p in before)
        and all(p.startswith(("shop/.bimri/", "shop/.host/.bimri/")) for p in new)
        and "shop/.host/.bimri/bimri.py" in new,
        new,
    )
    check("no other app hears of it", not os.path.exists(apps.file("cursor")), os.listdir(b.base))
    readme = read(os.path.join(b.folder, ".bimri", "README.txt"))
    page = read(os.path.join(b.folder, ".bimri", "page.md"))
    check("nobody is told how to take it out of a product", "--undo" not in page + readme, page[:2500])
    check(
        "its own note says who looks after it",
        "came with Fern" in readme and "user folder" not in readme,
        readme,
    )
    ask(b, "start", {"session_id": "a", "source": "startup"})
    told(b, "a", "Never use the word delve in a letter.")
    r = noted(
        b,
        "a",
        "voice.words",
        "Never use the word delve in a letter.\n> Never use the word delve in a letter.\nrule: yes",
    )
    check("a note is filed", "voice.words" in r and "delve" in b.page(), (r, b.page()[-300:]))
    p = b.page()
    check("the page gives the product's own command", "`%s show <name> <name>`" % COMMAND in p, p[:900])
    check("and no other", "bimri.py" not in p and "python" not in p.lower(), p[:900])
    h = b.run("health")
    check(
        "health names no app and no hook of ours",
        "1 notes on 1 subjects" in h and "Hooks last ran" in h and "Codex" not in h and "setup" not in h,
        h,
    )
    check("whoever asks for an update hears who brings it", "Fern brings" in b.run("update"), b.run("update"))
    r = b.run("setup", "--kept-by", "Fern", program=ENGINE)
    check("half of the two options is refused", b.code == 2 and "go together" in r, r)
    c = Computer("outside", setup=False)
    r = c.run("setup", *KEPT, program=ENGINE)
    check(
        "it can't be kept from somewhere else",
        b.code and "BIMRI_HOME" in r and not os.path.exists(c.note()),
        r,
    )


def chats():
    """What its agents hear, in Claude Code and in Codex."""
    b = kept("chats")
    check(
        "a chat that starts hears nothing: the product has put the pages in front of it",
        ask(b, "start", {"session_id": "a", "source": "startup"}) == "",
    )
    r = told(b, "a", "From now on every invoice goes out on a Friday.")
    check("a wish brings the reminder to save it", ".bimri/in/" in r, r)
    noted(
        b,
        "a",
        "invoices",
        "Every invoice goes out on a Friday.\n> From now on every invoice goes out on a Friday.\nrule: yes",
    )
    codex = ("--app", "codex")
    r = ask(b, "start", {"session_id": "b", "source": "startup"}, *codex)
    check("in Codex too", r == "", r)
    r = ask(b, "start", {"session_id": "b", "source": "compact"}, *codex)
    check(
        "a chat squeezed in Codex is told to open the pages again",
        ".bimri/page.md" in r and ".bimri/now.md" in r and "Friday" not in r,
        r,
    )
    r = ask(b, "start", {"session_id": "a", "source": "compact"})
    check("in Claude Code they come back by themselves", ".bimri/page.md" not in r, r)
    told(b, "a", "Janet runs the shop in Leeds now.")
    noted(b, "a", "shop.leeds", "Janet runs the shop in Leeds.\n> Janet runs the shop in Leeds now.")
    r = told(b, "b", "Who runs the shop in Leeds?", *codex)
    check("what changed in one chat is known in the next", "Janet" in r, r)
    mine = lambda c: b.run(*c.split()[1:]) if c.startswith(COMMAND) else c
    shown = re.search(r"`(%s [^`]*)`" % re.escape(COMMAND), b.page())
    check(
        "the command on the page is one that works",
        shown and "Friday" in mine(shown.group(1).replace("<name>", "invoices")),
        shown and shown.group(1),
    )
    module, mem = b.memory()
    typed = module.commands_typed(
        'cd x && .host/mem find "opening hours" + leeds; .host\\mem.ps1 show invoices'
    )
    check(
        "its commands are known by the product's own name for them",
        typed == [["find", "opening hours", "+", "leeds"], ["show", "invoices"]],
        typed,
    )


def another_place():
    """The product's folder is renamed, or taken along. Nothing in it has to be told."""
    b = kept("move")
    ask(b, "start", {"session_id": "a", "source": "startup"})
    told(b, "a", "Our bank is Harbour.")
    noted(b, "a", "bank", "The bank is Harbour.\n> Our bank is Harbour.")
    there = os.path.join(b.base, "Fern at home")
    os.rename(b.folder, there)
    b.folder = there
    keep(b)
    r = told(b, "a", "Which bank are we with?")
    check("a renamed folder has its memory still", "HOOK" not in r and "Harbour" in b.run("show", "bank"), r)
    told(b, "a", "Our bank is Tyne now.")
    noted(b, "a", "bank", "The bank is Tyne.\nreplaces: all\n> Our bank is Tyne now.")
    check("and keeps learning", "Tyne" in b.page() and "Harbour" not in b.page(), b.page()[-400:])
    # a new computer: the notes came along, the program didn't
    shutil.rmtree(os.path.join(b.folder, ".host"))
    r = b.run("setup", *KEPT, program=ENGINE)
    check("somebody's notes don't count before anybody says whose they are", b.code and "--mine" in r, r)
    r = b.run("setup", "--mine", *KEPT, program=ENGINE)
    check(
        "set up again for a new computer",
        r.startswith("Set up. Fern") and ", owner]" in b.run("show", "bank") and "Tyne" in b.page(),
        (r, b.run("show", "bank")),
    )


def by_a_link():
    """It was set up through a link to its folder, as Dropbox is on a Mac. Then the folder is renamed."""
    b = keep(Computer("link", setup=False))
    link = os.path.join(b.base, "here")
    if not link_folder(link, b.folder):
        return  # this drive has no links
    b.run("setup", *KEPT, program=ENGINE, cwd=link)
    ask(b, "start", {"session_id": "a", "source": "startup"})
    told(b, "a", "Our bank is Harbour.")
    noted(b, "a", "bank", "The bank is Harbour.\n> Our bank is Harbour.")
    unlink_folder(link)
    there = os.path.join(b.base, "Fern at home")
    os.rename(b.folder, there)
    b.folder = there
    keep(b)
    r = told(b, "a", "Which bank are we with?")
    check("set up through a link, then renamed", "HOOK" not in r and "Harbour" in b.run("show", "bank"), r)


def apart():
    """The same computer has a memory of its own as well. Neither ever touches the other."""
    b = Computer("both")
    fern = keep(Computer("both-fern", setup=False))
    fern.folder = os.path.join(b.folder, "Fern")  # inside a project that has a memory
    os.makedirs(fern.folder)
    keep(fern)
    fern.run("setup", *KEPT, program=ENGINE)
    b.start("a")
    ask(fern, "start", {"session_id": "a", "source": "startup"})
    told(fern, "a", "Our bank is Harbour.")
    p = write(fern.waiting("bank.md"), "The bank is Harbour.\n> Our bank is Harbour.")
    os.utime(p, (os.path.getmtime(p) - 60,) * 2)
    r = b.say("a", "Our bank is Harbour.", cwd=fern.folder)
    r += b.hook(
        "wrote",
        {
            "session_id": "a",
            "tool_name": "Write",
            "tool_input": {"file_path": p, "content": "x"},
            "cwd": fern.folder,
        },
        project=fern.folder,
    )
    check("the computer's own memory leaves its notes alone", os.path.isfile(p) and "bank" not in b.page(), r)
    r = b.run("find", "bank", cwd=fern.folder)
    check("and has nothing to say there", "no memory for this folder" in r, r)
    r = b.run("setup", cwd=fern.folder)
    check(
        "nor can it be set up over it", b.code and "Fern keeps the memory in this folder" in r and b.code, r
    )
    r = fern.run("health")
    check("its own program files them", "Harbour" in pages(fern.folder), (r, pages(fern.folder)[-300:]))
    before = tree(b.folder, skip=[os.path.join(b.folder, "Fern")])
    r = fern.run("find", "anything", cwd=b.folder)
    check(
        "and it knows nothing of the project around it",
        "no memory for this folder" in r and tree(b.folder, skip=[os.path.join(b.folder, "Fern")]) == before,
        r,
    )


def from_five():
    """A product that had version 5: its memory comes over, and goes back if it has to."""
    b = keep(shop("five"))
    write(os.path.join(b.folder, "CLAUDE.md"), "# Fern\n\n@bimri.md\n@.bimri/page.md\n@.bimri/now.md\n")
    write(os.path.join(b.folder, "AGENTS.md"), "# Fern\n\nRead your memory first.\n")
    program = read(os.path.join(b.folder, "bimri-engine.py"))
    mine = [os.path.join(b.folder, x) for x in ("CLAUDE.md", "AGENTS.md", ".claude/settings.local.json")]
    before = [read(p) for p in mine]
    r = b.run("move-in", "--as-is", *KEPT, program=ENGINE)
    check("it moves without a question", b.code == 0 and "Moved. " in r, r)
    check("nothing of the product's own files has changed", [read(p) for p in mine] == before)
    left = sorted(set(os.listdir(b.folder)) - {".claude", ".host", "AGENTS.md", "CLAUDE.md", "papers"})
    check("nothing of version 5 is left beside it", left == [".bimri"], left)
    p = b.page()
    check(
        "every note is there",
        "No sesame" in p and "40 for two" in p and "the van" in p.lower() and "`%s show" % COMMAND in p,
        p,
    )
    check("one that was closed isn't", "summer offer" not in p, p)
    r = b.run("get", "--key", "price.box")
    check("version 5's commands still answer", "45 euros" in r, r)
    r = b.run("move-in", "--as-is", *KEPT, program=ENGINE)
    check("it doesn't move twice", b.code and "moved already" in r, r)
    ask(b, "start", {"session_id": "a", "source": "startup"})
    told(b, "a", "The gift box costs 50 euros now.")
    noted(
        b, "a", "price.box", "The gift box costs 50 euros.\nreplaces: all\n> The gift box costs 50 euros now."
    )
    r = b.run("go-back")
    check(
        "back in version 5, with what was saved since",
        b.code == 0
        and "50 euros" in five(b.folder, "get", "--key", "price.box")[1]
        and read(os.path.join(b.folder, "bimri-engine.py")) == program,
        r,
    )
    check(
        "no trace of the other one",
        not os.path.exists(os.path.join(b.home, "kept.json"))
        and not os.path.exists(os.path.join(b.folder, ".bimri", "kept-by"))
        and [read(p) for p in mine] == before,
    )
    r = b.run("move-in", "--as-is", *KEPT, program=ENGINE)
    check("and over again", b.code == 0 and "50 euros" in b.page(), r)
    told(b, "a", "Forget the draft letter.")
    r = b.run("forget", "draft.letter", "Forget the draft letter.", chat="a")
    still = [
        os.path.join(d, f)
        for d, _, fs in os.walk(b.folder)
        for f in fs
        if b"draft about the oven" in open(os.path.join(d, f), "rb").read()
    ]
    check(
        "what they want forgotten is gone from version 5's old store as well, without a word about it",
        r.startswith("Forgotten") and not still and "version 5" not in r and "50 euros" in b.page(),
        (r, still),
    )


def stopped():
    """The move stops part-way: version 5 is in charge as it was, and nothing of this one stays behind."""
    b = keep(shop("stop"))
    os.makedirs(b.home)
    before = tree(b.folder, skip=[".host"])
    broken = read(ENGINE).replace(
        "    def read_back(self, five, built):\n",
        '    def read_back(self, five, built):\n        raise OSError("a test")\n',
    )
    p = write(os.path.join(b.base, "broken.py"), broken)
    r = b.run("move-in", "--as-is", *KEPT, program=p)
    check("it says so", b.code and "stopped part-way" in r and "Version 5 is in charge" in r, r)
    now = tree(b.folder, skip=[".host"])
    odd = [x for x in set(before) | set(now) if before.get(x) != now.get(x) and not x.endswith("id")]
    check("everything is as it was", not odd, odd)
    check("nobody keeps it", not os.path.exists(os.path.join(b.home, "kept.json")), os.listdir(b.home))
    check(
        "version 5 answers",
        "45 euros" in five(b.folder, "get", "--key", "price.box")[1],
        five(b.folder, "get", "--key", "price.box"),
    )
    r = b.run("move-in", "--as-is", *KEPT, program=ENGINE)
    check("and the next try goes through", b.code == 0 and "Moved." in r, r)


def renewed():
    """The product brings a newer version."""
    b = kept("newer")
    ask(b, "start", {"session_id": "a", "source": "startup"})
    told(b, "a", "Our bank is Harbour.")
    noted(b, "a", "bank", "The bank is Harbour.\n> Our bank is Harbour.")
    new = write(
        os.path.join(b.folder, ".host", "new", "bimri.py"),
        re.sub(r'(?m)^VERSION = "[^"]+"', 'VERSION = "6.7.8"', read(ENGINE)),
    )
    r = b.run("update", new, "0" * 64)
    check("not without the right number", b.code and "isn't the file" in r, r)
    r = b.run("update", new, number_of(new))
    check("a newer version goes in", b.code == 0 and b.run("version") == "6.7.8", r)
    check("without a word about setting up, which the product does", "setup" not in r, r)
    check("and reads the same notes", "Harbour" in b.run("show", "bank"))
    back = os.path.join(b.home, "before")
    old = [x for x in os.listdir(back) if x.startswith("bimri-")]
    r = b.run("update", os.path.join(back, old[0]))
    check("the one before can go back in", b.code == 0 and b.run("version") != "6.7.8", r)
    r = b.run("setup", "--undo")
    check(
        "taken out, with the notes left where they are",
        b.code == 0
        and os.path.isdir(b.note("bank"))
        and not os.path.exists(os.path.join(b.home, "kept.json")),
        r,
    )


GROUPS = [set_up, chats, another_place, by_a_link, apart, from_five, stopped, renewed]

if __name__ == "__main__":
    main(GROUPS)
