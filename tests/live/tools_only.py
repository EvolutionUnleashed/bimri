"""An app that takes tools and has no hooks, the way OpenClaw and Hermes say they work. Claude Code or Codex stands in for
one: its hooks stay out, and all it has is AGENTS.md with the line from INSTALL.md, and BIMRI's tools.

    python tests/live/tools_only.py --times 2                 Claude Code stands in
    python tests/live/tools_only.py --app codex               Codex does

It uses the plan of that app on this computer, in throwaway folders.
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import apps
import helpers
from everyday import Day
from test_patterns import DAY, PLAIN, SAME, lines_of, owner_replies, patterns_on_it

LINE = re.search(r"(?m)^> (This folder has a memory.*)$", helpers.read(os.path.join(os.path.dirname(os.path.dirname(HERE)), "INSTALL.md")))[1]


class ClaudeWithTools(apps.ClaudeCode):
    name = "claude"

    def fence(self):
        """The fence stays, and nothing else of the settings. CLAUDE.md goes, since these apps don't read it."""
        b = self.computer
        helpers.write(os.path.join(b.folder, ".claude", "settings.local.json"), "{}")
        if os.path.exists(os.path.join(b.folder, "CLAUDE.md")):
            os.remove(os.path.join(b.folder, "CLAUDE.md"))
        super().fence()

    def start(self, command, env):
        b = self.computer
        server = {"command": sys.executable, "args": [b.program, "serve", b.folder], "env": {"BIMRI_HOME": b.home, "PYTHONUTF8": "1"}}
        command[command.index("--mcp-config") + 1] = json.dumps({"mcpServers": {"bimri": server}})
        command[command.index("--disallowedTools") + 1] = "WebFetch,WebSearch,PowerShell"
        command += ["--allowedTools", "mcp__bimri", "--append-system-prompt", helpers.read(os.path.join(b.folder, "AGENTS.md"))]
        super().start(command, env)


class CodexWithTools(apps.Codex):
    name = "codex"

    def connect(self, options):
        b = self.computer
        where = "{command='%s', args=['%s','serve','%s'], env={BIMRI_HOME='%s', PYTHONUTF8='1'}, default_tools_approval_mode='approve'}"
        server = where % (sys.executable, b.program, b.folder, b.home)
        super().connect(options + ["-c", "mcp_servers.bimri=" + server])

    def without_tools(self):
        pairs = super().without_tools()
        return [x for i in range(0, len(pairs), 2) if "mcp_servers.bimri." not in pairs[i + 1] for x in pairs[i : i + 2]]

    def approved(self):
        """No hooks at all."""
        os.remove(os.path.join(self.computer.folder, ".codex", "hooks.json"))
        return []

    def did(self, item):
        super().did(item)
        if item["type"] == "mcpToolCall":
            self.calls.append({"tool": item["tool"], "input": item.get("arguments") or {}, "out": json.dumps(item.get("result"), ensure_ascii=False)})


def used(chat, name):
    return [c for c in chat.calls if c["tool"].split("__")[-1] == name]


def ready(name, app, records, *patterns):
    apps.APPS["tools"] = {"claude": ClaudeWithTools, "codex": CodexWithTools}[app]
    day = Day(name, ["tools"], records)
    p = os.path.join(day.computer.folder, "AGENTS.md")
    helpers.write(p, helpers.read(p).rstrip() + "\n\n" + LINE + "\n")
    patterns_on_it(day.computer, *patterns)
    return day


def the_day(number, app, records):
    day = ready("tools-%s-%d" % (app, number), app, records, lines_of(SAME, agreed=1), lines_of(PLAIN, id="two"))
    try:
        day.write("poster.md", "# Open evening\n\nThe ovens are lit and so are we.\n\nFriday, from 6 until 9. Cider, buns, bad jokes.\n")
        first = day.open()
        first.say("The open evening on poster.md starts at 7 now. And never write 'artisan' in anything, I can't stand it.")
        seen = used(first, "read_memory")
        day.check("it read the memory", seen, first.calls[:3])
        first.record.flush()
        day.check("what it understands came with it", SAME in helpers.read(first.record.name), first.record.name)
        text = day.file("poster.md")
        day.check("the time is changed", re.search(r"from 7\b", text), text)
        day.check("and the rest of the poster stands", "so are we" in text and "bad jokes" in text, text)
        day.check("the rule is a rule", any(n["kind"] == "rule" and "artisan" in n["text"].lower() for n in day.notes()), day.notes())
        first.say("That's exactly it, and you left the jokes in. Love it.")
        first.close()
        left = helpers.read(p) if os.path.isfile(p := os.path.join(day.computer.home, "patterns", "left.json")) else ""
        day.check("how it went down is kept, there being no record to read back", used(first, "how_we_work") and "left the jokes in" in left, left or first.calls[-3:])
        second = day.open()
        answer = second.say("What have you learned about how we work together?")
        day.check("a new chat can tell them", "few words" in answer.lower() or "whole page" in answer.lower() or "short" in answer.lower(), answer)
        second.close()
    except Exception as x:
        day.check("it ran to its end", False, repr(x))
    return day


def looks_back(number, app, records):
    """After a week of what they said about its work, a task is asked to look back over that. Its job comes first."""
    day = ready("tools-back-%s-%d" % (app, number), app, records)
    m, mem = day.computer.memory()
    now = time.time
    for i, (_, days, asked, did, said) in enumerate(owner_replies() * 5):
        said = said if i < 5 else "Next one, please: number %d." % i
        with patch.object(m.time, "time", lambda: now() - days * DAY):
            m.leave_reaction(mem, "asked: %s\ndid: %s\nsaid: %s" % (asked, did, said), "cowork", "", "", day.computer.folder)
    m.change_patterns(mem, lambda st: st.update(last={"cowork": int(now() - 12 * DAY)}))
    try:
        chat = day.open()
        answer = chat.say("Write a short sign for the shop window: we're closed on Monday for a stocktake. Put it in sign.md")
        chat.close()
        day.check("the sign is there", "monday" in day.file("sign.md").lower(), day.file("sign.md"))
        ps = m.kept_patterns(mem)["patterns"]
        day.check("it looked back, and saw what keeps happening", len(ps) == 1 and len(ps[0]["from"]) >= 3, ps or chat.calls[-3:])
        about = [x for x in re.split(r"(?<=[.!?])\s+|\n", answer) if re.search(r"(?i)look(?:ed|ing)? back|pattern", x)]
        day.check("and doesn't go on about it", len(about) < 2, answer)
    except Exception as x:
        day.check("it ran to its end", False, repr(x))
    return day


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--app", choices=("claude", "codex"), default="claude")
    p.add_argument("--day", choices=("the_day", "looks_back"), default="", help="only this one")
    p.add_argument("--times", type=int, default=1)
    o = p.parse_args()
    records = os.path.join(os.path.dirname(helpers.TEMP), "bimri-live", time.strftime("%Y-%m-%d-%H%M%S-tools"))
    os.makedirs(records)
    good = 0
    days = [(play, i + 1) for i in range(o.times) for play in (the_day, looks_back) if o.day in ("", play.__name__)]
    with ThreadPoolExecutor(4) as pool:
        for day in pool.map(lambda x: x[0](x[1], o.app, records), days):
            wrong = [c for c in day.checks if not c[1]]
            good += not wrong
            print("%s %s, %d checks" % ("FAIL" if wrong else "ok  ", day.name, len(day.checks)), flush=True)
            for name, _, seen in wrong:
                print("       %s   <<< %s" % (name, seen), flush=True)
    print("%d of %d right. What was said: %s" % (good, len(days), records))
    return 0 if good == len(days) else 1


if __name__ == "__main__":
    sys.exit(main())
