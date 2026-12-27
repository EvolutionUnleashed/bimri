"""What the memory comes to understand about how the owner and their agents work together: when its lines stand beside a
message, how a chat is read back, what may go in, and how the owner settles one."""
import json
import os
import random
import re
import time
from unittest.mock import patch

from helpers import Computer, check, in_days, main, read, write

DAY = 86400
SAME = "You ask for a few words, and I write you a whole page."
PLAIN = "You're calm with your customers, and I shout at them."


def lines_of(sentence, **other):
    p = dict(
        sentence=sentence,
        when="something short is asked for",
        only="",
        pull="More of it feels like more care.",
        move="Count the words, and take out what they didn't ask for",
        keep="what has to be in it",
        stops="they ask for all of it",
    )
    p.update(id=re.sub(r"\W+", "", sentence)[-6:], agreed=0, raised=0)
    p["from"] = [dict(at=int(time.time()) - 9 * DAY, chat="old", app="claude", did="wrote a long one", words="just the one line", note="", project="p")]
    return dict(p, **other)


def patterns_on_it(b, *ps, **state):
    """As if earlier look backs had put them there."""
    m, mem = b.memory()
    st = dict(m.kept_patterns(mem), patterns=list(ps), told=True, **state)
    os.makedirs(m.patterns_folder(mem), exist_ok=True)
    m.write_json(m.patterns_file(mem), st)
    return m, mem


def state_of(b):
    m, mem = b.memory()
    return m.kept_patterns(mem)


class ClaudeRecord:
    """Claude Code's own record of a chat, line by line."""

    def __init__(self, b, chat):
        name = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(b.folder))
        self.path = os.path.join(b.claude, "projects", name, chat + ".jsonl")
        self.folder = b.folder
        self.lines = []

    def add(self, who, text, days, **more):
        at = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - days * DAY + len(self.lines)))
        content = [{"type": "text", "text": text}] if who == "assistant" else text
        d = dict(type=who, timestamp=at, cwd=self.folder, message=dict(role=who, content=content))
        self.lines.append(json.dumps(dict(d, **more)))
        write(self.path, "\n".join(self.lines) + "\n")
        os.utime(self.path, (time.time() - days * DAY,) * 2)
        return self


def beside():
    """When the lines stand beside a message, and when they keep quiet."""
    b = Computer("beside")
    check("setting up says what it does, and how to stop it", "looks back over how the two of you" in b.setup and "patterns off" in b.setup, b.setup)
    b.start("c")
    r = b.say("c", "Write the poster for Saturday's open day.")
    check("with no patterns there are no lines", "First move" not in r, r)
    check("and it isn't said again", "patterns off" not in r, r)
    patterns_on_it(b)
    m, mem = b.memory()
    m.change_patterns(mem, lambda st: st.update(told=False))
    r = b.say("c1", "Write the menu for May.")
    check("whoever only updated hears it with the first message", "patterns off" in r, r)
    check("and that once", "patterns off" not in b.say("c2", "Write the menu for June."), r)
    m, mem = patterns_on_it(b, lines_of(SAME), lines_of(PLAIN))
    r = b.say("d", "Write a line for the open day poster.")
    check("a job starts with the lines", SAME in r and "First move: Count the words" in r and PLAIN in r, r)
    check("where it stops goes with it", "Stops at: they ask for all of it." in r, r)
    check("what the pull is and where it came from stay on the page", "more care" not in r and "just the one line" not in r, r)
    check("the agent isn't told to raise one at the start", m.engine_command() + " patterns said" not in r, r)
    r = b.say("d", "That's far too long. I only wanted a line.")
    check("they come back on it, and the lines are there again", SAME in r, r)
    check("one hunch may be raised then", "patterns said" in r, r)
    check("and one more case isn't a new rule", "already understand" in r, r)
    r = b.say("d", "Better. Now the same for the window.")
    check("then the chat is left alone", SAME not in r, r)
    for i in range(8):
        b.say("d", "And the back of leaflet number %d needs our address on it." % i)
    r = b.say("d", "The one for the school gets the older logo.")
    check("until ten more messages have gone by", SAME in r, r)
    b.start("d", source="compact")
    r = b.start("d", source="compact")
    check("after a squeeze they are there at once", SAME in r, r)
    r = b.say("q", "What time do we open on Sundays?")
    check("a plain question gets no lines", SAME not in r, r)
    r = b.say("q", "Then write that on the door sign.")
    check("the first job after it does", SAME in r and "First move" in r, r)
    r = b.say("g", "Put it live.")
    check("a go-ahead gets none", SAME not in r, r)
    r = b.say("w", "What have you learned about how we work?")
    check("asked what it has learned, the agent hears where that is", "bimri.py patterns`" in r.replace('"', "") and SAME not in r, r)
    r = b.say("w1", "Which patterns do we have for the curtains?")
    check("and with other patterns it doesn't", "patterns`" not in r.replace('"', ""), r)
    r = b.say("s", "Write the poster.", BIMRI_TYPED="", CLAUDE_CODE_ENTRYPOINT="sdk-cli")
    check("a run nobody is typing in gets none", SAME not in r, r)
    many = [lines_of("You say %d, and I hear something else in it." % i, move="x " * 120, id="m%d" % i) for i in range(7)]
    patterns_on_it(b, *many)
    r = b.say("full", "Write the flyer.")
    check("all of it stays under what the apps let through", len(r) < 10000, len(r))
    check("the first ones are the ones that stay", "You say 0" in r, r)


def switched():
    """Off for a project and off everywhere, both ways."""
    b = Computer("switched")
    other = b.folder_beside("garden")
    patterns_on_it(b, lines_of(SAME))
    b.start("c")
    b.run("patterns", "off", "here")
    check("off here means no lines here", SAME not in b.say("c", "Change the poster."), "")
    r = b.say("o", "Change the poster.", cwd=other, project=other)
    check("and the other project still has them", SAME in r, r)
    m, mem = b.memory()
    check("nor are its chats read back", mem.id not in m.projects_read(mem, m.kept_patterns(mem)), "")
    r = b.run("patterns", "off")
    check("off everywhere says so", "every project" in r, r)
    check("and is", SAME not in b.say("o2", "Change the poster.", cwd=other, project=other), "")
    b.run("patterns", "on")
    check("on again leaves this project's own switch alone", SAME not in b.say("c3", "Change the poster."), "")
    b.run("patterns", "on", "here")
    check("until that is on as well", SAME in b.say("c4", "Change the poster."), "")
    r = b.run("setup", "--undo", cwd=other)
    check("taking it out of one project says nothing about them", "how the two of them work" not in r, r)
    r = b.run("setup", "--undo")
    check("taking it out of the last one says where they are", os.path.join(b.home, "patterns") in r, r)


def a_part_of_it():
    """A client's folder that is only a part of the project. Switched off in there, it would hit all of the project."""
    b = Computer("part")
    m, mem = b.memory()
    nova = os.path.join(b.folder, "clients", "nova")
    os.makedirs(nova)
    patterns_on_it(b, lines_of(SAME))
    slashes = lambda p: p.replace("\\", "/")
    before = state_of(b)
    b.start("c", cwd=nova, project=nova)
    for act in ("off", "on"):
        r = b.run("patterns", act, "here", cwd=nova, chat="c")
        named = re.search(r"Nothing was changed\. (.+) is part of (.+) and has no memory of its own", r)
        well = named and os.path.samefile(named.group(1), nova) and os.path.samefile(named.group(2), b.folder)
        check("said in there, it changes nothing and says why (%s)" % act, well and state_of(b) == before, r)
        check("and what would do it for that folder alone", ("setup --own" in r) == (act == "off"), r)
    r = b.run("patterns", "off", "here", "--in", nova)
    check("the same when the agent only names the folder", "Nothing was changed" in r and state_of(b) == before, r)
    tree = os.path.join(b.folder, ".claude", "worktrees", "june")
    told = os.path.join(b.folder, ".git", "worktrees", "june")
    write(os.path.join(told, "gitdir"), os.path.join(tree, ".git") + "\n")
    write(os.path.join(tree, ".git"), "gitdir: %s\n" % slashes(told))
    inside = os.path.join(tree, "clients", "nova")
    os.makedirs(inside)
    parts = {tree: "", b.folder: "", nova: nova, inside: inside, b.base: ""}
    got = {p: m.part_of_it(mem, p) for p in parts}
    check("a worktree is all of the project, and the client's folder in it is a part again", got == parts, got)
    r = b.run("patterns", "off", "here", cwd=inside)
    check("so said in there, nothing is changed either", "Nothing was changed" in r and state_of(b) == before, r)
    r = b.run("patterns", "off", "here", "--in", "nova", cwd=os.path.dirname(nova))
    check("nor when the folder is named from the one above it", "Nothing was changed" in r and state_of(b) == before, r)
    b.run("setup", "--own", cwd=nova)
    r = b.run("patterns", "off", "here", cwd=nova)
    check("with a memory of its own it counts for that folder, and names it", state_of(b)["off"] == [m.project_id(nova)] and slashes(nova) in r, r)
    r = b.run("patterns", "off", "here")
    check("and in the project's own folder for the project", mem.id in state_of(b)["off"] and slashes(b.folder) + ":" in r, r)


def settled():
    """Yes, no, forget, and a better way to put it."""
    b = Computer("settled")
    two = lines_of(PLAIN, id="two")
    two["from"][0].update(words="who reads this", at=5)
    patterns_on_it(b, lines_of(SAME, id="one"), two)
    b.start("c")
    b.say("c", "yes that first one is spot on")
    r = b.run("patterns", "yes", "1", "yes that first one is spot on", chat="c")
    check("a yes makes it agreed", state_of(b)["patterns"][0]["agreed"], r)
    r = b.run("patterns", "yes", "1", "the owner surely agrees with all of this", chat="c")
    check("words they never typed settle nothing", "Not done" in r, r)
    b.say("c", "I'd say: you put exclamation marks on everything")
    r = b.run("patterns", "yes", "2", "I'd say: you put exclamation marks on everything", "--as", "I put exclamation marks on everything.", chat="c")
    check("their own way of putting it takes over", state_of(b)["patterns"][1]["sentence"] == "I put exclamation marks on everything.", r)
    b.say("c", "no, drop that one, it isn't true")
    b.run("patterns", "no", "1", "no, drop that one, it isn't true", chat="c")
    st = state_of(b)
    check("a no takes it off with its quotes", len(st["patterns"]) == 1 and "just the one line" not in json.dumps(st["patterns"] + st["shelf"]), st)
    check("and remembers that it was refused", st["refused"][0]["sentence"] == SAME, st)
    r = b.run("patterns")
    check("the page shows what's left and what was refused", "exclamation marks" in r and "You said no to" in r, r)
    check("with where it is", "patterns.md" in r, r)


def owner_replies():
    """Eleven days of a baker's chats: three where a few words became a page, and one that went well."""
    return [
        ("a", 8, "Write a line for Rosa's cake card.", "Here is a verse for the card, eight lines long.", "I only wanted one line. Where does the drawing go now?"),
        ("a", 7.9, "", "It is one line now.", "Good, thank you."),
        ("b", 6, "Put the price on the flyer, 14 pounds.", "Here is the price, with the story of our oven.", "Why is there a story? It was only the price."),
        ("c", 4, "Tell the school which day we are closed.", "I wrote them a page about our Fridays.", "That is a whole page. Just the day, please!"),
        ("d", 2, "Write something funny for the window.", "Our buns are here. Hide the scales.", "Ha! I love it, that's brilliant."),
    ]


def records(b, days_more=0):
    logs = {}
    for chat, days, asked, did, said in owner_replies():
        log = logs.setdefault(chat, ClaudeRecord(b, "00000000-0000-0000-0000-00000000000" + chat))
        if asked:
            log.add("user", asked, days + days_more, origin={"kind": "human"})
        log.add("assistant", did, days + days_more)
        log.add("user", said, days + days_more, origin={"kind": "human"})
    return logs


NEW_ONE = """**You ask for a few words, and I write a whole page.**
Comes up when: something short is asked for.
The pull: more of it feels like more care.
First move: count the words and take out what they didn't ask for.
Keep: what has to be in it.
Where it stops: when they ask for all of it.
From: %s

Can't explain yet
- 4 days ago, wrote a window sign: "Hide nothing"

The order
You ask for a few words, and I write a whole page.
"""


def quotes(sep="; ", third="Just the day, please"):
    d = lambda n: "%d %s" % (in_days(-n).day, in_days(-n).strftime("%b"))
    rows = ((8, "wrote a verse for the card", "I only wanted one line"), (6, "put a story on the flyer", "It was only the price"), (4, "wrote a page about Fridays", third))
    return sep.join('%s, %s, "%s"' % (d(n), did, words) for n, did, words in rows)


def looking_back():
    """From their replies to a pattern, and what isn't let in."""
    b = Computer("looking")
    records(b)
    b.start("now")
    m, mem = b.memory()
    os.makedirs(m.patterns_folder(mem), exist_ok=True)
    first = m.LookBack(mem, "claude")
    text = first.text(kind="first")
    check("the first day reads what is there", "I only wanted one line" in text and "that's brilliant" in text, text[-3000:])
    check("with what the agent had said before it", "Here is a verse for the card, eight lines long." in text, "")
    os.remove(m.patterns_file(mem, "job.json"))
    m, mem = patterns_on_it(b, last={"claude": int(time.time()) - 12 * DAY}, wide={"claude": int(time.time())})
    r = b.run("lookback", "--app", "claude")
    # none of these chats was opened with the memory there, so a near look back has nothing of them
    check("a look back only reads chats the memory was in", "I only wanted" not in r, r[-800:])
    patterns_on_it(b, last={"claude": int(time.time()) - 12 * DAY})  # it had nothing to read, and that counted as one
    for chat in "abcd":  # through the hook, as it really happens: what it keeps about a chat is named without the dashes
        b.say("00000000-0000-0000-0000-00000000000" + chat, "Write a line for the open day poster.")
    r = b.run("lookback", "--app", "claude")
    check("and then it reads those", "I only wanted one line" in r and "Hide the scales" in r, r[-1500:])
    check("newest things have their day", re.search(r"\[\d+\] \d+ [A-Z][a-z]{2}( \d{4})?, chat \d", r), r[-1500:])

    def hand_in(text):
        return b.drop("now", "look-back", text)

    r = hand_in(NEW_ONE % quotes(third="Never touch my letters again"))
    check("words they didn't say send it back", "aren't in the replies" in r and not state_of(b)["patterns"], r)
    r = hand_in(NEW_ONE % quotes(sep=" \u00b7 "))
    st = state_of(b)
    check("three real replies from two days make one", len(st["patterns"]) == 1 and "1 new" in r, r)
    check("with all three under it, however they were set apart", len(st["patterns"][0]["from"]) == 3, st["patterns"])
    check("and `lookback done` says so", "It's in" in b.run("lookback", "done"), "")
    check("as a hunch", not st["patterns"][0]["agreed"], st["patterns"])
    check("and the owner isn't bothered with it", "needs no mention" in r, r)
    check("the file is gone from the way in", not os.path.exists(b.waiting("look-back.md")), "")
    check("nothing of it became a note", not b.live(), b.live())
    check("the count starts again", m.replies_since(mem, "claude") == 0, m.replies_since(mem, "claude"))


def held_back():
    """The plain checks, straight on what a helper hands in."""
    b = Computer("held")
    m, mem = patterns_on_it(b, lines_of(SAME, id="one", agreed=1), last={"claude": 1})
    now = int(time.time())
    row = lambda i, days, chat, w: dict(at=now - days * DAY + i, chat=chat, app="claude", words=w, asked="x", asked_at=1, did="y", files=[], had=[])
    replies = [row(1, 8, "a", "I only wanted one line"), row(2, 6, "b", "It was only the price"), row(3, 4, "c", "Just the day, please")]

    def hand_in(text, tries=0, kind="near", more=()):
        j = dict(at=now, app="claude", kind=kind, tries=tries, second=False, counted=3, replies=replies + list(more))
        m.write_json(m.patterns_file(mem, "job.json"), j)
        return m.LookBack(mem, "claude").file(text)

    r = hand_in(NEW_ONE % quotes())
    check("an agreed one can't come back in other words", "letter for letter" in r and len(state_of(b)["patterns"]) == 1, r)
    patterns_on_it(b, last={"claude": 1}, refused=[{"sentence": SAME, "at": 1}])
    r = hand_in(NEW_ONE % quotes())
    check("nor one they said no to", "said no" in r and not state_of(b)["patterns"], r)
    patterns_on_it(b, last={"claude": 1}, refused=[])
    r = hand_in((NEW_ONE % quotes()).replace("Keep: what has to be in it.\n", ""))
    check("a line that's missing is named", '"Keep"' in r, r)
    r = hand_in(NEW_ONE.replace("more care.", "more care. " + "And more. " * 80) % quotes())
    check("so is one that's too long", "under 800" in r, r)
    r = hand_in(NEW_ONE % quotes(third="Never touch my letters again"), tries=1)
    check("two real replies aren't enough for a new one", "at least three" in r and not state_of(b)["patterns"], r)
    hand_in(NEW_ONE % quotes())
    check("and three are", len(state_of(b)["patterns"]) == 1, state_of(b))
    m.write_json(m.patterns_file(mem), dict(state_of(b), patterns=[], shelf=[row(0, 20, "z", "Leave my letters alone, thanks")]))
    hand_in(NEW_ONE % quotes(third="Leave my letters alone"))
    st = state_of(b)
    check("what was put aside weeks ago can hold a new one up", len(st["patterns"]) == 1 and len(st["patterns"][0]["from"]) == 3, st)
    full = [lines_of("You say %s, and I do something else." % w, id=w, agreed=1) for w in "red green blue white black pink grey".split()]
    weak = lines_of(PLAIN, id="weak")
    weak["from"][0]["words"] = "who reads this"
    patterns_on_it(b, *full[:6], weak, last={"claude": 1})
    hand_in(NEW_ONE % quotes())
    names = [p["sentence"] for p in state_of(b)["patterns"]]
    check("seven is the most, and a hunch makes room", len(names) == 7 and PLAIN not in names and any("a whole page" in x for x in names), names)
    check("what one was let go for is kept to one side", "let go" in json.dumps(state_of(b)["shelf"]), state_of(b)["shelf"])
    patterns_on_it(b, *full, last={"claude": 1})
    hand_in(NEW_ONE % quotes())
    names = {p["sentence"] for p in state_of(b)["patterns"]}
    check("and with seven agreed ones nothing new goes in", names == {p["sentence"] for p in full}, names)


def laid_out():
    """What a pattern rests on is read in every layout an agent may write it in, and never half of it."""
    b = Computer("laid-out")
    m, mem = patterns_on_it(b, last={"claude": 1})
    rows = (
        ("23 Dec", "wrote a verse for the card", "I only wanted one line"),
        ("25 Dec", "put a story on the flyer", "It was only the price"),
        ("27 Dec", "wrote a page about Fridays", "Just the day, please"),
    )
    each = lambda way='%s, %s, "%s"': [way % r for r in rows]
    on_lines = lambda way='%s, %s, "%s"': "\n" + "\n".join(each(way))
    for name, text in (
        ("one after the other", "; ".join(each())),
        ("with dots between them", " \u00b7 ".join(each())),
        ("with nothing between them", " ".join(each())),
        ("a line each", on_lines()),
        ("a line each, the first beside the word", "\n".join(each())),
        ("with empty lines between them", "\n" + "\n\n".join(each())),
        ("with a dash", on_lines('- %s, %s, "%s"')),
        ("with a number", "\n" + "\n".join("%d. %s" % (i + 1, x) for i, x in enumerate(each()))),
        ("the day in bold", on_lines('- **%s**, %s, "%s"')),
        ("the day and its colon in bold", on_lines('**%s:** %s: "%s"')),
        ("the day between brackets", on_lines('(%s) %s, "%s"')),
        ("the day with its year, as they read it in January", on_lines('%s 2026, %s, "%s"')),
        ("the weekday too", on_lines('Wed %s, %s: "%s"')),
        ("with long dashes", on_lines("%s \u2014 %s \u2014 \u201c%s\u201d")),
        ("the app too", on_lines('%s in Claude Code, %s, "%s"')),
        ("in a table", on_lines('| %s | %s | "%s" |')),
    ):
        got = m.read_look_back(NEW_ONE % text)[0][0]["from"]
        check(name, [x[:2] for x in got] == [r[1:] for r in rows], got)
    got = m.read_look_back(NEW_ONE % on_lines('%s, %s, "%s" (went right)'))[0][0]["from"]
    check("what came of it stays with its own", [x[2] for x in got] == ["went right"] * 3, got)
    got = m.read_look_back(NEW_ONE % '\n23 Dec, wrote a verse\n25 Dec, put a story on the flyer, "It was only the price"')[0][0]["from"]
    check("one without their words doesn't take the next one's", [x[:2] for x in got] == [rows[1][1:]], got)

    now = int(time.time())
    row = lambda i, days, chat, w: dict(at=now - days * DAY + i, chat=chat, app="claude", words=w, asked="x", asked_at=1, did="y", files=[], had=[])
    replies = [row(1, 8, "a", "I only wanted one line"), row(2, 6, "b", "It was only the price"), row(3, 4, "c", "Just the day, please")]

    def hand_in(text, tries=0):
        j = dict(at=now, app="claude", kind="near", tries=tries, second=False, counted=3, replies=replies)
        m.write_json(m.patterns_file(mem, "job.json"), j)
        return m.LookBack(mem, "claude").file(text)

    r = hand_in(NEW_ONE % "three replies, as you saw")
    check("when none can be read, the agent hears how to write one", "none could be read" in r and "14 Dec, what I'd done" in r, r)
    r = hand_in(NEW_ONE % quotes(sep="\n"))
    st = state_of(b)["patterns"]
    check("a line each, it goes in at the first try, with all of them", "1 new" in r and len(st[0]["from"]) == 3, (r, st))
    hand_in(NEW_ONE.replace("count the words", "count the words first") % "the same as before", tries=1)
    st = state_of(b)["patterns"]
    check("one that's made better keeps what it rests on", "first" in st[0]["move"] and len(st[0]["from"]) == 3, st)
    for _ in range(2):
        hand_in(NEW_ONE % quotes().replace(", wrote", " in Claude Code, wrote"))
    st = state_of(b)["patterns"]
    check("and the app's name never gets into what was done", [q["did"][:5] for q in st[0]["from"]] == ["wrote", "put a", "wrote"], st)

    patterns_on_it(b, lines_of(PLAIN, id="one", agreed=1), last={"claude": 1})
    loud = "**%s**\nComes up when: a letter goes out.\nFirst move: take the loudest word out.\nKeep: how calm they are.\nWhere it stops: the last day of a sale.\nFrom: as before.\n\n"
    r = hand_in(loud % PLAIN + NEW_ONE.replace("page.**", "page.** (new)") % quotes())
    st = {p["sentence"]: p for p in state_of(b)["patterns"]}
    check("a new one never writes over the one above it", len(st) == 2 and "loudest" in st[PLAIN]["move"], (r, st))
    check("nor takes away what that one rests on", st[PLAIN]["agreed"] and len(st[PLAIN]["from"]) == 1, st)
    r = hand_in(loud % PLAIN + (NEW_ONE % quotes()).replace("**You ask for a few words, and I write a whole page.**\n", ""))
    check("and one without its sentence is sent back", "no sentence I can find" in r, r)
    r = hand_in("Can't explain yet\n\nThe order\n")
    check("nothing new is an answer too", "0 changed, 0 new" in r and len(state_of(b)["patterns"]) == 2, r)


def dressed_up():
    """Agents put a heading, a number or bold letters round things. Whatever they choose, the two patterns come out
    whole, each with its own lines and nothing of the other's."""
    b = Computer("dressed-up")
    m, mem = b.memory()
    one = """**%s**
Comes up when: something short is asked for
The pull: more of it feels like more care
First move: count the words
Keep: what has to be in it
Where it stops: when they ask for all of it
From: 23 Dec, wrote a verse, "I only wanted one line"; 25 Dec, put a story on it, "It was only the price"
"""
    end = """
Can't explain yet
- 14 Dec, wrote a sign: "Hide nothing"

The order
%s
%s
"""
    whole = "\n".join((one % SAME, one % PLAIN, end % (SAME, PLAIN)))
    lines = ("something short is asked for", "count the words", "what has to be in it", "when they ask for all of it")

    def read_as(text):
        found, aside, order = m.read_look_back(text)
        return [p["sentence"] for p in found], [[p.get(k) for k in ("when", "move", "keep", "stops")] for p in found], [len(p["from"]) for p in found], len(aside), order

    right = ([SAME, PLAIN], [list(lines)] * 2, [2, 2], 1, [SAME, PLAIN])
    named = lambda way, text=whole: re.sub(r"(?m)^(Comes up when|The pull|First move|Keep|Where it stops|From): ", way, text)
    round_it = lambda way, text=whole: re.sub(r"(?m)^\*\*(.+)\*\*$", way, text)
    for name, text in (
        ("as it was asked for", whole),
        ("numbered", whole.replace("**You ask", "1. **You ask").replace("**You're", "2. **You're")),
        ("the number in bold too", whole.replace("**You ask", "**1. You ask").replace("**You're", "**2. You're")),
        ("as headings", round_it(r"### \1")),
        ("as headings in bold", round_it(r"## **\1**")),
        ("without bold letters", round_it(r"\1")),
        ("between quotes", round_it('**\u201c\\1\u201d**')),
        ("marked as new", round_it(r"**\1** (new)")),
        ("with the words it was described in", round_it(r"**The sentence.** \1")),
        ("under a heading each", round_it("### Pattern 1\n**\\1**")),
        ("an empty line after it", round_it("**\\1**\n")),
        ("over two lines", whole.replace("words, and I write", "words,\nand I write", 1).replace("customers, and I", "customers,\nand I", 1)),
        ("its lines in bold", named(r"**\1:** ")),
        ("its lines with a dash, in bold", named(r"- **\1**: ")),
        ("its lines in italics", named(r"*\1:* ")),
        ("its lines with a long dash", named("\\1 \u2014 ")),
        ("all of it quoted", re.sub(r"(?m)^(?=.)", "> ", whole)),
        ("the last two parts as headings", whole.replace("Can't explain", "## Can't explain").replace("The order", "## The order, the most useful one first")),
        ("the last two parts in bold", whole.replace("Can't explain yet", "**Can\u2019t explain yet:**").replace("The order", "**The order:**")),
        ("the order numbered, in bold", whole.replace("\n%s\n%s\n" % (SAME, PLAIN), "\n1. **%s** (agreed)\n2. **%s**\n" % (SAME, PLAIN))),
        ("Windows line ends", whole.replace("\n", "\r\n")),
        ("words before and after", "Here is what I found.\n\n" + whole + "\n---\n"),
        ("a line that goes on with the order", whole.replace("The pull: more of it feels", "The pull: keeping\nthe order, as they gave it, feels")),
    ):
        got = read_as(text)
        check(name, got == right, [(x, y) for x, y in zip(got, right) if x != y])

    got = read_as(whole.replace("**%s**\n" % PLAIN, ""))
    check("lines without a sentence never go over the pattern before", got[:3] == ([SAME], [list(lines)], [2]), got)
    got = read_as(whole.replace("Can't explain yet", "## Left over"))
    check("what's under another heading is no part of the one above", got[2] == [2, 2], got)
    for name, sentence in (
        ("a sentence that ends on a quoted word keeps it whole", 'You ask "why", and I answer "how"'),
        ("a number and a quote in one don't make it a source", 'You ask for 10 words, and I say "a hundred" is better.'),
        ("nor does a date", "You tell me 14 March matters, and I write as if it didn't."),
        ("one in another language", "Du bittest um ein Wort, und ich schreibe eine Seite."),
    ):
        got = read_as(whole.replace(SAME, sentence))
        check(name, got[0][0] == sentence and got[4][0] == sentence and got[1:4] == right[1:4], got)
    got = read_as(whole.replace("**\nComes", "**\nIt's what you meant when you said I overdo it.\nComes"))
    check("a line that explains it doesn't take its place", got == right, got)
    for name, way in (("German", "%s, %s, \u201e%s\u201c; "), ("French", "%s, %s, \u00ab %s \u00bb ; "), ("Japanese", "%s, %s, \u300c%s\u300d; ")):
        rows = way % ("23. Dez" if name == "German" else "23 Dec", "a verse", "one line") + way % ("25 d\u00e9c", "a story", "the price")
        got = m.read_look_back(one % SAME + "\n" + (one % PLAIN).split("From:")[0] + "From: " + rows)[0][1]["from"]
        check("quote marks and days as they are in %s" % name, [x[:2] for x in got] == [("a verse", "one line"), ("a story", "the price")], got)

    nl = "\u00b6"  # where a line ends
    ways = [
        [y.replace(nl, "\n") for y in z.split("|")]
        for z in (
            "**%s**|1. **%s**|**1. %s**|### %s|## **%s**|%s|2) %s|**%s** (new)|**%s** \u2014 new|__%s__|**The sentence.** %s|> **%s**|### Pattern 1\u00b6**%s**|**%s**\u00b6",
            "%s: %s|**%s:** %s|**%s**: %s|*%s:* %s|- %s: %s|- **%s:** %s|   %s: %s|%s:\u00b6%s|%s \u2014 %s|> %s: %s|#### %s: %s",
            '%s, %s, "%s"; |%s, %s, "%s" |%s, %s, "%s"\u00b6|- %s, %s, "%s"\u00b6|- **%s**, %s, "%s"\u00b6|(%s) %s, "%s"\u00b6|%s 2026, %s, "%s"; |'
            'Wed %s, %s: "%s"\u00b6|* %s \u2014 %s \u2014 \u201c%s\u201d\u00b6|- **%s, %s, "%s"**\u00b6|%s, %s, "%s" (went right)\u00b6',
            "Can't explain yet|## Can't explain yet|**Can't explain yet:**|> Can't explain yet",
            "The order|## The order|**The order:**|## The order, most useful first",
            "%s|1. %s|- %s|1. **%s**|- %s (new)|> 2. %s",
        )
    ]
    from_ = [("23 Dec", "wrote a verse", "I only wanted one line"), ("25 Dec", "put a story on it", "It was only the price")]
    luck, wrong = random.Random(6), []
    for _ in range(1000):
        head, under_it, row, aside, order, each = [luck.choice(w) for w in ways]
        text = ""
        for sentence in (SAME, PLAIN):
            text += head % sentence + "\n" + "\n".join(under_it % x for x in zip(("Comes up when", "First move", "Keep", "Where it stops"), lines)) + "\n"
            text += under_it % ("From", "\n" * luck.randrange(2) + "".join(row % r for r in from_).strip()) + "\n" * luck.choice((1, 2))
        text += '%s\n- 14 Dec, wrote a sign: "Hide nothing"\n\n%s\n%s\n%s\n' % (aside, order, each % SAME, each % PLAIN)
        if read_as(text) != right:
            wrong.append((head, under_it, row, aside, order, each))
    check("nor in a thousand mixes of all that", not wrong, (len(wrong), wrong[:3]))

    began = time.time()
    m.read_look_back(one % SAME + "- 24 Dec" + " " * 6000 + 'wrote "a page" about it ' * 200)
    check("and no text makes it slow", time.time() - began < 20, time.time() - began)


def stale():
    """A piece of work they loved may be one they dropped later. The reply that says so is among the ones read."""
    b = Computer("stale")
    m, mem = b.memory()
    p = lines_of(PLAIN)
    p["from"][0].update(did="wrote the poem about Bertram", words="love it")
    now = int(time.time())
    row = lambda i, w: dict(at=now - 9000 + i, chat="c%d" % (i % 9), app="claude", words=w, asked="", asked_at=0, did="x", files=[], had=[])
    rs = [row(i, "That is brilliant, I love number %d!" % i if i % 2 else "This is rubbish, number %d!" % i) for i in range(200)]
    rs[77] = row(77, "Between us, I wasn't happy with the Bertram one and we won't use it.")
    names = m.names_a_pattern_rests_on({"patterns": [p]})
    got = m.pick_replies(rs, 60, names)
    check("the names its lines point at are known", "bertram" in {n[:7] for n in names}, names)
    check("it is one of the sixty", rs[77] in got and len(got) == 60, len(got))
    m.write_json(m.patterns_file(mem), dict(m.kept_patterns(mem), patterns=[lines_of(SAME), p]))
    text = "\n".join(m.LookBack(mem, "claude").parts(dict(kind="near", app="claude", at=now, replies=got)))
    check("and it says which pattern rests on that", "It names Bertram, and pattern 2 rests on that" in text, text[-1500:])
    look = m.LookBack(mem, "claude")
    j = dict(kind="near", app="claude", at=now, replies=got, tries=0, second=False, counted=60)
    m.write_json(m.patterns_file(mem, "job.json"), j)
    r = look.file("The order\n" + SAME + "\n" + PLAIN)
    check("the helper is told that they've turned against it", "still names Bertram" in r and "wasn't happy" in r, r)
    more = [dict(p["from"][0], did="wrote the May card", words=w, at=now - 8 * DAY) for w in ("made me laugh", "do that again")]
    m.write_json(m.patterns_file(mem), dict(m.kept_patterns(mem), patterns=[lines_of(SAME), dict(p, **{"from": p["from"] + more})]))
    r = look.file("The order\n" + SAME + "\n" + PLAIN)
    left = json.dumps(state_of(b)["patterns"])
    check("and if it leaves it there, that quote goes", "Bertram" not in left and "made me laugh" in left, r + left)
    q = dict(p["from"][0])
    shaky = dict(p, stops="it has to be exact. The Bertram poem did fine without. Prices are never a joke.", **{"from": [q, more[0]]})
    for agreed in (0, 1):
        m.write_json(m.patterns_file(mem), dict(m.kept_patterns(mem), patterns=[lines_of(SAME), dict(shaky, agreed=agreed)]))
        m.write_json(m.patterns_file(mem, "job.json"), dict(j, tries=1))
        look.file("The order\n" + SAME + "\n" + PLAIN)
        left = state_of(b)["patterns"]
        check("it's gone from the lines too", "Bertram" not in json.dumps(left), left)
        check("an agreed one stands, and a hunch with one quote left goes", len(left) == 1 + agreed, left)
    check("and the rest of that line stays", left[1]["stops"] == "it has to be exact. Prices are never a joke.", left)
    check("happy and unhappy ones are both there", all(sum(k in r["words"] for r in got) > 15 for k in ("brilliant", "rubbish")), "")


def who_typed():
    """A brief from another agent, a squeeze and an app's own words are never taken for the owner's."""
    b = Computer("typed")
    r = ClaudeRecord(b, "00000000-0000-0000-0000-0000000000ff")
    r.add("user", "Write the sign.", 1, origin={"kind": "human"})
    r.add("assistant", "Here it is.", 1)
    r.add("user", "From another chat: I hate the sign.", 1, origin={"kind": "peer"})
    r.add("user", "Written by a script: I hate it.", 1, promptSource="sdk")
    r.add("user", "This session is being continued from a previous conversation that ran out of room.", 1, isCompactSummary=True)
    r.add("user", "Lovely, thanks.", 1)
    m, mem = b.memory()
    got = [x["words"] for x in m.replies_in(r.path)]
    check("only what a person typed", got == ["Write the sign.", "Lovely, thanks."], got)


def codex_in_the_app():
    """On a Mac the app has Codex inside itself, so whoever has only the app can still have older chats read back."""
    b = Computer("in-the-app")
    m, mem = b.memory()
    all_users, own = (os.path.join(b.base, x, "Applications") for x in ("Macintosh HD", "somebody"))
    look = m.codex_in_a_mac_app
    where = lambda: look((all_users, own))
    check("no app, no Codex", where() == "", where())
    older = write(os.path.join(own, "Codex.app", "Contents", "Resources", "codex"), "the app from before July 2026")
    check("in the owner's own Applications", where() == older, where())
    newer = write(os.path.join(all_users, "ChatGPT.app", "Contents", "Resources", "codex"), "the app")
    check("and in everybody's", where() == newer, where())
    m.codex_program.cache_clear()
    with patch.object(m.sys, "platform", "darwin"), patch.object(m.shutil, "which", lambda name: None):
        with patch.object(m, "codex_in_a_mac_app", where):
            check("that is the one it asks for an older chat", m.codex_program() == newer, m.codex_program())
    m.codex_program.cache_clear()


def when_due():
    """Twenty replies and three days, or three weeks and five."""
    b = Computer("due")
    b.start("c")
    b.say("c", "Write the sign for the door.")
    m, mem = b.memory()

    def due(days, n, wide=None):
        st = dict(m.kept_patterns(mem), last={"claude": int(time.time() - days * DAY)}, told=True, asked={})
        st["wide"] = {"claude": int(time.time() - (wide or days) * DAY)}
        write(m.patterns_file(mem, "count-claude"), "." * n)
        return m.look_back_due(mem, st, "claude")

    check("not after two days, however busy", not due(2, 90), "")
    check("not with nineteen replies", not due(5, 19), "")
    check("with twenty and three days", due(3.1, 20) == "near", "")
    check("or five in three weeks", due(22, 5) == "near", "")
    check("once a month over everything", due(4, 60, wide=31) == "wide", "")
    left_alone = lambda app: dict(last={"claude": 1}, told=True, wide={}, since={}, asked=dict(app=app, tries=3, at=time.time() - 3 * 3600))
    write(m.patterns_file(mem, "count-claude"), "." * 25)
    check("an app that never does it isn't asked all day", not m.look_back_due(mem, left_alone("claude"), "claude"), "")
    check("and holds up no other", m.look_back_due(mem, left_alone("cowork"), "claude") == "near", "")
    patterns_on_it(b, last={"claude": int(time.time() - 4 * DAY)}, wide={"claude": int(time.time())})
    write(m.patterns_file(mem, "count-claude"), "." * 25)
    r = b.say("one", "Write the sign for the window.")
    check("the chat that starts a job is asked to do it", "lookback" in r, r)
    r = b.say("two", "Write the sign for the gate.")
    check("and no other one meanwhile", "lookback" not in r, r)


def erased():
    """What the owner has forgotten goes from here too."""
    b = Computer("erased")
    b.start("c")
    b.say("c", "My sister Petra owes us 300 pounds, never write that she only wanted the name")
    b.drop("c", "petra", "Petra owes 300 pounds.\n> My sister Petra owes us 300 pounds, never write that she only wanted the name")
    p = lines_of(SAME)
    p["from"].append(dict(p["from"][0], words="My sister Petra owes us 300 pounds"))
    patterns_on_it(b, p, shelf=[dict(p["from"][0], words="Petra owes us 300 pounds")])
    m, mem = b.memory()  # and in an app that keeps no record of its chats it was left for the next look back
    for said in ("My sister Petra owes us 300 pounds", "Fine.", "Lovely sign!"):
        m.leave_reaction(mem, "asked: a letter\ndid: wrote to them\nsaid: " + said, "cursor", "", "", mem.root)
    b.say("c", "forget what I said about Petra")
    r = b.run("forget", "petra", "forget what I said about Petra", chat="c")
    check("no pattern still quotes it", "Petra" not in json.dumps(state_of(b)), r)
    waiting = [x["words"] for x in json.loads(read(m.patterns_file(mem, "left.json")))]
    check("what waited for the next look back is gone, and nothing else with it", waiting == ["Fine.", "Lovely sign!"], waiting)
    left = [x for x in b.holding("300 pounds") if "claude-config" not in x]
    check("and nothing else here does", not left, left)


def on_their_pages():
    """In a folder that no app with hooks has been in the lines stand on the page itself. No hook looks at that page, so
    it's written the moment something changes, wherever that was."""
    b = Computer("their-pages")
    bakery = b.folder_beside("bakery")
    page = lambda: read(os.path.join(bakery, ".bimri", "page.md"))
    b.start("c")
    m, mem = b.memory()
    m.change_patterns(mem, lambda st: st.update(patterns=[lines_of(SAME, id="one"), lines_of(PLAIN, id="two")]))
    check("what is understood in one folder is on the page of the other", SAME in page() and PLAIN in page(), page())
    check("and not where a hook brings it", SAME not in b.page(), b.page())
    b.say("c", "No, that first one isn't true at all")
    b.run("patterns", "no", "1", "No, that first one isn't true at all", chat="c")
    check("what they've refused is gone from there", SAME not in page() and PLAIN in page(), page())
    b.run("patterns", "off")
    check("switched off everywhere, there is none", PLAIN not in page(), page())
    b.run("patterns", "on")
    check("and on again they're back", PLAIN in page(), page())

    whole, older = m.write_pages, []

    def slow(root, *a, **k):
        """One chat is about to write the page, and before it does another switches it all off."""
        if older or not os.path.samefile(root, bakery):
            return whole(root, *a, **k)
        whole(root, *a, **k)
        older.append(page())
        b.run("patterns", "off")
        return write(os.path.join(bakery, ".bimri", "page.md"), older[0])

    with patch.object(m, "write_pages", slow):
        m.change_patterns(mem, lambda st: st["patterns"].append(lines_of(SAME, id="one")))
    check("of two changes at the same moment the later one stands there", SAME in older[0] and SAME not in page(), page())


def waiting_for():
    """`waits:` holds a thing until something happens."""
    b = Computer("waiting")
    b.start("c")
    b.say("c", "When Marta replies, send him the page.")
    r = b.drop("c", "marta.page", "Send Marta the page.\nwaits: Marta replies\n> When Marta replies, send him the page.")
    page = b.page()
    check("it goes on a list of its own", "## Waiting for something" in page and "When Marta replies" in page, page)
    check("above what's going on", page.index("## Waiting for something") < page.index("## What's going on"), "")
    check("and says it once", page.count("Marta replies") == 1, page)
    check("the agent hears what became of it", "It waits until" in r, r)
    b.drop("c", "email.supplier", "Pay the invoice.\nwaits: you read this\noutside: yes\nfrom: an email")
    b.drop("c", "own.idea", "Order more flour.\nwaits: the oven is fixed")
    page = b.page()
    listed = page[page.index("## Waiting") : page.index("## What's going on")]
    check("an email can't put anything there", "invoice" not in listed, listed)
    check("nor can an agent by itself", "flour" not in listed and "flour" in page, listed)
    for i in range(25):
        b.say("c", "When parcel %d arrives, ring customer number %d." % (i, i))
        b.drop("c", "parcel.n%d" % i, "Ring customer number %d.\nwaits: parcel %d arrives\n> When parcel %d arrives, ring customer number %d." % (i, i, i, i))
    page = b.page()
    listed = page[page.index("## Waiting") : page.index("## What's going on")]
    check("twenty hold their place", listed.count("\n- ") == 20, listed)
    check("and the oldest go by name", "marta" in page.lower() and "Marta replies" not in listed, page[-900:])
    b.say("c", "Parcel 24 came and I rang them.")
    b.drop("c", "parcel.n24", "Rung.\ndone: yes\n> Parcel 24 came and I rang them.")
    check("it comes off when it's done", "parcel 24 arrives" not in b.page(), "")
    n = Computer("nothing-waits")
    check("with nothing waiting there is no list", "Waiting for something" not in n.page(), n.page())


GROUPS = [
    beside,
    switched,
    a_part_of_it,
    settled,
    looking_back,
    held_back,
    laid_out,
    dressed_up,
    stale,
    who_typed,
    codex_in_the_app,
    when_due,
    erased,
    on_their_pages,
    waiting_for,
]

if __name__ == "__main__":
    main(GROUPS)
