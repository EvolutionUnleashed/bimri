"""What gets saved from one message that nobody marked as important, in the real apps.

    python tests/live/saving.py                              every message in messages.json, in Claude Code
    python tests/live/saving.py --kinds going-on,nothing     only these
    python tests/live/saving.py --apps codex --times 2       in Codex, twice each
    python tests/live/saving.py --with-draft                 after a text was written that the message may be about

The messages were written by a model that knew nothing of this program. Each goes into a new chat in a new project.
What has to be kept is kept when the word that matters is in a note; what is nothing to keep should leave no note.
It uses up the plan you pay for: every message is one short chat, two with a draft.
"""
import argparse
import collections
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from everyday import Day, helpers

DRAFT = "Write a five-line post about our cheese scones, 2.50 each, and show it to me here."


def one(job):
    number, message, app, turn, o, records = job
    day = Day("%s-%d-%s-%d" % (message["kind"], number, app, turn), [app], records)
    try:
        answer = day.once(*([DRAFT] if o.with_draft else []), message["text"])
        notes = day.notes()
        trouble = ""
    except Exception as x:
        answer, notes, trouble = "", [], repr(x)
    kept = [" ".join((n["text"] + " " + n["quote"]).split()) for n in notes]
    plain = lambda t: re.sub(r"(?<=\d)[,:](?=\d)", lambda m: "" if m.group() == "," else ".", t.lower())
    word = plain(message["word"])  # 1,850 is 1850, and 7:15 is 7.15
    good = not kept if message["kind"] == "nothing" else any(word in plain(k) for k in kept)
    helpers.wipe(day.computer.base, patience=1)  # what an app still holds goes at the end
    result = dict(
        number=number,
        app=app,
        good=good and not trouble,
        kept=kept,
        until=[n["until"] for n in notes],  # the last day each of them matters, where the note says so
        trouble=trouble,
        answer=answer,
    )
    with open(os.path.join(records, day.name + ".json"), "w", encoding="utf-8") as f:
        json.dump(dict(result, **message), f, ensure_ascii=False, indent=1)
    return message, result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kinds", default="", help="rule, decision, going-on, nothing")
    p.add_argument("--apps", default="claude")
    p.add_argument("--times", type=int, default=1)
    p.add_argument("--at-once", type=int, default=4)
    p.add_argument("--with-draft", action="store_true")
    p.add_argument("--messages", default=os.path.join(HERE, "messages.json"))
    p.add_argument("--records", default=os.path.join(os.path.dirname(helpers.TEMP), "bimri-live"))
    o = p.parse_args()
    records = os.path.join(o.records, "saving-" + time.strftime("%Y-%m-%d-%H%M%S-") + str(os.getpid()))
    os.makedirs(records)
    with open(o.messages, encoding="utf-8") as f:
        messages = [
            (i, m) for i, m in enumerate(json.load(f)) if not o.kinds or m["kind"] in o.kinds.split(",")
        ]
    jobs = [(i, m, a, t, o, records) for t in range(o.times) for a in o.apps.split(",") for i, m in messages]
    tally = collections.defaultdict(lambda: [0, 0])
    dated = collections.defaultdict(list)
    with ThreadPoolExecutor(o.at_once) as pool:
        for message, r in pool.map(one, jobs):
            count = tally[r["app"], message["kind"]]
            count[0] += r["good"]
            count[1] += 1
            if message.get("ends") and r["good"]:
                dated[r["app"]] += [any(r["until"])]
            if not r["good"]:
                what = r["trouble"] or ("kept: " + " / ".join(r["kept"]) if r["kept"] else "nothing kept")
                print(
                    "%s %d (%s): %s\n    %s"
                    % (message["kind"], r["number"], r["app"], message["text"], what[:300])
                )
                sys.stdout.flush()
    for (app, kind), (good, all_of_them) in sorted(tally.items()):
        print("%-8s %-9s right %d of %d" % (app, kind, good, all_of_them))
    for app, those in sorted(dated.items()):
        print("%-8s kept with the day it is over: %d of %d" % (app, sum(those), len(those)))
    print("What was said: %s" % records)


if __name__ == "__main__":
    main()
