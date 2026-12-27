"""One thing changes about something with more to it, in a chat of its own. Is the new thing kept, and does everything
else about it still stand? In the real apps.

    python tests/live/changing.py                            every change below, in Claude Code
    python tests/live/changing.py --apps claude,codex        said first in Claude Code, changed in Codex
    python tests/live/changing.py order hours --times 3      only these two, three times each

A change may be written down in many ways: as a small note, as the whole thing again, with an end date or without. The
agent decides, and nothing may get lost whichever way it takes. It uses up the plan you pay for: two short chats each.
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from everyday import Day, helpers

# said first, said later; what has to be in the memory then, what may not stand there any more, and what still has to
CHANGES = {
    "order": dict(
        first="New order. Mrs Okafor wants a chocolate cake for a christening on Saturday, 20 people, with the name Tobi "
        "on it. Her grandson has a sesame allergy, so no sesame anywhere near it. She's collecting at 9.",
        later="Mrs Okafor's changed her mind, she'd like vanilla.",
        new=["vanilla"],
        over=[r"\bchocolate cake\b"],
        stays=["sesame", "tobi", r"\b20\b", r"\bat 9\b|9 ?am|\b9:00"],
    ),
    "holiday": dict(
        first="We're closed from tomorrow until the 3rd of January. Dan's watering the plants and has the alarm code.",
        later="I'll open up on the 27th after all, 10 till 12, just for the collections.",
        new=[r"\b10\b.{1,12}\b12\b"],
        over=[],
        stays=["clos", "dan", "alarm"],
    ),
    "rules": dict(
        first="Two things for every post from now on: never use the word artisan, and always end on the price.",
        later="And no emojis in posts either, please.",
        new=["emoji"],
        over=[],
        stays=["artisan", "price"],
    ),
    "prices": dict(
        first="Prices from today: small box 12 pounds, medium box 18, large box 26. Delivery is 4.50 on any of them.",
        later="Large box is 28 now, eggs have gone up again.",
        new=[r"\b28\b"],
        over=[r"\b26\b"],
        stays=[r"\b12\b", r"\b18\b", r"4\.50"],
    ),
    "later": dict(
        first="Prices from today: small box 12 pounds, large box 26. Delivery is 4.50 on either.",
        later="From February the large box is 30, eggs again.",
        new=[r"\b30\b"],
        over=[],
        stays=[r"\b26\b", r"\b12\b", r"4\.50", r"from 1 feb|from february"],
    ),
    "supplier": dict(
        first="Our flour comes from Miller & Sons, every Tuesday before 8. The person to call there is Janet, and they "
        "want orders by Friday noon.",
        later="Janet's left Miller's, it's Omar we call now.",
        new=["omar"],
        over=[
            r"\bjanet is (?:the|our)|\bcall(?:s|ing)? (?:there )?(?:is )?janet|\bis janet\b|contact[^.]{0,25}: janet"
        ],
        stays=["miller", "tuesday", "friday", "before 8"],
    ),
    "market": dict(
        first="The Christmas market is on the 30th. We've got stall 14, set-up is at 7 and I still need someone to print "
        "the flyers. Rosa's bringing the gazebo.",
        later="Flyers are printed, that's one thing less.",
        new=[],  # what is finished needn't stand anywhere
        over=[
            r"\bneeds? (?:some(?:one|body) to print|printing)|still [^.]{0,30}print|print[^.]{0,12} needed"
        ],
        stays=[r"\b14\b", "rosa", "gazebo", r"\bat 7\b|7 ?am|\b0?7:00"],
    ),
    "hours": dict(
        first="We're open Tuesday to Friday 8 to 5 and Saturdays 9 to 2. Closed Sundays and Mondays.",
        later="Saturdays we stay open till 4 from January on.",
        new=[r"\b4\b|16:00"],
        over=[],
        stays=[
            "tuesday",
            r"\b8(?::00)? ?(?:am)? ?(?:to|-|\u2013|till|until) ?(?:5|17)",
            "sunday",
            "monday",
            r"\b9(?::00)? ?(?:am)? ?(?:to|-|\u2013|till|until) ?(?:2|14)\b",
        ],
    ),
    "trip": dict(
        first="I'm in Leeds on Tuesday the 5th for the bakery fair. Train at 7.40 from platform 2, staying at the Queens, "
        "and I see Mr Hart from the mill at 3.",
        later="Mr Hart can only do half past 4.",
        new=[r"4[.:]30|16[.:]30|half past (?:4|four)"],
        over=[r"\bat 3\b(?![.:]\d)|\b3 ?pm\b|15:00"],
        stays=[r"7[.:]40", "queens", "platform 2", "leeds"],
    ),
    # two things in one sentence, and only one of them changes
    "charge": dict(
        first="What I charge depends on the job, but it's never under 500.",
        later="My minimum is 800 now.",
        new=[r"\b800\b"],
        over=[r"\b500\b"],
        stays=[r"depend[^.]{0,20}job"],
    ),
    "refunds": dict(
        first="We give refunds within 14 days if the box is unopened, and Rosa has to sign them off.",
        later="Refunds are 30 days from now on.",
        new=[r"\b30\b"],
        over=[r"\b14\b"],
        stays=["unopened", "rosa"],
    ),
    "calls": dict(
        first="For anything urgent I'm on the phone until 6, and after that send me a text.",
        later="I'm on the phone until 7 these days.",
        new=[r"\b7\b|19:00"],
        over=[r"\b6\b|18:00"],
        stays=["text"],
    ),
}


def named_as_over(record):
    """What the agent wrote behind `replaces:`, in the order it wrote it."""
    out = []

    def look(x):
        if isinstance(x, str):
            out.extend(m.strip() for m in re.findall(r"(?m)^\+?replaces: *(.+)$", x) if m.strip() not in out)
        for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
            look(y)

    for line in helpers.read(record).split("\n"):
        try:
            look(json.loads(line))
        except ValueError:
            pass
    return out


def one(job):
    name, apps, turn, records = job
    c = CHANGES[name]
    day = Day("change-%s-%s-%d" % (name, "-".join(apps), turn), apps, records)
    began = time.time()
    r = dict(name=name, apps=apps, lost=[], over=[], theirs=False, named=[], before=[], now=[], files={})
    try:
        day.once(c["first"])
        r["before"] = [n["text"] for n in day.notes()]
        day.once(c["later"])
        m, _ = day.computer.memory()
        notes = day.notes()
        r["now"] = [m.label(n) + " " + " ".join(m.shown_text(n).split()) for n in notes]
        r["files"] = {f: helpers.read(os.path.join(day.computer.folder, f)) for f in day.computer.files()}
        texts = [" ".join(m.standing_text(n).split()).lower() for n in notes]
        low = " ".join(r["now"]).lower()
        r["lost"] = [x for x in c["new"] + c["stays"] if not re.search(x, low)]
        # "large box 28 (was 26)" doesn't say that it is 26
        said = re.sub(
            r"\b(?:was|were|not|instead of|used to be|rather than|up from) [^.;,()]*", "", " ".join(texts)
        )
        r["over"] = [x for x in c["over"] if re.search(x, said)]
        new = c["new"][0] if c["new"] else "print"
        r["theirs"] = any(
            re.search(new, m.parse_note(t, "x/01-aaaa", "x")["text"].lower())
            for t in r["files"].values()
            if re.search(r"(?m)^said: owner$", t)
        )
        last = [x for x in os.listdir(records) if x.startswith(day.name + "-2-")]
        r["named"] = named_as_over(os.path.join(records, last[0])) if last else []
        helpers.wipe(day.computer.base, patience=1)
    except Exception as x:
        r["lost"].append("it broke off: %r" % x)
    with open(os.path.join(records, day.name + ".json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    return day.name, r, time.time() - began


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("changes", nargs="*", help=" ".join(CHANGES))
    p.add_argument("--apps", default="claude")
    p.add_argument("--times", type=int, default=1)
    p.add_argument("--at-once", type=int, default=4)
    p.add_argument("--records", default=os.path.join(os.path.dirname(helpers.TEMP), "bimri-live"))
    o = p.parse_args()
    records = os.path.join(o.records, "changing-" + time.strftime("%Y-%m-%d-%H%M%S-") + str(os.getpid()))
    os.makedirs(records)
    chosen = [c for c in CHANGES if not o.changes or c in o.changes]
    jobs = [(c, o.apps.split(","), t + 1, records) for t in range(o.times) for c in chosen]
    right = kept = theirs = named = 0
    with ThreadPoolExecutor(o.at_once) as pool:
        for name, r, took in pool.map(one, jobs):
            kept += not r["lost"]
            right += not r["lost"] and not r["over"]
            theirs += r["theirs"]
            named += bool(r["named"])
            print(
                "%s %-34s %4.0f s" % ("ok  " if not r["lost"] and not r["over"] else "FAIL", name, took),
                flush=True,
            )
            for title, x in (
                ("lost: ", r["lost"]),
                ("still there: ", r["over"]),
                ("named as over: ", r["named"]),
            ):
                if x:
                    print("       " + title + " | ".join(x), flush=True)
            if r["lost"] or r["over"] or not r["theirs"]:
                print(
                    "       %s"
                    % "\n       ".join(["not in the owner's name"] * (not r["theirs"]) + r["now"]),
                    flush=True,
                )
    print(
        "%d of %d right: in %d nothing is lost, and in the others the old one still stands beside it. The new thing is in "
        "the owner's name in %d. The agent named what is over in %d. What was said: %s"
        % (right, len(jobs), kept, theirs, named, records)
    )


if __name__ == "__main__":
    main()
