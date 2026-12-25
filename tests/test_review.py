"""Nine checks an outside reviewer wrote against an early trial. Each is a case that went wrong once.

They are specific counterexamples. They say nothing about how often an agent gets something wrong.
"""
import datetime
import json
import os
import re
import time

from helpers import ENGINE, VERSION5, Computer, check, main, read, write


def save(b, chat, name, quote, says="", rule=False):
    """The owner says it, and the agent takes it down in its own words."""
    b.say(chat, quote)
    r = b.drop(chat, name, (says or quote) + "\n> " + quote + ("\nrule: yes" if rule else ""))
    assert "Saved as" in r, r


def lines_on(b, about):
    return [line for line in b.page().split("\n") if "(%s/" % about in line]


def wording():
    """A rule is shown in the agent's words only when they say what the owner said."""
    b = Computer("wording")
    b.start("c")
    for name, quote, says in (
        ("invoices", "Never send invoices without my approval.", "Always send invoices without my approval."),
        ("budget", "The monthly budget is 45 euros.", "The monthly budget is 450 euros."),
        ("scope", "Only use blue on the invitation.", "Only use blue on the invitation."),
    ):
        save(b, "c", name, quote, says, rule=True)
        line = "".join(lines_on(b, name))
        check("the owner's rule on " + name, (says in line) == (says == quote) and bool(line), line)
    save(
        b, "c", "school", "She finishes at 3.15, so no calls then.", "No calls at 3:15 pm, when she finishes."
    )
    line = "".join(lines_on(b, "school"))
    check("3:15 is the 3.15 they typed", "3:15 pm" in line, line)
    save(b, "c", "order", "No sesame. Collect the cake at 9.")
    assert "No sesame" in b.page()
    save(b, "c", "order", "Collect the cake at 10.")
    both = " ".join(lines_on(b, "order"))
    check("a separate condition is kept when the time changes", "No sesame" in both and "at 10" in both, both)


def days():
    """A date the agent worked out from the owner's words counts as theirs when it is that day, and only then."""
    b = Computer("days")
    m, _ = b.memory()
    today = datetime.date.today()
    on = lambda n: today + datetime.timedelta(days=n)
    saturday = on((5 - today.weekday()) % 7 or 7)
    sixth = next(on(n) for n in range(2, 40) if on(n).day == 6)
    a_day = datetime.timedelta(days=1)
    monday = on(7 - today.weekday())
    sixths = {on(n).weekday() for n in range(-31, 63) if on(n).day == 6}
    no_sixth = next(sixth + n * a_day for n in range(1, 7) if (sixth + n * a_day).weekday() not in sixths)
    on_a_wednesday = monday + 2 * a_day
    march = next(
        datetime.date(y, 3, 14) for y in (today.year, today.year + 1) if datetime.date(y, 3, 14) > on(1)
    )
    written = lambda d: "%d %s %d" % (
        d.day,
        "January February March April May June July August September October "
        "November December".split()[d.month - 1],
        d.year,
    )
    cake, off, shop = (
        "A cake for Saturday, no sesame.",
        "Raj is off until the 6th.",
        "The workshop is on 14 March.",
    )
    for quote, says, theirs in (
        (cake, "A cake for Saturday (%s), no sesame." % saturday, True),
        (cake, "A cake for Saturday, %s, no sesame." % written(saturday), True),
        (cake, "A cake for Saturday (%s), no sesame." % (saturday + a_day), False),
        (cake, "A cake for Saturday, no sesame (ordered %s)." % today, True),
        (off, "Raj is off until the 6th (%s)." % sixth, True),
        (off, "Raj is off until %s." % written(sixth), True),
        (off, "Raj is off until %s." % (sixth + a_day), False),
        (shop, "The workshop is on %s." % march, True),
        (shop, "The workshop is on %s." % written(march), True),
        (shop, "The workshop is on %s." % march.replace(year=march.year + 2), False),
        (shop, "The workshop is on %d March." % (20 if abs(on(0).day - 15) < 3 else 15), False),
        ("We opened on 3 May 2019.", "They opened on 3 May.", True),
        (
            "Closed Thursday to Saturday.",
            "Closed %s to %s." % (saturday - 2 * a_day, saturday),
            True,
        ),
        ("The rate is $95 from the first of February.", "The rate is $95 from 1 February.", True),
        ("Call them on Saturday.", "Call them on Saturday, 0113 496 0000.", False),
        ("The bill is due next week.", "The bill is due next week (week of %s)." % monday, True),
        ("The bill is due next week.", "The bill is due next week, on %s." % on_a_wednesday, False),
        ("The bill is due in two weeks.", "The bill is due on %s." % on(14), True),
        ("The bill is due in two weeks.", "The bill is due on %s." % on(24), False),
        ("The bill is due tomorrow.", "The bill is due on %s." % on(1), True),
        ("The bill is due on the 6th.", "The bill is due on %s." % sixth.strftime("%A"), True),
        ("The bill is due on the 6th.", "The bill is due on %s." % no_sixth.strftime("%A"), False),
        ("The bill is due on Saturday.", "The bill is due on Friday.", False),
        ("Open mon to fri, 9 to 5.", "Open Monday to Friday, 9 to 5.", True),
        ("The price goes up in march.", "The price goes up from March (%d)." % march.year, True),
        ("The price goes up in march.", "The price goes up in April.", False),
        ("The price goes up in march.", "The price goes up in March %d." % (march.year + 2), False),
        ("Nothing from that batch goes near it.", "Nothing from that batch may go near it.", True),
    ):
        got = m.check_wording(says, quote)
        check("%s <- %s" % (says, quote), (got[0] == "yes") == theirs, got)


def open_chats():
    """Chats that were open before something changed."""
    b = Computer("open")
    b.start("writer")
    save(b, "writer", "box.price", "The gift box is 18 euros.")
    b.start("reader")
    b.start("reader-2")
    assert "18 euros" in b.page()
    time.sleep(1.1)
    save(b, "writer", "box.price", "The gift box is 22 euros.")
    assert "22 euros" in b.page() and "18 euros" not in b.page()
    for chat, asks in (
        ("reader", "What does it cost?"),
        ("reader-2", "What does the gift box cost? Just the price."),
    ):
        r = b.say(chat, asks)
        check("an open chat hears the new price with: " + asks, "22 euros" in r, r)


def with_version5(name, text):
    """A project with version 5's memory in it, holding one note."""
    b = Computer(name, setup=False)
    old = os.path.join(b.folder, "bimri-engine.py")
    install = lambda: b.run(
        "install", "--target", b.folder, program=os.path.join(VERSION5, "bimri-engine.py")
    )
    said = install()
    got = b.run("get", "--key", "launch.status", "--json", program=old)
    if not got.startswith("{"):  # version 5 gives up on a computer with too much to do
        said += "\n" + got + "\n" + install()
        got = b.run("get", "--key", "launch.status", "--json", program=old)
    assert got.startswith("{"), said + "\n" + got
    seen = json.loads(got)["token"]
    assert seen.endswith(":absent"), seen
    asked = dict(tier="2", key="launch.status", text=text, request="review1", observed=seen, source="agent")
    asked.update(trust="working", rationale="a check")
    given = [x for k, v in asked.items() for x in ("--" + k, v)]
    b.run("save", *given, "--new-subject", program=old)
    return b, old


def moving():
    """There and back from version 5, and a move that can't go ahead."""
    text = "[Do not publish] Internal use only."
    b, old = with_version5("moving", text)
    b.run("move-in", "--as-is", program=ENGINE)
    now = json.loads(b.run("get", "--key", "launch.status", "--json"))
    check("words in brackets come over", any(n["text"] == text for n in now), now)
    b.run("go-back")
    was = json.loads(b.run("get", "--key", "launch.status", "--json", program=old))["matches"][0]["text"]
    check("and are there again after going straight back", was == text, was)
    b, old = with_version5("stopped", "The launch is next week.")
    # the program isn't in its place yet, so the next step has to name the file that is there: the downloaded one
    said = {"set-up": b.run("setup", program=ENGINE), "the first run": b.run("move-in", program=ENGINE)}
    for name, r in said.items():
        named = re.findall(r"`(?:[^`]*[\s\"'])?((?:[A-Za-z]:)?/[^`]*?bimri\.py)[\"']? move-in", r)
        check("the command %s names can be run" % name, named and all(map(os.path.isfile, named)), r)
    write(os.path.join(b.folder, ".claude", "settings.local.json"), "{")
    files = [os.path.join(b.folder, x) for x in ("bimri-engine.py", "BIMRI-PROTOCOL.md", "bimri.md")]
    before = [read(p) for p in files]
    r = b.run("move-in", program=ENGINE)
    after = [read(p) if os.path.isfile(p) else None for p in files]
    check("version 5 goes on working when Claude's settings can't be read", before == after, r)


GROUPS = [wording, days, open_chats, moving]

if __name__ == "__main__":
    main(GROUPS)
