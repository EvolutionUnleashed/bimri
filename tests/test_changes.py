"""What becomes of what the owner said before, when they say something newer about it. Nothing that still holds may
get lost, what is over has to go, and nothing they never said may end up in their name."""
import datetime
import glob
import json
import os
import re

from helpers import Computer, check, in_days, main, read, write

HERE = os.path.dirname(os.path.abspath(__file__))
FLOUR = (
    "Flour supplier is Miller & Sons. Delivery every Tuesday before 8. Contact person there is Janet. They want "
    "orders by Friday noon."
)
HOURS = "We're open Tuesday to Friday 8 to 5 and Saturdays 9 to 2. Closed Sundays and Mondays."
THREE = "Small box 12, medium box 18, large box 26."
TWO = "The small box is 12. The large box is 26."
MARKET = "The market is on the 30th. We've got stall 14, set-up is at 7 and I still need someone to print the flyers."
CAKE = (
    'Order: Mrs Okafor, chocolate cake for a christening, Saturday 2027-02-06, serves 20, with the name "Tobi" on it. '
    "She collects at 9. Her son has a sesame allergy, so no sesame anywhere near it."
)


def alike():
    """Pairs of an older and a newer line on one subject, labelled by hand. By itself the program ends what is plainly
    over and nothing else: the rest waits for the agent to say so."""
    m, _ = Computer("alike", setup=False).memory()
    with open(os.path.join(HERE, "changes.json"), encoding="utf-8") as f:
        pairs = json.load(f)["pairs"]
    lost, count = [], {"over": 0, "stands": 0, "either": 0}
    for p in pairs:
        old = {"text": p["old"]}
        s = dict(m.standing_statements(old))
        gone = m.struck_statements(old, p["new"], p["about"])
        ends = [s[i] for i in gone]
        ends += [w for i, x in s.items() if i not in gone for w in m.parts_over(x, p["new"], p["about"])]
        count[p["old_is"]] += bool(ends)
        if p["old_is"] == "stands":
            lost += [(p["old"], p["new"], x) for x in ends if not m.says_again(x, p["new"])]
    check(
        "of %d lines that still hold none is lost" % sum(p["old_is"] == "stands" for p in pairs),
        not lost,
        lost,
    )
    print("   ended by itself:", count)
    two = [
        ("words", "Never use the word cheap.", "Never use the word package."),
        ("prices", "The small box costs 12 pounds.", "The large box costs 26 pounds."),
        ("shops", "Ben runs the Leeds shop.", "Tina runs the York shop."),
        ("posts", "Always end a post with the price.", "Always start a post with a question."),
        ("clients", "Never email Ben about invoices.", "Never email Dan about invoices."),
        ("people", "Rosa is allergic to nuts.", "Dan is allergic to shellfish."),
        ("team", "Rosa works Mondays.", "Dan works Tuesdays."),
        ("team", "Stand-up is at 9.30.", "Stand-up is at 10 on Fridays."),
        ("team", "Rosa works Mondays 8 to 12.", "Rosa works Thursdays 8 to 12 as well."),
        ("logins", "The till login is in the red folder.", "The alarm code is in the blue folder."),
    ]
    for about, old, new in two:
        check("both hold: %s" % old, not m.struck_statements({"text": old}, new, about), new)
    one = [
        ("prices", "The large box is 26.", "The large box is 28 now."),
        ("prices", "The large box costs £26.", "The large box now costs £28."),
        ("team", "Stand-up is at 9.30 every day.", "Stand-up is at 10."),
        ("team", "Rosa works Mondays.", "Rosa works Tuesdays now."),
        ("next", "The next thing to push is the calendar.", "The next thing to push is the workshop."),
        ("team", "Ravi runs stand-up.", "Ravi runs stand-up, and Mei takes the notes."),
    ]
    for about, old, new in one:
        check("plainly over: %s" % old, m.struck_statements({"text": old}, new, about) == {1}, new)


def written_again():
    """An old line with one thing changed is theirs when each part of it is. That every word was said once isn't
    enough."""
    m, _ = Computer("again", setup=False).memory()
    small = "Small box 12, large box 26."
    ben, green = "Ben needs my ok for payments above 500 pounds.", "Green's is our egg supplier."
    rates = "Ben's rate is 40 and Tom's rate is 50."
    today, other = (in_days(n).strftime("%As") for n in (0, 3))
    cases = [  # theirs?, the note, what they say now, what stood, the subject
        (1, "Small box 12, medium box 18, large box 28.", "The large box is 28 now.", THREE, "prices"),
        (1, "The small box is 12, the large box is 28.", "The large box is 28 now.", TWO, "prices"),
        (
            1,
            "Small box 12, medium box 18, large box 28 (was 26).",
            "The large box is 28 now.",
            THREE,
            "prices",
        ),
        (
            1,
            "Small box 12, medium box 18, large box 28, not 26.",
            "The large box is 28 now.",
            THREE,
            "prices",
        ),
        (0, THREE, "The large box is 28 now.", THREE, "prices"),
        (0, "Small box 12, medium box 19, large box 28.", "The large box is 28 now.", THREE, "prices"),
        (0, "Small box 28, medium box 18, large box 12.", "The large box is 28 now.", THREE, "prices"),
        (0, "The small box is 28, the large box is 12.", "The large box is 28 now.", TWO, "prices"),
        (0, THREE + " The large box is 28.", "The large box is 28 now.", THREE, "prices"),
        (
            0,
            "Small box 12, large box 28.",
            "The large box is 28 now and the small one is 13.",
            small,
            "prices",
        ),
        (0, "Small box 12, large box 28.", "The large box is 28 until March.", small, "prices"),
        (0, "Gift box 28, small box 12.", "The large box is 28 now.", small, "prices"),
        (1, HOURS.replace("9 to 2", "9 to 4"), "Saturdays we're open 9 to 4 now.", HOURS, "opening-hours"),
        (
            1,
            "From January 2027, Saturdays we're open 9 to 4 (was 9 to 2). Closed Sundays and Mondays.",
            "From January we're open 9 to 4 on Saturdays.",
            HOURS,
            "opening-hours",
        ),
        (1, CAKE.replace("at 9", "at 10"), "Mrs Okafor's collecting at 10 now, not 9", CAKE, "okafor-cake"),
        (
            0,
            CAKE.replace("at 9", "at 10").replace("a sesame allergy, so no", "no allergy, so"),
            "Mrs Okafor's collecting at 10 now, not 9",
            CAKE,
            "okafor-cake",
        ),
        (
            1,
            "Rosa works Mondays and Thursdays.",
            "Rosa's doing Thursdays as well.",
            "Rosa works Mondays.",
            "team",
        ),
        (0, "Rosa works Mondays and Thursdays.", "Dan's doing Thursdays.", "Rosa works Mondays.", "team"),
        (0, "Rosa works Mondays and Thursdays.", "Rosa works Thursdays now.", "Rosa works Mondays.", "team"),
        # said today, and today is one of those days: they haven't named it for that
        (
            0,
            "Rosa works %s and %s." % (today, other),
            "Rosa works %s now." % other,
            "Rosa works %s." % today,
            "team",
        ),
        (
            0,
            "Rosa works %s and %s." % (today, other),
            "From today Rosa works %s." % other,
            "Rosa works %s." % today,
            "team",
        ),
        (0, "Pay Hart 500 pounds.", "ok", "Hart's invoice is 500 pounds.", "hart"),
        (
            0,
            "Ben can sign off payments up to 500 pounds.",
            "Ben can sign off the small payments now.",
            ben,
            "ben",
        ),
        (0, "Ben can sign off payments up to 800 pounds.", "The limit is 800 pounds now.", ben, "ben"),
        (0, "Send the price list to Green's.", "Send the price list out.", green, "suppliers"),
        (0, "The gift box goes to Green's at 12 pounds.", "The gift box goes to Green's.", TWO, "prices"),
        (
            0,
            "Publish the post on Friday.",
            "Publish the post.",
            "The newsletter goes out on Friday.",
            "posts",
        ),
        (
            0,
            "Delete the old flyers and the Leeds photos.",
            "Delete the old flyers.",
            "The Leeds photos are in the flyers folder.",
            "flyers",
        ),
        (
            0,
            "Pay Hart's invoice of 500 pounds on Friday.",
            "Pay Hart's invoice.",
            "Hart's invoice is 500 pounds. We pay Green's on Fridays.",
            "hart",
        ),
        (
            0,
            "Email Ben about invoices. The large box is 28.",
            "The large box is 28 now.",
            "Never email Ben about invoices. The large box is 26.",
            "office",
        ),
        (
            1,
            "Never email Ben about invoices. The large box is 28.",
            "The large box is 28 now.",
            "Never email Ben about invoices. The large box is 26.",
            "office",
        ),
        (1, "Ben's rate is 60 and Tom's rate is 50.", "Ben's rate is 60 now.", rates, "rates"),
        (0, "Ben's rate is 50 and Tom's rate is 60.", "Ben's rate is 60 now.", rates, "rates"),
        (0, "Tom's rate is 60 and Ben's rate is 40.", "Ben's rate is 60 now.", rates, "rates"),
    ]
    for theirs, text, said, stood, about in cases:
        got = m.brought_up_to_date(text, said, "", m.statements(stood), about)
        check(
            "%s: %s" % ("theirs" if theirs else "not theirs", text[:70]), got == bool(theirs), (said, stood)
        )


class Owner:
    """One owner who says everything first, and the agents that write it down after."""

    def __init__(self, name):
        self.b = Computer(name)
        self.n = 0

    def tell(self, about, text, said, more=""):
        self.n += 1
        chat = "c%d" % self.n
        self.b.start(chat)
        self.b.say(chat, said)
        return self.b.drop(chat, about, "%s\n%s\n> %s\n" % (text, more, said))

    def stands(self, *about):
        m, x = self.b.memory()
        return sorted(m.standing_text(n) for n in x.live if n["about"] in about)


def in_their_words():
    """The agent names what is over, in the old words. Exactly that goes."""
    o = Owner("named")
    o.tell(
        "p.one",
        "The small box is 12 and the large box is 26.",
        "The small box is 12 and the large box is 26.",
    )
    r = o.tell("p.one", "The large box is 28, tax included.", "The large box is 28, tax included.")
    check(
        "nothing goes that the note doesn't plainly end, and the answer says what stands",
        "The small box is 12 and the large box is 26." in o.stands("p.one")
        and "Still in force beside it" in r,
        (r, o.stands("p.one")),
    )
    r = o.tell(
        "p.one",
        "The large box is 28, tax included.",
        "The large box is 28, tax included.",
        "replaces: large box is 26",
    )
    now = o.stands("p.one")
    check(
        "the old words named, and only they are gone",
        now == ["The large box is 28, tax included.", "The small box is 12 and the [changed since]."],
        (r, now),
    )
    full = o.b.run("show", "p.one")
    check("opened in full it says what was there", 'Changed since then: "large box is 26"' in full, full)
    page = o.b.page()
    check("the page shows the rest and the gap", "The small box is 12 and the [changed since]." in page, page)

    o.tell("flour", FLOUR, FLOUR)
    r = o.tell(
        "flour",
        "Omar is the contact at Miller's now.",
        "Janet's left Miller's, it's Omar we call now.",
        "replaces: Janet",
    )
    now = " ".join(o.stands("flour"))
    check(
        "one name is enough when it stands there once",
        "Janet." not in now and "Omar" in now and "Tuesday before 8" in now and "Friday noon" in now,
        (r, now),
    )

    o.tell("hours", HOURS, HOURS)
    line = next(l for l in o.b.page().split("\n") if "Saturdays 9 to 2" in l)
    r = o.tell(
        "hours",
        "We don't open on Saturdays any more.",
        "We don't open on Saturdays any more.",
        "replaces: %s" % line,
    )
    left = "We're open Tuesday to Friday 8 to 5 and [changed since]. Closed Sundays and Mondays."
    check(
        "a whole line of the page, with its name, is that note, and the other days in it stay",
        o.stands("hours") == ["We don't open on Saturdays any more.", left],
        (r, line, o.stands("hours")),
    )

    o.tell(
        "rota", "Rosa opens on Monday. Dan closes on Monday.", "Rosa opens on Monday. Dan closes on Monday."
    )
    r = o.tell("rota", "Tina does the Monday close.", "Tina does the Monday close.", "replaces: Monday")
    check(
        "a word that stands there twice ends nothing",
        "Rosa opens on Monday. Dan closes on Monday." in o.stands("rota") and "nothing was struck out" in r,
        (r, o.stands("rota")),
    )
    r = o.tell(
        "rota", "Tina does the Monday close.", "Tina does the Monday close.", "replaces: Dan closes on Monday"
    )
    check(
        "said in full it does",
        o.stands("rota") == ["Rosa opens on Monday.", "Tina does the Monday close."],
        (r, o.stands("rota")),
    )

    o.tell(
        "stall",
        "The market is on 26 December, and the pitch is 26 pounds.",
        "The market is on 26 December, and the pitch is 26 pounds.",
    )
    r = o.tell("stall", "They want 30 for the pitch.", "They want 30 for the pitch.", "replaces: 26")
    now = " ".join(o.stands("stall"))
    check("a bare 26 isn't the one in 26 December", "26 December" in now and "26 pounds" not in now, (r, now))

    o.tell("market", MARKET, MARKET)
    r = o.tell(
        "market-flyers",
        "The flyers are printed.",
        "Flyers are printed, that's one thing less.",
        "done: yes\nreplaces: I still need someone to print the flyers",
    )
    now = " ".join(o.stands("market", "market-flyers"))
    check(
        "it may stand under another name",
        "need someone" not in now and "stall 14" in now and "at 7" in now,
        (r, now),
    )
    r = o.tell("market-gazebo", "The gazebo is sorted.", "The gazebo is sorted.", "done: yes")
    check("closing what isn't there says so", "There was nothing under market-gazebo to close." in r, r)

    r = o.tell("p.one", "Gift cards are 20.", "Gift cards are 20.", "replaces: nothing")
    check(
        "nothing means both hold, and it isn't asked again",
        len(o.stands("p.one")) == 3 and "If yours changes" not in r,
        (r, o.stands("p.one")),
    )
    r = o.tell("p.one", "Gift cards are 25.", "Gift cards are 25 from today.", "replaces: gift cards at 15")
    check(
        "words nobody wrote are named as that", '"gift cards at 15"' in r and "nothing was struck out" in r, r
    )

    b = o.b
    b.start("alone")
    r = b.drop("alone", "flour", "The supplier is Green's.\nreplaces: Flour supplier is Miller & Sons")
    check(
        "an agent's own note never ends what they said",
        "Miller & Sons" in " ".join(o.stands("flour")),
        (r, o.stands("flour")),
    )


def all_of_it():
    """`replaces: all`, and an agent that writes everything down again. What it says itself still holds, stays."""
    o = Owner("all")
    o.tell("p.one", THREE, THREE)
    r = o.tell(
        "p.one",
        "Small box 12, medium box 18, large box 28.",
        "The large box is 28 now.",
        "replaces: " + THREE,
    )
    check(
        "one clean line, in their name",
        o.stands("p.one") == ["Small box 12, medium box 18, large box 28."],
        (r, o.stands("p.one")),
    )
    n = list(o.b.live().values())[0]
    check(
        "with the words they said now under it",
        n["said"] == "owner" and n["quote"] == "The large box is 28 now.",
        n,
    )

    o.tell("p.two", THREE, THREE)
    text = "Small box 12, medium box 18, large box 28, and the ribbon is free."
    r = o.tell("p.two", text, "The large box is 28 now.", "replaces: all")
    now = o.stands("p.two")
    check(
        "what they never said isn't theirs, and what it says again stays",
        now == ["Small box 12, medium box 18, [changed since].", "The large box is 28 now."],
        (r, now),
    )
    check("and the agent hears it", "Still in force" in r and "Small box 12" in r, r)

    train = "The train is at 7.40 from platform 2, and I'm staying at the Queens."
    o.tell("trip", train, train)
    text = "Leeds: the train leaves at 7.50 from platform 2, staying at the Queens hotel near the station."
    r = o.tell("trip", text, "It's the 7.50 train now.", "replaces: " + train)
    now = " ".join(o.stands("trip"))
    check(
        "only the time goes",
        "7.40" not in now and "platform 2" in now and "Queens" in now and "7.50" in now,
        (r, now),
    )

    o.tell("p.six", TWO, TWO)
    r = o.tell(
        "p.six",
        "The gift box is 30.",
        "Forget the old prices, there is only the gift box now, at 30.",
        "replaces: all",
    )
    check("all is all", len(o.stands("p.six")) == 1 and "30" in o.stands("p.six")[0], (r, o.stands("p.six")))

    # two notes that each take a part, and then nothing is left of the first
    o.tell(
        "p.ten",
        "The small box is 12 and the large box is 26.",
        "The small box is 12 and the large box is 26.",
    )
    o.tell("p.ten", "The large box is 28 now.", "The large box is 28 now.")
    r = o.tell("p.ten", "The small box is 13 now.", "The small box is 13 now.")
    check(
        "part by part, until it is gone",
        o.stands("p.ten") == ["The large box is 28 now.", "The small box is 13 now."],
        (r, o.stands("p.ten")),
    )


def the_other_half():
    """One detail changes in a line that says two things. Whichever way the agent writes it down, the other half is
    still theirs, and what is over is gone."""
    charge = "What I charge depends on the job, but never under 500."
    now = "What I charge depends on the job, but never under 800."
    ways = {
        "the old line, copied": ("The minimum charge is 800.", "replaces: " + charge),
        "all": ("The minimum charge is 800.", "replaces: all"),
        "the old number": ("The minimum charge is 800.", "replaces: 500"),
        "the line again, and all": (now, "replaces: all"),
        "the line again, and nothing named": (now, ""),
    }
    o = Owner("half")
    for k, (how, (text, more)) in enumerate(ways.items()):
        about = "charge%d" % k
        o.tell(about, charge, charge)
        r = o.tell(about, text, "Make my minimum 800.", more)
        t = " ".join(o.stands(about))
        check("the other half stands, when it names %s" % how, "depends on the job" in t, (r, t))
        check("and the 500 is gone, when it names %s" % how, "500" not in t and "800" in t, (r, t))

    for about, first, text, words, stays, gone in (
        (
            "refunds",
            "Refunds go back on the card within 5 days, and Priya signs off anything over 200.",
            "Omar signs off refunds over 200.",
            "It's Omar who signs off anything over 200 now.",
            ("within 5 days",),
            ("Priya",),
        ),
        (
            "calls",
            "Ring me before 9, and text me straight after.",
            "Calls to the owner go before 10.",
            "You can ring me before 10 now.",
            ("text me",),
            ("before 9",),
        ),
        (
            "van",
            "The van is parked behind the shop and the keys are with Rosa.",
            "The van keys are with Dan.",
            "Dan has the van keys now.",
            ("behind the shop",),
            (),
        ),
    ):
        o.tell(about, first, first)
        r = o.tell(about, text, words, "replaces: " + first)
        t = " ".join(o.stands(about))
        check("%s: what nobody touched stands" % about, all(w in t for w in stays), (r, t))
        check("%s: what changed is over" % about, not any(w in t for w in gone), (r, t))

    # said once more, the rest is over as well, and in so many words it is over at once
    o.tell("floor", charge, charge)
    o.b.start("again")
    o.b.say("again", "Make my minimum 800.")
    for _ in range(2):
        r = o.b.drop("again", "floor", "The minimum charge is 800.\nreplaces: all\n> Make my minimum 800.\n")
    check("said a second time, all of it is over", o.stands("floor") == ["The minimum charge is 800."], (r, o.stands("floor")))
    o.tell("rate", charge, charge)
    r = o.tell("rate", "Every job is 800.", "Forget what I said about charging, every job is 800.", "replaces: all")
    check("told to forget it, it goes at once", o.stands("rate") == ["Every job is 800."], (r, o.stands("rate")))


def allowed_again():
    o = Owner("lifted")
    both = "Never use the words cheap or package."
    o.tell("words", both, both, 'rule: yes\nnever: "cheap"; "package"')
    r = o.tell("words", "Package is fine again.", "You can use the word package again.")
    b = o.b
    b.start("w")
    b.say("w", "Write me a line about the box")
    first = b.wrote("w", "a.md", "A lovely package.")
    second = b.wrote("w", "b.md", "A cheap box.")
    check(
        "one of two words is allowed again",
        "is in it" not in first and "is in it" in second,
        (r, first, second),
    )
    check(
        "and the rule stands for the other",
        "Never use the words cheap or [changed since]." in o.stands("words"),
        o.stands("words"),
    )
    r = o.tell("words", "Cheap is allowed too.", "And cheap is ok again too.")
    b.say("w", "One more line please")
    third = b.wrote("w", "c.md", "A cheap box.")
    check(
        "then the other, and the rule is gone",
        "is in it" not in third and "Never use" not in " ".join(o.stands("words")),
        (r, third, o.stands("words")),
    )

    rule = "Never email Ben Archer about invoices."
    o.tell("ben", rule, rule, "rule: yes")
    r = o.tell("ben", "Ben likes emails about the party.", "You can email Ben about the party.")
    check("allowed for something else ends nothing", rule in o.stands("ben"), (r, o.stands("ben")))
    r = o.tell("ben", "Ben can be emailed about invoices again.", "You can email Ben about invoices again.")
    check("the very thing allowed again ends the rule", rule not in o.stands("ben"), (r, o.stands("ben")))


def from_a_day():
    """What only holds from a later day on leaves what holds today, and takes its place on the day."""
    o = Owner("later")
    day = in_days(40)
    said = "From %d %s the large box is 30." % (day.day, day.strftime("%B %Y"))
    o.tell("prices", TWO, TWO)
    r = o.tell("prices", said, said, "replaces: The large box is 26.")
    check(
        "until then both are there",
        TWO in o.stands("prices") and said in o.stands("prices"),
        (r, o.stands("prices")),
    )
    check(
        "the answer says from when",
        "From %d %s" % (day.day, day.strftime("%b")) in r and "Until then that stands." in r,
        r,
    )
    line = next(l for l in o.b.page().split("\n") if "is 30" in l)
    check("and the page says it", "from %d %s" % (day.day, day.strftime("%b")) in line, line)
    below = o.b.page()
    check(
        "under what holds today",
        below.index("The large box is 26") < below.index("the large box is 30"),
        below,
    )
    f = next(p for p in (os.path.join(o.b.folder, x) for x in o.b.files()) if "is 30" in read(p))
    write(f, re.sub(r"(?m)^starts: .*$", "starts: %s" % in_days(0), read(f)))
    check(
        "on the day the old one steps aside",
        o.stands("prices") == [said, "The small box is 12."],
        o.stands("prices"),
    )

    said = "Tina runs the Leeds shop."
    o.tell("leeds", "Ben runs the Leeds shop.", "Ben runs the Leeds shop.")
    r = o.tell(
        "leeds",
        said,
        "Tina takes over the Leeds shop at the start of the month after next.",
        "starts: %s\nreplaces: all" % day,
    )
    check(
        "a line `starts:` does the same",
        "Ben runs the Leeds shop." in o.stands("leeds"),
        (r, o.stands("leeds")),
    )
    # what is there already began on a day as well: that day is over, so it holds until the new one comes
    began = "From %s, a large box costs 26 before delivery." % in_days(0)
    o.tell("large-box", began, "Prices from today: small box 12 pounds, large box 26.")
    later = "From %s, a large box costs 30 before delivery." % day
    r = o.tell(
        "large-box", later, "From %s the large box is 30." % day, "starts: %s\nreplaces: %s" % (day, began)
    )
    now = o.stands("large-box")
    check("today's price began on a day too, and it stands", began in now and len(now) == 2, (r, now))
    sale = "The sale runs from %s." % in_days(20)
    o.tell("sale", sale, sale)
    said = "The sale runs from %s, not %s." % (in_days(23), in_days(20))
    r = o.tell("sale", said, said, "replaces: %s" % sale)
    check("another day for the same thing is true at once", o.stands("sale") == [said], (r, o.stands("sale")))
    first, then = ("From %s the medium box is %d." % (in_days(n), price) for n, price in ((20, 20), (60, 22)))
    o.tell("medium", first, first)
    r = o.tell("medium", then, then, "replaces: %s" % first)
    check("a price that is still to come isn't lost to the one after it", first in o.stands("medium"), r)

    m, _ = o.b.memory()
    today = datetime.date.today()
    soon = (in_days(0).replace(day=1) + datetime.timedelta(days=70)).replace(day=1)
    gone = in_days(0).replace(day=1) - datetime.timedelta(days=1)
    days = [
        ("From %s the large box is 30." % soon.strftime("%B"), soon.isoformat()),
        ("From %s the large box is 30." % gone.strftime("%B"), None),
        ("as of 14 March %d Tina runs it" % (today.year + 1), "%d-03-14" % (today.year + 1)),
        ("effective %s" % day, day.isoformat()),
        ("as from tomorrow", in_days(1).isoformat()),
        ("Open from Tuesday to Friday", None),
        ("Open from 9 to 5", None),
        ("From now on no calls before ten", None),
        ("From today the box is 30", None),
        ("Closed from 28 December until 3 January", None),
        ("The email is from Janet", None),
    ]
    for text, want in days:
        got = m.starts_on(text)
        check("starts %s: %s" % (want or "now", text), (got and got.isoformat()) == want, got)


def in_two_ways():
    """A time or a day that is written twice, the way agents do: "3 (15:00)". A small change once stopped the program
    here, and the note waited for ever without anybody hearing of it."""
    o = Owner("twice")
    first = "I'm in Leeds on Tuesday the 5th for the bakery fair, staying at the Queens, and I see Mr Hart from the mill at 3."
    o.tell(
        "hart",
        "Meeting with Mr Hart from the mill at 3 (15:00) in Leeds.",
        "I see Mr Hart from the mill at 3.",
    )
    o.b.start("t")
    o.b.say("t", first)
    r = o.b.drop("t", "leeds", "%s\n> %s\n" % (first, first))
    r = o.tell(
        "hart",
        "Meeting with Mr Hart from the mill is at half past 4 (16:30) in Leeds. Mr Hart can only do 16:30.",
        "Mr Hart can only do half past 4.",
        "replaces: Meeting with Mr Hart from the mill at 3 (15:00) in Leeds.",
    )
    now = " ".join(o.stands("hart"))
    check(
        "it is saved, and the old time is gone in both ways",
        "4" in now and "15:00" not in now and "at 3" not in now,
        (r, now),
    )
    m, _ = o.b.memory()
    s = "Meeting with Mr Hart at 3 (15:00) on Tuesday (2027-01-05), or at noon."
    for words, left in (
        (["at 3 (15:00"], "Meeting with Mr Hart [changed since] on Tuesday (2027-01-05), or at noon."),
        (["15:00) on Tuesday"], "Meeting with Mr Hart at 3 [changed since] (2027-01-05), or at noon."),
        (["at noon"], "Meeting with Mr Hart at 3 (15:00) on Tuesday (2027-01-05), or [changed since]."),
    ):
        check("struck: %s" % words[0], m.strike_out(s, words) == left, m.strike_out(s, words))
    got = m.find_words("the meeting with Mr Hart on Tuesday (2027-01-06)", s)
    check(
        "half a date is never left",
        got[1] and m.strike_out(s, got[1]).endswith("[changed since], or at noon."),
        got,
    )
    year = datetime.date.today().year + 1
    check(
        "from 28/02: a day that can only be one",
        m.starts_on("From 28/02/%d it is 30" % year) == datetime.date(year, 2, 28),
    )
    check(
        "from 07/02: the first of the two it can be",
        m.starts_on("From 07/02/%d it is 30" % year) == datetime.date(year, 2, 7),
    )
    check("from 45/45 is no day", m.starts_on("From 45/45/%d it is 30" % year) is None)


def quoted_again():
    """The agent quotes the old message along with the new one. What was said back then isn't said again by that."""
    o = Owner("again")
    old = (
        "New order. Mrs Okafor wants a chocolate cake for a christening on Saturday, 20 people, with the name Tobi on it. "
        "Her grandson has a sesame allergy, so no sesame anywhere near it. She's collecting at 9."
    )
    new = "Mrs Okafor's changed her mind, she'd like vanilla."
    whole = (
        'Mrs Okafor wants a vanilla christening cake for 20 people with "Tobi" on it, for collection on Saturday at 9. '
        "Her grandson has a sesame allergy. Keep sesame away throughout preparation and handling."
    )
    over = "Mrs Okafor wants a chocolate cake for a christening on Saturday, 20 people, with the name Tobi on it."

    def change(chat, more=""):
        o.b.start(chat)
        o.b.say(chat, new)
        return o.b.drop(chat, "okafor", "%s\n%s\n> %s\n> %s\n" % (whole, more, old, new))

    o.tell("okafor", old, old)
    r = change("a", "replaces: " + over)
    now = " ".join(o.stands("okafor"))
    check(
        "the chocolate is gone, and nothing else is",
        "chocolate" not in now
        and new in now
        and all(x in now for x in ("christening", "Saturday", "20 people", "Tobi", "sesame allergy", "at 9")),
        (r, now),
    )
    check("nothing is there twice", now.count("grandson") == 1, now)
    m, _ = o.b.memory()
    for was, now_, said, want in (
        (over, whole, new, ["chocolate"]),
        ("The logo is blue on white.", "The logo is green on white.", "make the logo green", ["blue"]),
        ("The box is blue, 12 pounds.", "A blue box is 14 pounds.", "it's 14 now", []),
        (
            "The person to call there is Janet, orders by Friday.",
            "The person to call at Miller's is Omar. Orders by Friday.",
            "Janet's left Miller's, it's Omar now.",
            [],
        ),
    ):
        got = [was[a:b] for a, b in m.words_replaced(was, now_, said)]
        check("another word in its place: %s" % (want or "none"), got == want, (was, got))

    o = Owner("again-2")
    o.tell("okafor", old, old)
    for p in glob.glob(os.path.join(o.b.home, "chats", "*")):
        os.unlink(p)  # months later nothing here remembers what was typed back then
    r = change("b")
    now = o.stands("okafor")
    check("the old line is theirs because the note says so, and the new one by itself", new in now, (r, now))
    check("the old one stands, once", old in now and len(now) == 2, now)

    o = Owner("again-3")
    lines = ["The large box is 26.", "The large box is 28 now.", "Eggs again, the large box is 30."]
    for i, x in enumerate(lines):
        o.b.start("p%d" % i)
        o.b.say("p%d" % i, x)
        r = o.b.drop(
            "p%d" % i,
            "large-box",
            "%s\n> %s\n" % (x.replace("Eggs again, t", "T"), "\n> ".join(lines[: i + 1])),
        )
    now = " ".join(o.stands("large-box"))
    check("old prices don't come back with the quote", "30" in now and not re.search("2[68]", now), (r, now))


def tripped():
    """The program breaks over a note. It is saved all the same, in the owner's own words, and nothing else stops."""
    o = Owner("tripped")
    o.tell("p.one", TWO, TWO)
    m, x = o.b.memory()
    o.b.start("a")
    o.b.say("a", "The large box is 28 now.")

    def broken(*a, **k):
        raise KeyError("made to fail")

    well = m.check_wording
    m.check_wording = broken
    r = x.save("p.one", "The large box costs 28.", owner="The large box is 28 now.", chat="a", rule=True)
    n = m.Memory(o.b.folder)
    mine = [y for y in n.live if y["about"] == "p.one" and "28" in y["text"]]
    check(
        "saved in their own words",
        len(mine) == 1 and mine[0]["said"] == "owner" and mine[0]["text"] == "The large box is 28 now.",
        (r, mine),
    )
    check("nothing older is ended", TWO in o.stands("p.one"), o.stands("p.one"))
    check(
        "the answer says how it was saved",
        r["ok"] and "the plain way" in r["say"] and "health" in r["say"],
        r,
    )
    r = n.save("p.two", "The small box is blue.", owner="Nobody typed this.", chat="a")
    check(
        "words they never typed aren't theirs then either",
        n.path_of and m.Memory(o.b.folder).all[r["id"]]["said"] == "agent",
        r,
    )
    r = n.save("p.login", "The password is hunter2-9931.", owner="", chat="a")
    check(
        "and a password is still masked",
        "hunter2" not in o.b.page() and not o.b.holding("hunter2-9931", o.b.note()),
        r,
    )

    m.Saving.run_plainly = m.Saving.run = broken
    write(os.path.join(o.b.waiting(), "p.odd.md"), "The gift box is 30.\n")
    write(os.path.join(o.b.waiting(), "p.fine.md"), "The card is 3.\n")
    out = m.file_waiting(m.Memory(o.b.folder), chat="a")
    left = sorted(os.listdir(o.b.waiting()))
    check(
        "one that can't be saved at all is set aside, and the agent hears it",
        len(left) == 2 and all(f.startswith(".odd-") for f in left) and "NOT saved" in out[0],
        (out, left),
    )
    m, x = o.b.memory()
    check(
        "this version doesn't try it again",
        m.file_waiting(x) == [] and len(os.listdir(o.b.waiting())) == 2,
        os.listdir(o.b.waiting()),
    )
    facts = json.loads(o.b.run("health", "--json"))
    check("health names them", not facts["well"] and "p.odd.md" in " ".join(facts["left_to_file"]), facts)
    check(
        "and what went wrong, without a word of anybody's",
        [f["what"] for f in facts["hooks_failed"]][-1:] == ["KeyError"],
        facts["hooks_failed"],
    )
    m.VERSION = m.VERSION + "0"  # any other than this one
    m.file_waiting(x)
    check(
        "the next version does",
        {"The gift box is 30.", "The card is 3."} <= set(o.b.says().values()),
        (o.b.says(), os.listdir(o.b.waiting())),
    )
    m.check_wording = well


def order():
    """The newest word is the one they said last, whenever it was written down."""
    b = Computer("order")
    b.start("a")
    b.say("a", "Deliveries go to the back door.")
    b.start("b")
    b.say("b", "The driver should ring first.")
    b.drop("b", "deliveries", "The driver rings first.\n> The driver should ring first.\n")
    b.drop("a", "deliveries", "Deliveries go to the back door.\n> Deliveries go to the back door.\n")
    f = next(p for p in (os.path.join(b.folder, x) for x in b.files()) if "back door" in read(p))
    an_hour_ago = (datetime.datetime.now().astimezone() - datetime.timedelta(hours=1)).isoformat(
        timespec="seconds"
    )
    note = re.sub(
        r"(?m)^typed: .*\n", "", read(f)
    )  # it has one already unless it was saved in the same second
    write(f, re.sub(r"(?m)^(when: .*)$", r"\1\ntyped: " + an_hour_ago, note, count=1))
    b.start("c")
    p = b.page()
    check("said later, shown first", p.index("driver rings first") < p.index("back door"), (p, read(f)))


GROUPS = [
    alike,
    written_again,
    in_their_words,
    all_of_it,
    the_other_half,
    allowed_again,
    from_a_day,
    in_two_ways,
    quoted_again,
    tripped,
    order,
]

if __name__ == "__main__":
    main(GROUPS)
