"""Hundreds of small changes to things people say, with times, amounts and days in every way an agent writes them. The
program may never stop over one, what it strikes out has to be gone, and what it writes down it has to read back.

    MANY=20000 SEED=7 python tests/test_odd.py      for longer, and with other ones
"""
import collections
import datetime
import json
import os
import random
import re
import time
import traceback

from helpers import Computer, check, main

HERE = os.path.dirname(os.path.abspath(__file__))
WHO = (
    "Mr Hart|Rosa|the large box|The small box|Ben Archer|Delivery|the train|Stand-up|The market|Tina|Closed|The course"
).split("|")
DOES = "is at|costs|is|leaves at|starts at|comes on|meets us at|goes up to|from|until|by|at|opens".split("|")
SEAMS = [", ", " and ", ". ", "; ", ", and ", " (", " \u2013 "]
A_VALUE = re.compile(
    r"\u00a3?\d[\d.,:]*\d(?:am|pm|k|%)?|\u00a3?\d(?:am|pm|k|%)?|\b(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)days?\b"
)


class People:
    """What they say, and what agents make of it."""

    def __init__(self, seed):
        self.r = random.Random(seed)
        lines = []
        for name in ("changes.json", "wordings.json"):
            with open(os.path.join(HERE, name), encoding="utf-8") as f:
                for x in json.load(f).values():
                    for y in x if isinstance(x, list) else ():
                        lines += [y[k] for k in ("old", "new", "said")] if isinstance(y, dict) else y[:2]
        self.lines = [re.sub(r"\s+", " ", x) for x in lines]

    def pick(self, *xs):
        return self.r.choice(xs)

    def time_of_day(self):
        h, m = self.r.randrange(1, 24), self.pick("00", "00", "30", "15", "45", "40")
        small, half = h - 12 * (h > 12), "am" if h < 12 else "pm"
        ways = [
            "%d" % small,
            "%d%s" % (small, half),
            "%d:%s" % (h, m),
            "%d.%s" % (small, m),
            "%d o'clock" % small,
        ]
        ways += [
            "%d (%02d:%s)" % (small, h, m),
            "%d.%s (%02d:%s)" % (small, m, h, m),
            "half past %d" % small,
            "noon",
        ]
        ways += [
            "half past %d (%d:30)" % (small, h),
            "quarter to %d" % small,
            "%d:%s (%d%s)" % (h, m, small, half),
        ]
        return self.pick(*ways)

    def amount(self):
        n = self.pick(12, 18, 26, 28, 30, 45, 120, 1200)
        ways = [
            "%d" % n,
            "\u00a3%d" % n,
            "%d pounds" % n,
            "\u00a3%d.50" % n,
            "%d.50" % n,
            "$" + format(n, ","),
        ]
        ways += ["%d euros" % n, "\u00a3%d (was \u00a3%d)" % (n, n - 2), "%d%%" % n, "\u00a3%d a head" % n]
        return self.pick(*ways, "GBP %d.00" % n, "%d-%d" % (n, n + 5), "%dk" % n)

    def day(self):
        d = datetime.date(2027, 1, 1) + datetime.timedelta(days=self.r.randrange(120))
        name, month = d.strftime("%A"), d.strftime("%B")
        ways = [name, name + "s", d.isoformat(), "%d %s" % (d.day, month), "%s %d" % (month, d.day), month]
        ways += [
            "%s (%s)" % (name, d.isoformat()),
            "%s %d %s 2027" % (name, d.day, month),
            "the %dth" % d.day,
        ]
        ways += [d.strftime("%d/%m/%Y"), "%s to %s" % (name, self.pick("Friday", "Saturday"))]
        return self.pick(*ways, "%s and %s" % (name, self.pick("Monday", "Thursday")))

    def value(self):
        return self.pick(self.time_of_day, self.amount, self.day)()

    def part(self):
        return "%s %s %s" % (self.pick(*WHO), self.pick(*DOES), self.value())

    def sentence(self):
        if self.r.random() < 0.25:
            return self.pick(*self.lines)
        s = self.pick(*SEAMS).join(self.part() for _ in range(self.r.randrange(1, 5)))
        s += ")" * (s.count("(") - s.count(")"))
        if self.r.random() < 0.3:
            s += self.pick(". ", ", ", " but ") + self.pick(*self.lines)[: self.r.randrange(10, 120)]
        return s + self.pick("", ".")

    def changed(self, s):
        """The same with one of its values another one."""
        at = list(A_VALUE.finditer(s))
        if not at:
            return s + " " + self.value()
        x = self.r.choice(at)
        return s[: x.start()] + self.value() + s[x.end() :]

    def a_piece(self, s):
        w = s.split(" ")
        i = self.r.randrange(len(w))
        return " ".join(w[i : i + self.r.randrange(1, 9)])

    def in_short(self, s):
        x = A_VALUE.search(s)
        ways = ("It's %s now.", "%s now, not the old one.", "Make that %s.", "%s from now on.", "From %s.")
        return self.pick(*ways) % (x.group(0) if x else self.value())


class InMind:
    """A memory without a folder: what stands in it, and what would be written."""

    root, id, index = "", "x", None

    def __init__(self, notes):
        self.live = self.current = notes
        self.all = {n["id"]: n for n in notes}
        self.gone = {}

    def current_on(self, about):
        return [n for n in self.live if n["about"] == about]

    def versions(self, about):
        return self.current_on(about)

    def subject_named(self, x):
        return x if x == "x" else ""

    def with_words(self, n):
        return n

    def may_replace(self, new, n):
        return new["said"] == "owner" or n["said"] == "agent"

    def related(self, *a, **k):
        return []

    def add_file(self, about, head, text, quote):
        self.head = head
        return about + "/09-zzzz"


def odd():
    seed, many = int(os.environ.get("SEED", 1)), int(os.environ.get("MANY", 700))
    p = People(seed)
    m, _ = Computer("odd", setup=False).memory()
    m.write_pages = m.remember_given = lambda *a, **k: None
    m.still_used_in, m.hooks_silent, m.chat_state = lambda *a: [], lambda *a: False, lambda c: {}
    m.find_typed = lambda *a: (True, int(time.time()) - p.pick(0, 0, 9000), "")
    m.question_answered = lambda *a: ""
    os.environ["BIMRI_LOUD"] = "1"
    seen, first = collections.Counter(), {}

    def wrong(what, how):
        seen[what] += 1
        first.setdefault(what, how)

    def note(i, said, text):
        head = dict(said=said, when="2026-12-20T10:00:00+07:00", replaces="nothing")
        n = m.parse_note(m.note_file_text(head, text, text), "x/%02d-aaaa" % i, "x")
        assert n["said"] == said
        return dict({"cut": (), "struck": ()}, **n)

    for _ in range(many):
        old = [p.sentence() for _ in range(p.pick(1, 1, 1, 2))]
        here = [note(i, p.pick("owner", "owner", "owner", "agent"), x) for i, x in enumerate(old, 1)]
        base = p.pick(*old)
        text = p.pick(
            p.changed(base), p.changed(p.changed(base)), p.part(), base + " " + p.part(), p.sentence()
        )
        said = p.pick(
            p.in_short(text), text, p.a_piece(text), text + "\n" + p.in_short(text), p.changed(base), ""
        )
        over = p.pick(
            [], [], [base], ["all"], ["nothing"], [p.a_piece(base)], [p.a_piece(base), p.a_piece(base)]
        )
        how = dict(owner=said, replaces=over, rule=p.pick(None, None, True, False), whole=p.r.random() < 0.04)
        how.update(done=p.r.random() < 0.05, until=p.pick("", "", "2027-03-01"))
        case = (old, text, how)
        try:
            s = m.Saving(InMind(here), "x", text, **how)
            s.run()
        except Exception as x:
            at = traceback.extract_tb(x.__traceback__)[-1]
            wrong("it stopped: %s in %s, line %d" % (type(x).__name__, at.name, at.lineno), case)
            continue
        struck = []
        for nid, (_, words) in s.some.items():
            stands = dict(m.standing_statements(s.mem.all[nid]))
            for i, w in words:
                less = m.strike_out(stands[i], [w])
                if less == stands[i]:
                    wrong("words that are struck are still there", (case, stands[i], w))
                even = stands[i].count("(") == stands[i].count(")")
                if even and re.search(r"\(\[changed since\][^)]*$|\[changed since\][-.:/,]\d", less):
                    wrong("half of something is left", (case, stands[i], less))
                stands[i] = less
            struck += [(i, w.replace('"', "'")) for i, w in words]
        if struck:
            raw = "---\nsaid: owner\nwhen: 2026-12-24T10:00:00+07:00\nover: %s\n---\nx\n" % s.mem.head["over"]
            back = [x for xs in m.parse_note(raw, "x/09-zzzz", "x")["words_over"].values() for x in xs]
            if sorted(back) != sorted(struck):
                wrong("what is struck isn't read back as it was written", (s.mem.head["over"], struck, back))
    del os.environ["BIMRI_LOUD"]
    check("%d changes, and nothing went wrong" % many, not seen, [(k, n, first[k]) for k, n in seen.items()])


GROUPS = [odd]

if __name__ == "__main__":
    main(GROUPS)
