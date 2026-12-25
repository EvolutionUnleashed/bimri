"""One agent is in the middle of a long job while another chat changes something it relies on. The memory has to keep
the newest word, and the agent that is still at work has to hear of it."""
import json
import os
import re
import time

from helpers import Computer, check, main, read, write

OLD = "Orders can be cancelled up to 48 hours before."
NEW = "The cancellation limit is 24 hours now, not 48."
NOTE = "The cancellation limit is 24 hours."
TOLD = "Changed since this chat was told"


def quoted(text, words, *more):
    return "\n".join([text, *more, "> " + words, ""])


def changed(name):
    """Chat `a` was told 48 and is at work. In chat `z` it has become 24."""
    b = Computer(name)
    b.start("a")
    b.start("z")
    time.sleep(1.1)
    b.say("a", OLD + " Build the page for it.")
    b.drop("a", "orders.cancelling", quoted(OLD, OLD))
    time.sleep(1.1)
    b.say("z", NEW)
    b.drop("z", "orders.cancelling", quoted(NOTE, NEW, "replaces: all"))
    time.sleep(1.1)
    return b


def stands(b):
    return [n["text"] for n in b.live().values() if n["about"] == "orders.cancelling"]


def old_words():
    """What the owner said first never takes the place of what they said since, whatever the agent asks for."""
    b = changed("old-words")
    before = stands(b)
    check("24 stands", before == [NOTE], before)
    first = next(f for f in b.files() if "/01-" in f).split("notes/")[1][:-3]
    for how in ("", "replaces: all", "replaces: orders.cancelling", "replaces: " + first, "replaces: 24 hours"):
        r = b.drop("a", "orders.cancelling", quoted(OLD, OLD, *[how] * bool(how)))
        check("the old words again, %s: 24 still stands alone" % (how or "plain"), stands(b) == before, (r, stands(b)))
        check("and the agent hears why, %s" % (how or "plain"), "something newer" in r and "24 hours" in r, r)
    r = b.drop("a", "orders.cancelling", "The page says 48 hours.\nreplaces: all\n")
    check("an agent's own late note doesn't end it either", NOTE in stands(b), (r, stands(b)))


def told_and_still():
    """The same from a chat that was told, and with something new typed there since."""
    b = changed("told")
    b.say("a", "Carry on please with the rest of it.")
    r = b.drop("a", "orders.cancelling", quoted(OLD, OLD, "replaces: all"))
    check("told already, and the old words again: 24 stands alone", stands(b) == [NOTE], (r, stands(b)))


def changed_their_mind():
    """Said again, it is their newest word. Also when it is letter for letter what they said the first time."""
    for name, words, text in (
        ("same words", OLD, OLD),
        ("other words", "Make the cancellation limit 48 hours again.", "The cancellation limit is 48 hours."),
    ):
        b = changed("mind-" + name.replace(" ", "-"))
        b.say("a", words)
        r = b.drop("a", "orders.cancelling", quoted(text, words, "replaces: all"))
        check("48 again, in the %s: it counts" % name, stands(b) == [text], (r, stands(b)))
        check("and 24 is over", "It puts an end to" in r and "24" in r, r)


def nothing_lost():
    """What still holds isn't lost with it."""
    b = Computer("nothing-lost")
    b.start("a")
    b.start("z")
    time.sleep(1.1)
    old = "The back door sticks. Deliveries come on Tuesdays."
    b.say("a", old)
    time.sleep(1.1)
    b.say("z", "The front door key is with Mira.")
    b.drop("z", "doors", quoted("The front door key is with Mira.", "The front door key is with Mira."))
    r = b.drop("a", "doors", quoted(old, old))
    t = " ".join(stand["text"] for stand in b.live().values())
    check("typed first and saved second, about something else: both stand", "sticks" in t and "Mira" in t, (r, t))
    # an agent that ended too much puts it back
    b = Computer("put-back")
    b.start("a")
    time.sleep(1.1)
    hours = "We're open Tuesday to Friday 8 to 5."
    b.say("a", hours)
    b.drop("a", "hours", quoted(hours, hours))
    time.sleep(1.1)
    b.say("a", "On Saturdays we close at 4.")
    b.drop("a", "hours", quoted("On Saturdays we close at 4.", "On Saturdays we close at 4.", "replaces: all"))
    r = b.drop("a", "hours", quoted(hours, hours))
    t = " ".join(x["text"] for x in b.live().values())
    check("ended by mistake and put back by the same chat: both stand", "Friday" in t and "Saturdays" in t, (r, t))
    # and another chat can, once it says that it has looked
    b = changed("both-hold")
    b.say("a", "Carry on please with the rest of it.")
    r = b.drop("a", "orders.cancelling", quoted(OLD, OLD, "replaces: nothing"))
    check("`replaces: nothing` from a chat that was told: both stand", set(stands(b)) == {OLD, NOTE}, (r, stands(b)))


def unseen():
    """`all` means all that this chat has seen."""
    b = Computer("unseen")
    b.start("a")
    b.start("z")
    b.drop("a", "stock", "Twelve boxes left.\n")
    time.sleep(1.1)
    b.drop("z", "stock", "Nine boxes left, and the lids have run out.\n")
    r = b.drop("a", "stock", "Eleven boxes left.\nreplaces: all\n")
    t = " ".join(x["text"] for x in b.live().values())
    check("an agent's note this chat never saw isn't ended by `all`", "lids" in t, (r, t))
    check("and it is shown", "hadn't seen it" in r and "lids" in r, r)
    r = b.drop("a", "stock", "Eight boxes left, and no lids.\nreplaces: all\n")
    t = [x["text"] for x in b.live().values()]
    check("once it has been shown, it is", t == ["Eight boxes left, and no lids."], (r, t))


def at_work():
    """Nobody types in the chat that is at work: it hears with the next thing it writes."""
    b = changed("at-work")
    r = b.wrote("a", "src/cancel.py", "LIMIT = 48\n")
    check("a program is written: it is told", TOLD in r and "24 hours" in r, r)
    check("and what to do about it", "put it right" in r, r)
    r = b.wrote("a", "src/other.py", "LIMIT = 24\n")
    check("once", r == "", r)
    check("nor again with a message", TOLD not in b.say("a", "Thanks, how far are you with it?"))
    check("the chat that changed it isn't told its own", TOLD not in b.wrote("z", "src/z.py", "x = 1\n"))
    time.sleep(1.1)
    b.say("z", "Actually make the cancellation limit 36 hours.")
    b.drop("z", "orders.cancelling", quoted("The cancellation limit is 36 hours.", "make the cancellation limit 36 hours.", "replaces: all"))
    r = b.wrote("a", "notes.md", "Some words about it.\n")
    check("the next change is told as well, with a text this time", TOLD in r and "36 hours" in r, r)
    b.start("new")
    check("a chat that began after it isn't", TOLD not in b.wrote("new", "src/new.py", "x = 1\n"))


def helpers_at_work():
    """An agent that was started by the one in the chat hears it, and so does the one that started it."""
    b = changed("helpers")

    def helper(who, path):
        event = {"file_path": os.path.join(b.folder, path), "content": "LIMIT = 48\n"}
        return b.hook("wrote", {"session_id": "a", "agent_id": who, "tool_name": "Write", "tool_input": event})

    check("a helper is told", TOLD in helper("h1", "a.py"))
    check("once", TOLD not in helper("h1", "b.py"))
    check("the next helper too", TOLD in helper("h2", "c.py"))
    check("and the agent itself still is", TOLD in b.wrote("a", "d.py", "x = 1\n"))


def woken():
    """The app wakes the chat up itself: something it ran in the background is done."""
    b = changed("woken")
    r = b.say("a", "<task-notification>done</task-notification>")
    check("it is told", TOLD in r and "24 hours" in r, r)
    r = b.say("a", "<task-notification>done</task-notification> once more")
    check("and otherwise nothing is said to that", r == "", r)


def reopened():
    """The app was closed and the chat is opened again."""
    b = changed("reopened")
    r = b.start("a", source="resume")
    check("what changed is said when it opens", TOLD in r and "24 hours" in r, r)
    check("and not again", TOLD not in b.say("a", "Right, where were we with this?"))
    check("opened again with nothing new: nothing", b.start("a", source="resume") == "")


def forgotten():
    """What the owner had forgotten elsewhere isn't used on by a chat that is at work."""
    b = changed("forgotten")
    b.wrote("a", "a.py", "x = 1\n")
    b.say("z", "Forget everything about cancelling orders.")
    r = b.run("forget", "orders.cancelling", "Forget everything about cancelling orders.", chat="z")
    r2 = b.wrote("a", "b.py", "x = 1\n")
    check("it is told that too", "forgotten" in r2, (r, r2))


def quick():
    """Nothing changed: a write costs no look into the memory."""
    b = changed("quick")
    b.wrote("a", "a.py", "x = 1\n")
    b.wrote("a", "b.py", "x = 1\n")
    index = os.path.join(b.folder, ".bimri", "notes")
    os.rename(index, index + "-away")  # whoever looked would notice
    try:
        check("the notes aren't opened", b.wrote("a", "c.py", "x = 1\n") == "")
    finally:
        os.rename(index + "-away", index)


GROUPS = [
    old_words,
    told_and_still,
    changed_their_mind,
    nothing_lost,
    unseen,
    at_work,
    helpers_at_work,
    woken,
    reopened,
    forgotten,
    quick,
]

if __name__ == "__main__":
    main(GROUPS)
