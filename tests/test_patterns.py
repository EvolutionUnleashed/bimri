"""What the memory comes to understand about how the owner and their agents work together: when its lines stand beside a
message, how a chat is read back, what may go in, and how the owner settles one."""
import json
import os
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
    p["from"] = [dict(at=int(time.time()) - 9 * DAY, chat="old", app="claude", did="wrote a long one", words="just the one line", note="")]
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
    check("newest things have their day", re.search(r"\[\d+\] \d+ [A-Z][a-z]{2}, chat \d", r), r[-1500:])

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
    check("and the owner isn't bothered with it", "Say nothing" in r, r)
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
    b.say("c", "forget what I said about Petra")
    r = b.run("forget", "petra", "forget what I said about Petra", chat="c")
    check("no pattern still quotes it", "Petra" not in json.dumps(state_of(b)), r)
    left = [x for x in b.holding("300 pounds") if "claude-config" not in x]
    check("and nothing else here does", not left, left)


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


GROUPS = [beside, switched, settled, looking_back, held_back, stale, who_typed, codex_in_the_app, when_due, erased, waiting_for]

if __name__ == "__main__":
    main(GROUPS)
