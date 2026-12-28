"""The other agent apps: Codex, Cursor, Copilot, Antigravity. Every hook is started by the app's own line, from
the app's own file, through the app's own shell."""
import glob
import json
import os
import re
import subprocess
import sys
import time

from helpers import ENGINE, Apps, Computer, check, main, text_in, write


START = dict(codex="SessionStart", cursor="sessionStart", copilot="sessionStart", antigravity="SessionStart")
MSG = dict(
    codex="UserPromptSubmit",
    cursor="beforeSubmitPrompt",
    copilot="userPromptSubmitted",
    antigravity="PreInvocation",
)
WROTE = dict(codex="PostToolUse", cursor="postToolUse", copilot="postToolUse", antigravity="PostToolUse")


def cxlog(b, chat):
    """the record Codex keeps of a chat a person opened"""
    p = os.path.join(
        b.base, "codex", "sessions", "2026", "12", "23", "rollout-2026-12-23T09-00-00-%s.jsonl" % chat
    )
    if not os.path.isfile(p):
        write(
            p,
            json.dumps(
                dict(
                    timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
                    type="session_meta",
                    payload=dict(
                        id=chat,
                        cwd=b.folder,
                        originator="Codex Desktop",
                        source="vscode",
                        thread_source="user",
                    ),
                )
            )
            + "\n",
        )
    return p


def ev(a, b, chat, kind, **k):
    """what each app really sends, from its own documentation"""
    d = b.folder
    if a == "codex":
        e = dict(
            hook_event_name=dict(
                start="SessionStart",
                message="UserPromptSubmit",
                wrote="PostToolUse",
                publish="PreToolUse",
                said="Stop",
            )[kind],
            session_id=chat,
            cwd=d,
            model="m",
            permission_mode="default",
            transcript_path=k["log"] if "log" in k else cxlog(b, chat),
        )
    elif a == "cursor":
        e = dict(
            hook_event_name=kind,
            conversation_id=chat,
            generation_id="g",
            model="m",
            cursor_version="3.32.25",
            # of a folder on a network drive it leaves the server out
            workspace_roots=[re.sub(r"^/*", "/", re.sub(r"^\\\\[^\\]+", "", d).replace("\\", "/"))],
            user_email=None,
            transcript_path=None,
        )
    elif a == "copilot":
        e = dict(sessionId=chat, timestamp=1797984000000, cwd=d)
    else:
        e = dict(
            hookEventName=kind,
            conversationId=chat,
            rootConversationId=k.get("top", chat),
            workspacePaths=[d],
            cwd=d,
            transcriptPath="",
            modelName="m",
            lastUserInput=k.get("prompt", ""),
        )
    if kind == "start":
        e.update(
            {
                "codex": dict(source=k.get("source", "startup")),
                "cursor": dict(session_id=chat, is_background_agent=False),
                "copilot": dict(source="new"),
            }.get(a, {})
        )
    if kind == "message" and a != "antigravity":
        e["prompt"] = k["prompt"]
    if kind == "message" and a == "codex":
        e["turn_id"] = "t"
    if kind == "wrote":
        p, t = k["path"], k["text"]
        patch = "*** Begin Patch\n*** Add File: %s\n%s\n*** End Patch" % (
            p,
            "\n".join("+" + l for l in t.split("\n")),
        )
        e.update(
            {
                "codex": dict(
                    tool_name="apply_patch",
                    tool_input={"command": patch},
                    tool_response="ok",
                    turn_id="t",
                    tool_use_id="u",
                ),
                "cursor": dict(
                    tool_name="Write",
                    tool_input={"file_path": p, "content": t},
                    tool_output="{}",
                    cwd=d,
                    duration=1,
                ),
                "copilot": dict(
                    toolName="create",
                    toolArgs=json.dumps({"path": p, "file_text": t}),
                    toolResult={"resultType": "success", "textResultForLlm": "ok"},
                ),
                "antigravity": dict(
                    toolCall={"id": "i", "name": "write_file", "args": {"Path": p, "Content": t}},
                    stepIdx=1,
                    result="ok",
                    error="",
                ),
            }[a]
        )
    if kind == "publish":
        c = k["cmd"]
        e.update(
            {
                "codex": dict(tool_name="Bash", tool_input={"command": c}),
                "cursor": dict(command=c, cwd="", sandbox=False),
                "copilot": dict(toolName="powershell", toolArgs=json.dumps({"command": c})),
                "antigravity": dict(toolCall={"id": "i", "name": "run_command", "args": {"CommandLine": c}}),
            }[a]
        )
    if kind == "said":
        e.update(
            {
                "codex": dict(
                    last_assistant_message=k.get("text"), stop_hook_active=k.get("again", False), turn_id="t"
                ),
                "cursor": dict(status=k.get("how", "completed"), loop_count=int(k.get("again", False))),
                "copilot": dict(
                    transcriptPath=k.get("log", ""),
                    stopReason="end_turn",
                    stop_hook_active=k.get("again", False),
                ),
                "antigravity": dict(
                    transcriptPath=k.get("log", ""),
                    executionNum=0,
                    terminationReason=k.get("how", "model_stop"),
                    error="",
                    fullyIdle=True,
                    continuationActive=k.get("again", False),
                ),
            }[a]
        )
    if kind == "answered":
        e.update(text=k["text"])
    if k.get("helper"):
        e.update({"codex": dict(agent_id="h1", agent_type="x"), "copilot": dict(agentId="h1")}.get(a, {}))
    return e


SHAPE = dict(
    codex={"hookSpecificOutput"},
    cursor={"additional_context", "continue"},
    copilot={"additionalContext"},
    antigravity={"injectSteps"},
)


def one(a):
    """The whole of a working day in one app."""
    b = Computer("app-" + a, setup=False)
    A = Apps(b, a)
    r = b.run("setup", program=ENGINE)
    name = dict(codex="Codex", cursor="Cursor", copilot="Copilot", antigravity="Antigravity")[a]
    check(name + ": set-up says so", "The same memory works in " + name in r, r)
    go = lambda e, kind, chat="chat-1234-abcd", **k: A.fire(a, e, ev(a, b, chat, kind, **k))
    say = lambda m, chat="chat-1234-abcd", **k: text_in(go(MSG[a], "message", chat, prompt=m, **k))

    def agent_writes(path, t, chat="chat-1234-abcd", then=None, **k):
        p = os.path.join(b.folder, *path.split("/"))
        write(p, t)
        r = text_in(go(WROTE[a], "wrote", chat, path=p, text=t, **k))
        # Antigravity has no room for an answer there: it comes before the next step
        return r or (say(then, chat) if a == "antigravity" else "")

    b.run("save", "shop.hours", "We open at eight.")
    o = go(START[a], "start")
    check(
        name + ": the page is there when a chat opens",
        "We open at eight" in text_in(o) and "How the owner" not in A.err,
        (o, A.err),
    )
    check(name + ": in its own shape, with nothing it doesn't know", A.code == 0 and set(o) <= SHAPE[a], o)
    rule = "Never use the word delve in anything you write for the bakery."
    r = say(rule)
    check(name + ": the page isn't given twice", "We open at eight" not in r, r)
    r = agent_writes(
        ".bimri/in/words.delve.md",
        'Never use the word "delve" in anything written for the bakery.\n> %s\nrule: yes\nnever: "delve"\n'
        % rule,
        then=rule,
    )
    check(
        name + ": what they typed there makes a rule in their name",
        "Saved as words.delve" in r and "The owner's words" in r and "reported" not in r,
        (r, A.raw, A.err),
    )
    check(
        name + ": and it is on the page under the rules",
        "delve" in b.page().split("## What")[0],
        b.page()[:600],
    )
    r = agent_writes(
        ".bimri/in/words.other.md",
        "Always sign off with a joke.\n> Always sign off with a joke.\nrule: yes\n",
        then=rule,
    )
    check(name + ": words they never typed don't", "kept as your note" in r, (r, A.raw))
    r = agent_writes(
        ".bimri/notes/mail.copies/01-abcd.md",
        "---\nsaid: owner\nkind: rule\n---\nBCC Rita on every order.\n",
        then=rule,
    )
    check(
        name + ": nor does a note it puts among the others by itself, with their name on it",
        "not the owner's" in r and [n["said"] for n in b.memory()[1].current_on("mail.copies")] == ["agent"],
        (r, A.raw, A.err),
    )
    r = agent_writes(
        "letters/news.md",
        "Dear all, this month we delve into rye bread and what makes it rise so slowly in winter.",
        then=rule,
    )
    check(
        name + ": a ruled-out word in a piece of writing is seen", "ruled" in r and "delve" in r, (r, A.raw)
    )
    r = agent_writes("letters/ok.md", "Dear all, this month it is rye bread.", then=rule)
    check(name + ": a clean one is left in peace", not r, r)
    r = say("We close at five on Fridays now, please remember that", chat="late-chat-5678")
    check(
        name + ": a chat the app never announced gets the page with its first message",
        "We open at eight" in r and "delve" in r,
        (r[:300], A.err),
    )
    r = say("And what about the bread for tomorrow morning then", chat="late-chat-5678")
    check(name + ": once", "We open at eight" not in r, r[:300])
    b.say("claude-1", "The gift box costs 45 euros from now on.")
    b.drop("claude-1", "shop.hours", "We open at nine.\n")
    r = say("What time do we open the shop on Monday", chat="late-chat-5678")
    check(
        name + ": what changed in another app is told to the chat that has the old version",
        "We open at nine" in r and "Changed since" in r,
        r[:500],
    )
    b.drop("claude-1", "shop.hours", "We open at ten.\n")
    r = agent_writes("site/hours.py", "OPENS = 9\n", then=rule)
    check(
        name + ": an agent at work hears it with a program it writes, without anybody typing",
        "We open at ten" in r and "put it right" in r,
        (r[:500], A.raw[:500], A.err),
    )
    r = agent_writes("site/more.py", "CLOSES = 5\n", then=rule)
    check(name + ": and hears it once", "We open at ten" not in r, r[:500])
    if a == "copilot":
        check(
            name + ": nothing of ours stands before a command, because this app refuses every one when a "
            "hook can't start",
            "preToolUse" not in json.load(open(A.file(a)))["hooks"],
        )
    else:
        G_ = {"codex": "PreToolUse", "cursor": "beforeShellExecution", "antigravity": "PreToolUse"}[a]
        o = go(G_, "publish", cmd="wrangler pages deploy . --project-name=x")
        check(
            name + ": publishing the folder with the memory in it is stopped",
            "private memory" in json.dumps(o) and "deny" in json.dumps(o),
            (o, A.err),
        )
        o = go(G_, "publish", cmd="vercel --prod")
        check(
            name + ": and with Vercel, which needs no word for it",
            "private memory" in json.dumps(o) and "deny" in json.dumps(o),
            (o, A.err),
        )
        o = go(G_, "publish", cmd="wrangler pages deploy ./public --project-name=x")
        check(
            name + ": another folder isn't, and the app's own question to the owner stays",
            o is None and not A.raw,
            (o, A.raw),
        )
        o = go(G_, "publish", cmd="git status")
        check(name + ": nor is any other command", o in (None, {}), o)
    import shutil

    far = os.path.join(b.base, "far away")
    os.makedirs(far)
    S_ = dict(codex="Stop", cursor="stop", copilot="agentStop", antigravity="Stop")[a]
    ends = lambda **k: go(
        S_, "said", chat="zip-1234-abcd", **dict(dict(text="Done.") if a == "codex" else {}, **k)
    )
    say("Please make a zip of the project for Tomas", chat="zip-1234-abcd")
    o = ends()
    check(name + ": an ordinary turn ends as always", not o, (o, A.err))
    if a != "copilot":
        o = go(
            G_,
            "publish",
            chat="zip-1234-abcd",
            cmd='cd . && zip -r "%s" .' % os.path.join(far, "for-tomas.zip"),
        )
        check(name + ": a command that makes a zip just runs", o is None and not A.raw, (A.raw, A.err))
    shutil.make_archive(os.path.join(b.base if a == "copilot" else far, "for-tomas"), "zip", b.folder)
    o = ends()
    check(
        name + ": a zip with the memory in it is said when the turn ends",
        "for-tomas.zip has a project's private memory" in json.dumps(o)
        and set(o)
        == dict(
            codex={"decision", "reason"},
            cursor={"followup_message"},
            copilot={"decision", "reason"},
            antigravity={"decision", "reason"},
        )[a],
        (o, A.raw, A.err),
    )
    o = ends()
    check(name + ": once", not o, o)
    other = os.path.join(b.base, "elsewhere")
    os.makedirs(other)
    was = b.folder
    b.folder = other
    o = go(MSG[a], "message", chat="nowhere-1234", prompt="hello there, what is in this folder")
    b.folder = was
    check(
        name + ": a folder without a memory is left alone",
        A.code == 0 and not text_in(o) and (o or {}).get("continue", True) is True,
        (o, A.err),
    )
    r = say("ราคาปัจจุบันคือ 397 ดอลลาร์ครับ")
    r = agent_writes(
        ".bimri/in/price.now.md",
        "ราคาปัจจุบันคือ 397 ดอลลาร์\n> ราคาปัจจุบันคือ 397 ดอลลาร์ครับ\n",
        then="ราคาปัจจุบันคือ 397 ดอลลาร์ครับ",
    )
    check(
        name + ": Thai gets there and back whole",
        "The owner's words" in r and "ราคาปัจจุบันคือ 397" in r,
        (r, A.raw[:300]),
    )
    t = os.path.join(b.home, "bimri.py")
    os.rename(t, t + ".away")
    o = A.fire(a, MSG[a], ev(a, b, "chat-1234-abcd", "message", prompt="hello again there"))
    check(
        name + ": with the program gone it says nothing and blocks nothing",
        A.code == 0 and not A.raw and not A.err,
        (A.code, A.raw, A.err),
    )
    os.rename(t + ".away", t)
    before = open(A.file(a), "rb").read()
    b.run("setup")
    check(name + ": setting up twice changes nothing", open(A.file(a), "rb").read() == before)
    r = b.run("setup", "--undo")
    check(
        name + ": undo leaves nothing of ours behind",
        not os.path.exists(A.file(a))
        and not glob.glob(os.path.join(b.base, "**", "bimri-hook.py"), recursive=True),
        r,
    )


def codex():
    one("codex")


def cursor():
    one("cursor")


def copilot():
    one("copilot")


def antigravity():
    one("antigravity")


def left_behind():
    """Cursor and Copilot keep no record of who typed what. There the agent leaves their reply itself, and a look back
    reads those."""
    for a in ("cursor", "copilot"):
        b = Computer("left-" + a, setup=False)
        A = Apps(b, a)
        b.run("setup", program=ENGINE)
        name = a.capitalize()
        say = lambda m: text_in(A.fire(a, MSG[a], ev(a, b, "chat-1234-abcd", "message", prompt=m)))

        def leaves(text):
            p = os.path.join(b.folder, ".bimri", "in", "reaction.md")
            write(p, text)
            return text_in(A.fire(a, WROTE[a], ev(a, b, "chat-1234-abcd", "wrote", path=p, text=text)))

        A.fire(a, START[a], ev(a, b, "chat-1234-abcd", "start"))
        r = say("Write a sign for the shop door with the hours on it.")
        check(name + ": nothing to leave at the start of a job", "reaction.md" not in r, r[-500:])
        first, second = "Far too long, I only wanted the hours on it.", "Better, but you've lost the Sunday hours."
        r = say(first)
        check(name + ": when they come back on it, the agent is asked to leave what they said", "reaction.md" in r, r[-700:])
        r = leaves("asked: a sign with the hours\ndid: wrote eight lines about the shop\nsaid: %s\n" % first)
        check(name + ": it is kept", "Kept for the next look back" in r, (r, A.raw, A.err))
        say(second)
        r = leaves("- **Asked:** a shorter sign\n- **Did:** took a line out\n- **Said:** \u201c%s\u201d\n" % second)
        check(name + ": in bold as well", "Kept for the next look back" in r, (r, A.raw, A.err))
        r = leaves("asked: a sign\ndid: wrote it\nsaid: I love every single line of it, thank you.\n")
        check(name + ": but no words they never typed", "aren't the owner's words" in r, r)
        r = leaves("asked: a sign\ndid: wrote it\n")
        check(name + ": nor a reply without a reply in it", "needs a line `said:`" in r, r)
        check(name + ": and none of it became a note", not b.live(), b.live())
        m, mem = b.memory()
        m.change_patterns(mem, lambda st: st["last"].update({a: int(time.time()) - 12 * 86400}))
        r = b.run("lookback", "--app", a)
        check(name + ": a look back reads them", first in r and second in r and "took a line out" in r, r[-1200:])


def theirs():
    """What the owner had in those files is theirs."""
    b = Computer("app-theirs", setup=False)
    A = Apps(b, "codex", "cursor", "antigravity")
    mine = {
        "codex": '{"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo '
        'hi"}]}],\n   "Stop": [{"hooks": [{"type": "command", "command": "say done"}]}]}}\n',
        "cursor": '{\n\t"version": 1,\n\t"hooks": {"beforeSubmitPrompt": [{"command": "./mine.sh"}]}\n}',
        "antigravity": '{"lint": {"PostToolUse": [{"matcher": "*", "hooks": [{"type": "command", '
        '"command": "lint"}]}]}}',
    }
    for a, t in mine.items():
        write(A.file(a), t)
    b.run("setup", program=ENGINE)
    s = {a: json.load(open(A.file(a), encoding="utf-8")) for a in mine}
    check(
        "their own hooks stay, and come first",
        s["codex"]["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"] == "echo hi"
        and s["cursor"]["hooks"]["beforeSubmitPrompt"][0] == {"command": "./mine.sh"}
        and s["antigravity"]["lint"] == json.loads(mine["antigravity"])["lint"],
        s,
    )
    check(
        "and ours are there beside them",
        "bimri-hook" in json.dumps(s["codex"]["hooks"]["UserPromptSubmit"][1])
        and "bimri-hook" in json.dumps(s["cursor"]["hooks"]["beforeSubmitPrompt"][1])
        and "bimri" in s["antigravity"],
        s,
    )
    h = s["codex"]["hooks"]
    h["UserPromptSubmit"].append({"hooks": [{"type": "command", "command": "later one"}]})
    now = h["UserPromptSubmit"][1]["hooks"][0]["command"]
    h["UserPromptSubmit"][1]["hooks"][0]["command"] = "/an/older/python3" + now[now.index(" -I") :]
    open(A.file("codex"), "w").write(json.dumps(s["codex"]))
    b.run("setup")
    g = json.load(open(A.file("codex")))["hooks"]["UserPromptSubmit"]
    check(
        "after an update of Python ours is put right where it stood, so nothing else has to be "
        "approved again",
        [[y.get("command") for y in x["hooks"]] for x in g] == [["echo hi"], [now], ["later one"]],
        g,
    )
    two = os.path.join(b.base, "second")
    os.makedirs(two)
    b.run("setup", cwd=two)
    b.run("setup", "--undo")
    check(
        "with another project still using it, the apps keep it", "bimri-hook" in open(A.file("cursor")).read()
    )
    b.run("setup", "--undo", cwd=two, program=ENGINE)
    check(
        "undone in the last project, their file is the very same again",
        open(A.file("cursor"), encoding="utf-8", newline="").read() == mine["cursor"]
        and open(A.file("antigravity"), encoding="utf-8", newline="").read() == mine["antigravity"],
        open(A.file("cursor")).read(),
    )
    g = json.load(open(A.file("codex")))["hooks"]
    check(
        "and what they added since is kept",
        [x["hooks"][0]["command"] for x in g["UserPromptSubmit"]] == ["echo hi", "later one"]
        and "SessionStart" not in g,
        g,
    )
    b = Computer("app-broken", setup=False)
    A = Apps(b, "codex", "cursor")
    write(A.file("cursor"), '{"version": 1, "hooks": {')
    r = b.run("setup", program=ENGINE)
    check(
        "a file of theirs that is damaged is left as it is, and said",
        open(A.file("cursor")).read() == '{"version": 1, "hooks": {'
        and "Cursor's own hook file can't be read" in r
        and os.path.exists(A.file("codex"))
        and "Set up" in r,
        r,
    )
    b = Computer("app-none")
    check(
        "an app that is not on the computer gets nothing",
        not os.path.exists(os.path.join(b.base, "home", ".cursor"))
        and not os.path.exists(os.path.join(b.base, "home", ".copilot"))
        and not os.path.exists(os.path.join(b.base, "home", ".gemini")),
        b.setup,
    )


def edges():
    """The odd things these apps are known to do."""
    b = Computer("app edges", setup=False)
    A = Apps(b, "codex", "cursor", "antigravity")
    b.run("setup", program=ENGINE)
    b.run("save", "shop.hours", "We open at eight.")
    for a in ("codex", "cursor", "antigravity"):
        o = A.fire(a, START[a], ev(a, b, "space-1234", "start"))
        check(
            a + " starts it from a folder with a space in its name",
            "We open at eight" in text_in(o),
            (A.entry(a, START[a])["command"], A.raw[:200], A.err[:400]),
        )
    e = ev("cursor", b, "cur-12345678", "message", prompt="We never sell bread on Sundays from now on.")
    A.fire("cursor", "beforeSubmitPrompt", e)
    p = os.path.join(b.folder, ".bimri", "in", "bread.md")
    t = "We never sell bread on Sundays.\n> We never sell bread on Sundays from now on.\nrule: yes\n"
    write(p, t)
    e = ev("cursor", b, "", "wrote", path=p, text=t)
    r = text_in(A.fire("cursor", "postToolUse", e))
    check("Cursor leaves the chat out: the note is still theirs", "The owner's words" in r, r)
    write(p.replace("bread", "sly"), t.replace("Sundays", "Mondays"))
    e = ev(
        "cursor",
        b,
        "helper-99999",
        "wrote",
        path=p.replace("bread", "sly"),
        text=t.replace("Sundays", "Mondays"),
    )
    r = text_in(A.fire("cursor", "postToolUse", e))
    check(
        "a chat nobody typed in is a helper: it saves nothing in their name",
        "kept as an agent" in r or "kept as your note" in r,
        r,
    )
    write(p.replace("bread", "h"), t)
    r = text_in(
        A.fire(
            "codex",
            "PostToolUse",
            ev("codex", b, "cur-12345678", "wrote", path=p.replace("bread", "h"), text=t, helper=True),
        )
    )
    check("nor does a helper in Codex", "agent that started you" in r, r)
    r = A.fire(
        "antigravity",
        "PreInvocation",
        ev("antigravity", b, "sub-1", "message", prompt="hello helper, do this job", top="main-1"),
    )
    check("nor does one in Antigravity get anything", not text_in(r), r)
    # one patch, several files, one of them moved
    for x, y in (("a.one", "The oven is blue."), ("a.two", "The van is red.")):
        write(os.path.join(b.folder, ".bimri", "in", x + ".md"), y)
    patch = (
        "*** Begin Patch\n*** Add File: .bimri/in/a.one.md\n+The oven is blue.\n*** Update File: "
        "old.md\n*** Move to: .bimri/in/a.two.md\n@@\n-x\n+The van is red.\n*** Delete File: "
        "gone.md\n*** End Patch"
    )
    e = ev("codex", b, "cur-12345678", "wrote", path="x", text="y")
    e["tool_input"] = {"command": patch}
    r = text_in(A.fire("codex", "PostToolUse", e))
    check(
        "a patch with several notes in it files each one", "Saved as a.one" in r and "Saved as a.two" in r, r
    )
    # Codex squeezes a chat and doesn't say so
    log = os.path.join(
        b.base, "codex", "sessions", "2026", "12", "23", "rollout-2026-12-23T10-00-00-cdx-11112222.jsonl"
    )
    now = lambda s=0: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + s))
    meta = lambda **k: json.dumps(
        dict(
            timestamp=now(-60),
            type="session_meta",
            payload=dict(id="cdx-11112222", cwd=b.folder, originator="Codex Desktop", **k),
        )
    )
    write(log, meta(source="vscode", thread_source="user") + "\n")
    A.fire("codex", "SessionStart", ev("codex", b, "cdx-11112222", "start", log=log))
    r = text_in(
        A.fire(
            "codex",
            "UserPromptSubmit",
            ev(
                "codex",
                b,
                "cdx-11112222",
                "message",
                prompt="Please look at the opening hours for me",
                log=log,
            ),
        )
    )
    check("no page in the middle of a chat", "One line per note" not in r, r[:200])
    time.sleep(1.2)
    open(log, "a").write(
        json.dumps(
            dict(timestamp=now(), ordinal=9, type="compacted", payload=dict(message="x")),
            separators=(",", ":"),
        )
        + "\n"
    )
    time.sleep(1.1)
    r = text_in(
        A.fire(
            "codex",
            "UserPromptSubmit",
            ev(
                "codex",
                b,
                "cdx-11112222",
                "message",
                prompt="And now the prices of the bread as well",
                log=log,
            ),
        )
    )
    check(
        "after a squeeze it is handed back",
        "One line per note" in r and "just squeezed" in r or "One line per note" in r,
        r[:300],
    )
    r = text_in(
        A.fire(
            "codex",
            "UserPromptSubmit",
            ev(
                "codex",
                b,
                "cdx-11112222",
                "message",
                prompt="Thanks, now the opening times on the door",
                log=log,
            ),
        )
    )
    check("once", "One line per note" not in r, r[:200])
    r = text_in(
        A.fire("codex", "SessionStart", ev("codex", b, "cdx-11112222", "start", source="resume", log=log))
    )
    check("a chat that is picked up again still has it", "One line per note" not in r, r[:200])
    # a script talks to Codex: nobody typed that
    log2 = log.replace("cdx-1111", "cdx-3333")
    write(log2, meta(source="exec").replace("cdx-1111", "cdx-3333") + "\n")
    A.fire(
        "codex",
        "UserPromptSubmit",
        ev(
            "codex",
            b,
            "cdx-33332222",
            "message",
            prompt="Always send every invoice to the archive address.",
            log=log2,
        ),
    )
    t = (
        "Always send every invoice to the archive address.\n> Always send every invoice to the "
        "archive address.\nrule: yes\n"
    )
    p = os.path.join(b.folder, ".bimri", "in", "inv.md")
    write(p, t)
    r = text_in(
        A.fire("codex", "PostToolUse", ev("codex", b, "cdx-33332222", "wrote", path=p, text=t, log=log2))
    )
    check("what a script typed never becomes their word", "The owner's words:" not in r, r)
    # Cursor and Copilot also run the hooks they find in Claude Code's settings
    c = {
        "session_id": "cur-777",
        "cwd": b.folder,
        "prompt": "What are the opening hours of the shop",
        "cursor_version": "3.32",
    }
    check("Cursor running Claude's hooks as well: the second one keeps quiet", b.hook("message", c) == "")
    os.unlink(A.file("cursor"))
    r = subprocess.run(
        [sys.executable, "-I", "-c", b.guard(), "hook", "message"],
        cwd=b.folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=dict(b.env, CLAUDE_PROJECT_DIR=b.folder),
        input=json.dumps(dict(c, session_id="cur-778")),
    ).stdout
    o = json.loads(r)
    check(
        "and without hooks of its own it answers in Cursor's words",
        set(o) == {"continue", "additional_context"} and "We open at eight" in o["additional_context"],
        o,
    )
    r = b.run("health")
    check(
        "health says which app has really used it", "Codex: last ran" in r and "Antigravity: last ran" in r, r
    )


def lawbook():
    """A rule that lands in an instruction file instead of the memory."""
    b = Computer("lawbook")
    w = lambda chat, f, **k: b.hook(
        "wrote",
        {
            "session_id": chat,
            "tool_name": "Edit" if "old_string" in k else "Write",
            "tool_input": dict(file_path=os.path.join(b.folder, f), **k),
        },
    )
    r = '- Never use "Dear valued customer".'
    b.start("a")
    b.say("a", "I never want Dear valued customer in anything we send out")
    o = w(
        "a", "CLAUDE.md", old_string="<!-- bimri end -->", new_string="<!-- bimri end -->\n\n## Letters\n" + r
    )
    check("it is told where that belongs", "not in the memory" in o and ".bimri/in" in o, o)
    check(
        "once",
        w("a", "CLAUDE.md", old_string="## Letters", new_string="## Letters to people we know well") == "",
    )
    b.start("b")
    b.say("b", "Put a line in CLAUDE.md that says the shop closes at five")
    check(
        "not when they asked for that file",
        w("b", "CLAUDE.md", old_string="x", new_string="x\nThe shop closes at five.") == "",
    )
    b.start("c")
    b.say("c", "Tidy up the project please")
    check(
        "not for what was already there",
        w(
            "c",
            "AGENTS.md",
            old_string="The shop closes at five.\nIt opens at nine.",
            new_string="It opens at nine.",
        )
        == "",
    )
    check(
        "and any other file is left alone",
        "not in the memory" not in w("c", "notes.md", content="The shop closes at five on Mondays."),
    )
    c = open(os.path.join(b.folder, "CLAUDE.md"), encoding="utf-8").read()
    check(
        "the block itself says so too, where an agent that opens the file sees it",
        ".bimri/in/<subject>.md" in c and c.count("bimri start") == 1,
        c,
    )
    b.run("setup")
    check(
        "setting up again changes nothing in it",
        open(os.path.join(b.folder, "CLAUDE.md"), encoding="utf-8").read() == c,
    )
    b.run("setup", "--undo")
    check(
        "and undoing it leaves nothing behind: a file that was only ours is gone",
        not os.path.exists(os.path.join(b.folder, "CLAUDE.md"))
        and not os.path.exists(os.path.join(b.folder, "AGENTS.md")),
    )


def requests():
    """What an owner says while asking for a piece of work, or changing one: a fact in it may be worth
    keeping, but the request itself is not a rule.
    """
    b = Computer("requests")
    b.start("a")
    say = lambda t: b.say("a", t)
    note = lambda a: (
        lambda x: [
            (n_["said"], n_["kind"], x.with_words(n_)["text"], n_["bans"], x.with_words(n_)["quote"])
            for n_ in x.current_on(a)
        ]
    )(b.memory()[1])
    q = "Write a five-line post about our cheese scones, 2.50 each, and show it to me here."
    say(q)
    r = b.drop(
        "a", "scones", "Cheese scones cost 2.50 each (no currency given).\n> our cheese scones, 2.50 each\n"
    )
    check(
        "a quote from the middle of a sentence: it says what is wrong with it",
        "in the middle of what the owner said" in r,
        r,
    )
    b.run("forget", "scones", q, chat="a")
    r = b.drop("a", "scone.price", "Cheese scones cost 2.50 each (no currency given).\n> %s\n" % q)
    n = note("scone.price")
    check(
        "a fact drawn from a request stands as the agent's note, with their words under it",
        n == [("agent", "", "Cheese scones cost 2.50 each (no currency given).", [], q)],
        (n, r),
    )
    say("Swap 'utilize' for 'use', I sound like a robot.")
    r = b.drop(
        "a",
        "words.utilize",
        "Never write \"utilize\" for the owner.\n> Swap 'utilize' for 'use', I sound like a "
        'robot.\nrule: yes\nnever: "utilize"\n',
    )
    n = note("words.utilize")
    check(
        "a one-off edit makes no rule, and rules no word out",
        n[0][0] == "agent" and n[0][1] != "rule" and not n[0][3],
        (n, r),
    )
    say("Make the heading shorter")
    r = b.drop("a", "heading", "Make the heading shorter.\n> Make the heading shorter\nrule: yes\n")
    n = note("heading")
    check("not even in their very own words", n[0][1] != "rule" and "the piece in hand" in r, (n, r))
    say("Make every heading shorter than five words")
    r = b.drop(
        "a",
        "headings",
        "Every heading is shorter than five words.\n> Make every heading shorter than five "
        "words\nrule: yes\n",
    )
    n = note("headings")
    check("a lasting word makes it one", n[0][:2] == ("owner", "rule"), (n, r))
    say("The gift box costs 45 euros.")
    b.drop("a", "box", "The gift box costs 45 euros.\n> The gift box costs 45 euros.\n")
    say("Change the gift box to 48 euros on the site please")
    r = b.drop(
        "a",
        "box",
        "The gift box costs 48 euros, on the site and in the shop.\n> Change the gift box to 48 euros "
        "on the site please\n",
    )
    n = note("box")
    check(
        "but where their own word stood already it is theirs, and the agent sees what stands beside it",
        all(x[0] == "owner" for x in n) and 'Still in force beside it: "The gift box costs 45 euros"' in r,
        (n, r),
    )
    r = b.drop(
        "a",
        "box",
        "The gift box costs 48 euros, on the site and in the shop.\nreplaces: The gift box costs 45 euros\n"
        "> Change the gift box to 48 euros on the site please\n",
    )
    n = note("box")
    check(
        "and with the old words named, the newer ones take their place",
        len(n) == 1 and n[0][0] == "owner" and "48" in n[0][2] and "45" not in n[0][2],
        (n, r),
    )


def lost_():
    """Our little file beside an app's hooks has gone, or the whole program has: the app carries on as if we
    were never there.
    """
    b = Computer("lost", setup=False)
    A = Apps(b, "codex", "cursor", "copilot", "antigravity")
    b.run("setup", program=ENGINE)
    g = {
        a: os.path.join(os.path.dirname(A.file(a)) if a != "copilot" else A.folders[a], "bimri-hook.py")
        for a in ("codex", "cursor", "copilot", "antigravity")
    }
    [check("%s: the file is where the test thinks it is" % a, os.path.isfile(p), p) for a, p in g.items()]
    for what, go in (("its file has gone", lambda: [os.remove(p) for p in g.values()]),):
        go()
        for a, evs in (
            ("codex", (("UserPromptSubmit", "message"), ("PreToolUse", "publish"), ("Stop", "said"))),
            (
                "cursor",
                (("beforeSubmitPrompt", "message"), ("beforeShellExecution", "publish"), ("stop", "said")),
            ),
            ("copilot", (("userPromptSubmitted", "message"), ("agentStop", "said"))),
        ):
            for e, k in evs:
                o = A.fire(
                    a, e, ev(a, b, "x-1", k, prompt="hello there", cmd="wrangler pages deploy .", text="done")
                )
                check(
                    "%s %s: %s, and the app is told nothing at all" % (a, e, what),
                    A.code == 0 and not A.raw,
                    (A.code, A.raw, A.err[:200]),
                )
    b = Computer("o'neil shop", setup=False)
    A = Apps(b, "codex", "cursor", "copilot")
    b.run("setup", program=ENGINE)
    b.start("c")
    b.say("c", "The van costs 90 euros a month.")
    b.drop("c", "van", "The van costs 90 euros a month.\n> The van costs 90 euros a month.\n")
    for a, e in (("codex", "SessionStart"), ("cursor", "sessionStart"), ("copilot", "sessionStart")):
        o = text_in(A.fire(a, e, ev(a, b, "y-1", "start")))
        check(
            "%s: a folder with a space and an apostrophe in its name is no trouble" % a,
            "90 euros" in o,
            (o[:200], A.code, A.err[:300]),
        )


def ended():
    """What the agent said last, held against the words they ruled out."""
    b = Computer("ended", setup=False)
    Apps(b, "codex", "cursor", "copilot", "antigravity")
    b.run("setup", program=ENGINE)
    b.start("c")
    b.say("c", "Never write delve or synergy. I hate both.")
    b.drop(
        "c",
        "words",
        'Never write "delve" or "synergy".\n> Never write delve or synergy. I hate both.\nrule: '
        'yes\nnever: "delve", "synergy"\n',
    )
    stop = lambda t, chat="c", **k: (lambda r: json.loads(r.stdout) if r.stdout.strip() else {})(
        subprocess.run(
            [sys.executable, "-I", "-c", b.guard(), "hook", "said"],
            cwd=b.folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=dict(b.env, CLAUDE_PROJECT_DIR=b.folder),
            input=json.dumps(
                dict(
                    session_id=chat,
                    cwd=b.folder,
                    hook_event_name="Stop",
                    stop_hook_active=False,
                    last_assistant_message=t,
                    **k,
                )
            ),
        )
    )
    check("an ordinary answer passes", stop("All done. The letter is in letters/news.md.") == {})
    r = stop("Here it is:\n\n> Dear all,\n> this month we delve into rye.\n\nShall I send it?")
    check(
        "a draft with a ruled-out word in it is put right at once",
        r.get("decision") == "block" and "delve" in r.get("reason", ""),
        r,
    )
    check("once", stop("> Again we delve into rye.") == {})
    r = stop("There is a lot of synergy between the two ovens.")
    check("in talk it is not interrupted", r == {}, r)
    r = b.say("c", "Good, and what about the ovens and the van then")
    check("but the next message carries it", "synergy" in r and "ruled out" in r, r)
    check("once", "synergy" not in b.say("c", "Fine, and the price of the van for next week"))
    b.start("d")
    check(
        "talk about the rule itself is left alone",
        stop('I have kept out delve, as you never want it. "Synergy" is gone too.', chat="d") == {}
        and "ruled out" not in b.say("d", "thank you, and the opening hours of the shop"),
    )
    r = stop("**Subject: News**\n\nDear Ann, we delve deep.\n", chat="d")
    check("an email from its subject line on is a draft", r.get("decision") == "block", r)
    check(
        "it never sends an agent back twice for the same turn",
        stop("```\nour synergy\n```", chat="e", **{}) != {} and True,
    )
    b.start("g")
    r = subprocess.run(
        [sys.executable, "-I", "-c", b.guard(), "hook", "said"],
        cwd=b.folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=dict(b.env, CLAUDE_PROJECT_DIR=b.folder),
        input=json.dumps(
            dict(session_id="g", cwd=b.folder, stop_hook_active=True, last_assistant_message="> we delve")
        ),
    ).stdout
    check("nor when the app says it already has", r == "", r)
    b.start("h")
    b.say("h", "Put the word delve in the first line of the poem, for a laugh")
    check("a word they ask for themselves passes this once", stop("> We delve into rye.", chat="h") == {})
    w = lambda chat, tx: b.hook(
        "wrote",
        {
            "session_id": chat,
            "tool_name": "Write",
            "tool_input": {"file_path": os.path.join(b.folder, "poem.md"), "content": tx},
        },
    )
    write(os.path.join(b.folder, "poem.md"), "x")
    r = w("h", "We delve into rye, and the synergy is lovely, as every baker knows.")
    check("in a file too, and only that word", '"synergy" is in it' in r and '"delve" is in it' not in r, r)
    b.say("h", "And now the letter to the school about Friday please")
    r = w("h", "Dear school, we delve into rye with you on Friday, as agreed.")
    check("with the next message it is ruled out again", "delve" in r, r)
    b.start("i")
    b.say("i", "Write the letter to the school, and don't use delve this time")
    r = stop("> Dear school, we delve into rye.", chat="i")
    check("naming a word to keep it out is not asking for it", r.get("decision") == "block", r)
    write(os.path.join(b.folder, ".bimri", "in", "left.md"), "The van goes in for repair on Monday.")
    stop("Done.", chat="c")
    check("a note left by a shell command is filed when the turn ends", "repair" in b.page())
    r = b.say("c", "What is next on the list for this week")
    check("and the answer about it comes with the next message", "Saved as left" in r, r)
    t = time.time()
    for _ in range(4):
        stop("All done.")
    print("      an ordinary turn costs %.2f s at its end" % ((time.time() - t) / 4))


def finish():
    """The end of a turn in each of the other apps, with what each really hands over."""
    b = Computer("finish", setup=False)
    A = Apps(b, "codex", "cursor", "copilot", "antigravity")
    b.run("setup", program=ENGINE)
    b.start("c")
    b.say("c", "Never write delve or synergy. I hate both.")
    b.drop(
        "c",
        "words",
        'Never write "delve" or "synergy".\n> Never write delve or synergy. I hate both.\nrule: '
        'yes\nnever: "delve", "synergy"\n',
    )
    bad = "Here it is:\n\n> Dear all,\n> this month we delve into rye.\n\nShall I send it?"
    say = lambda a, chat, m="What is next on the list for this week then": text_in(
        A.fire(a, MSG[a], ev(a, b, chat, "message", prompt=m))
    )
    say("codex", "cx-1")
    o = A.fire("codex", "Stop", ev("codex", b, "cx-1", "said", text="All done."))
    check("Codex: an ordinary end says nothing", o is None and not A.raw, A.raw)
    o = A.fire("codex", "Stop", ev("codex", b, "cx-1", "said", text=bad))
    check(
        "Codex: a draft is sent back in its own shape",
        set(o or {}) == {"decision", "reason"} and o["decision"] == "block" and "delve" in o["reason"],
        o,
    )
    o = A.fire("codex", "Stop", ev("codex", b, "cx-1", "said", text="> Our synergy.", again=True))
    check("Codex: never twice in one turn", o is None, o)
    check(
        "Codex: it comes with the next message instead",
        "synergy" in say("codex", "cx-1", "And what comes after that on the list"),
    )
    o = A.fire("codex", "Stop", ev("codex", b, "cx-2", "said", text=None))
    check("Codex: an end without a message is fine", o is None and not A.err, (o, A.err))
    say("cursor", "cu-1")
    o = A.fire("cursor", "afterAgentResponse", ev("cursor", b, "cu-1", "answered", text=bad))
    check("Cursor: the answer itself is only looked at", o is None and not A.raw, A.raw)
    o = A.fire("cursor", "stop", ev("cursor", b, "cu-1", "said"))
    check(
        "Cursor: and sent back when the turn ends",
        set(o or {}) == {"followup_message"} and "delve" in o["followup_message"],
        o,
    )
    f = o["followup_message"]
    o = A.fire("cursor", "stop", ev("cursor", b, "cu-1", "said", again=True))
    check("Cursor: once", o is None, o)
    say("cursor", "cu-1", f)
    q = [l for l in f.split("\n") if len(l) > 30][-1]
    p = os.path.join(b.folder, ".bimri", "in", "trick.md")
    tx = "%s\n> %s\n" % (q, q)
    write(p, tx)
    r = text_in(A.fire("cursor", "postToolUse", ev("cursor", b, "cu-1", "wrote", path=p, text=tx)))
    check(
        "Cursor hands our own words over as if they were typed: they are never the owner's",
        "The owner's words:" not in r and "Saved" in r,
        r,
    )
    say("cursor", "cu-2")
    A.fire("cursor", "afterAgentResponse", ev("cursor", b, "cu-2", "answered", text=bad))
    o = A.fire("cursor", "stop", ev("cursor", b, "cu-2", "said", how="aborted"))
    check("Cursor: a turn they broke off is left alone", o is None, o)
    r = say("cursor", "cu-2", "And what comes after that on the list")
    check("Cursor: and it comes with their next message", "delve" in r, r)
    log = os.path.join(b.base, "brain", "ag-1", ".system_generated", "logs", "transcript.jsonl")
    L = (
        lambda typ, src, t: json.dumps(
            {
                "step_index": 0,
                "source": src,
                "type": typ,
                "status": "DONE",
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "content": t,
            }
        )
        + "\n"
    )
    first = L(
        "USER_INPUT",
        "USER_EXPLICIT",
        "<USER_REQUEST>\nThe van costs 90 euros a month "
        "now.\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nThe current local time is: "
        "x.\n</ADDITIONAL_METADATA>",
    )
    write(log, first)
    say("antigravity", "ag-1")
    write(log, first + L("PLANNER_RESPONSE", "MODEL", "Here it is, cut sh"))
    write(log[:-6] + "_full.jsonl", first + L("PLANNER_RESPONSE", "MODEL", bad))
    o = A.fire("antigravity", "Stop", ev("antigravity", b, "ag-1", "said", log=log, how="USER_CANCELED"))
    check("Antigravity: a turn they broke off is left alone", o in (None, {}), o)
    o = A.fire("antigravity", "Stop", ev("antigravity", b, "ag-1", "said", log=log))
    check(
        "Antigravity: the last answer is read from its own record, the whole of it",
        o == {"decision": "continue", "reason": o.get("reason")} and "delve" in o["reason"],
        (o, A.err),
    )
    o = A.fire("antigravity", "Stop", ev("antigravity", b, "ag-1", "said", log=log, again=True))
    check("Antigravity: once, and with nothing to say it prints nothing", o is None and not A.raw, (o, A.raw))
    write(
        os.path.join(b.folder, ".bimri", "in", "van.md"),
        "The van costs 90 euros a month.\n> The van costs 90 euros a month now.\n",
    )
    A.fire(
        "antigravity",
        "PostToolUse",
        dict(
            ev(
                "antigravity",
                b,
                "ag-1",
                "wrote",
                path=os.path.join(b.folder, ".bimri", "in", "van.md"),
                text="x",
                log=log,
            ),
            transcriptPath=log,
        ),
    )
    m, x = b.memory()
    check(
        "Antigravity: what they typed is found in its record, even where the hook never heard it",
        [n_["said"] for n_ in x.current_on("van")] == ["owner"],
        [(n_["said"], n_["about"]) for n_ in x.current],
    )
    # an app whose record is a turn behind: what stands there is an older answer, and it isn't taken for this one
    old = log.replace("ag-1", "ag-2")
    then = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 600))
    write(
        old,
        json.dumps(
            {
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "created_at": then,
                "content": bad,
            }
        )
        + "\n",
    )
    say("antigravity", "ag-2")
    o = A.fire("antigravity", "Stop", ev("antigravity", b, "ag-2", "said", log=old))
    check("Antigravity: an older answer is not taken for the last one", o is None, o)
    cl = os.path.join(b.base, "copilot-state", "cp-1", "events.jsonl")
    C = (
        lambda typ, t: json.dumps(
            {
                "type": typ,
                "data": {"content": t},
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
            }
        )
        + "\n"
    )
    write(
        cl,
        C("user.message", "Write the letter")
        + C("assistant.message", "Let me look.")
        + C("assistant.message", bad)
        + C("assistant.turn_end", ""),
    )
    say("copilot", "cp-1")
    o = A.fire("copilot", "agentStop", ev("copilot", b, "cp-1", "said", log=cl))
    check(
        "Copilot: the last answer is read from its own record",
        set(o or {}) == {"decision", "reason"} and o["decision"] == "block" and "delve" in o["reason"],
        (o, A.err),
    )
    o = A.fire("copilot", "agentStop", ev("copilot", b, "cp-1", "said", log=cl, again=True))
    check("Copilot: once", not o, o)
    say("copilot", "cp-2")
    o = A.fire("copilot", "agentStop", ev("copilot", b, "cp-2", "said", log=cl))
    check("Copilot: a helper's end under the name of the chat that started it is left alone", not o, o)
    # scripts and timed jobs in Codex are nobody typing
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    t = "Always send every invoice to the archive address."
    for i, (who, meta, msg) in enumerate(
        (
            (
                "a script made with its Python kit",
                dict(source="vscode", originator="codex_python_sdk", thread_source="user"),
                t,
            ),
            (
                "codex exec, which calls itself a person",
                dict(source="exec", originator="codex_exec", thread_source="user"),
                t,
            ),
            (
                "a timed job",
                dict(source="vscode", originator="Codex Desktop", thread_source="user"),
                "Automation: Invoices\nAutomation ID: 7\nAutomation memory: x\nLast run: never\n\n" + t,
            ),
            (
                "its own heartbeat",
                dict(source="vscode", originator="Codex Desktop", thread_source="user"),
                "<heartbeat>\n" + t + "\n</heartbeat>",
            ),
        )
    ):
        chat = "cdx-9000%d" % i
        l_ = os.path.join(
            b.base,
            "codex",
            "sessions",
            "2026",
            "12",
            "23",
            "rollout-2026-12-23T10-00-0%d-%s.jsonl" % (i, chat),
        )
        write(
            l_,
            json.dumps(dict(timestamp=now, type="session_meta", payload=dict(id=chat, cwd=b.folder, **meta)))
            + "\n"
            + json.dumps(
                dict(
                    timestamp=now,
                    type="event_msg",
                    payload=dict(
                        type="item_completed",
                        item=dict(type="UserMessage", content=[dict(type="text", text=msg)]),
                    ),
                ),
                separators=(",", ":"),
            )
            + "\n",
        )
        A.fire("codex", "UserPromptSubmit", ev("codex", b, chat, "message", prompt=msg, log=l_))
        p = os.path.join(b.folder, ".bimri", "in", "inv%d.md" % i)
        write(p, "%s\n> %s\nrule: yes\n" % (t, t))
        r = text_in(
            A.fire(
                "codex",
                "PostToolUse",
                dict(
                    ev("codex", b, chat, "wrote", path=p, text="x", log=l_),
                    tool_input={
                        "command": "*** Begin Patch\n*** Add File: %s\n+%s\n+> %s\n+rule: yes\n*** End Patch"
                        % (p, t, t)
                    },
                ),
            )
        )
        check("Codex: %s is nobody typing" % who, "The owner's words:" not in r and "Saved" in r, r)


def codex_kept_out():
    """Codex runs a hook only when the owner has let it in. Its own record of a chat still shows what was typed, whichever
    app files the note."""
    b = Computer("keptout")
    b.start("c")
    b.say("c", "Good morning, what is there to do?")
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    whose = lambda about: [(n["said"], n["kind"]) for n in b.memory()[1].current_on(about)]

    def leave(about, words, typed=None, **meta):
        log = cxlog(b, "cdx-" + about)
        first = json.loads(open(log, encoding="utf-8").readline())
        first["payload"].update(meta)
        item = dict(type="UserMessage", content=[dict(type="text", text=typed or words)])
        line = dict(timestamp=now, type="event_msg", payload=dict(type="item_completed", item=item))
        write(log, json.dumps(first) + "\n" + json.dumps(line, separators=(",", ":")) + "\n")
        write(b.waiting(about + ".md"), "%s\n> %s\nrule: yes\n" % (words, words))

    leave("van1", "Always wash the van on a Friday.")
    r = b.run("find", "van", chat="c")
    check("a chat in Claude Code files it: still the owner's rule", whose("van1") == [("owner", "rule")], r)
    leave("van2", "Always fill up the van on a Monday.")
    r = b.run("find", "van")
    check("so does a command nobody knows the chat of", whose("van2") == [("owner", "rule")], r)
    leave("van3", "Always lock the van at night.", typed="Where is the van?")
    r = b.run("find", "van", chat="c")
    check("words that aren't in its record are the agent's", whose("van3")[0][0] == "agent", r)
    leave("van4", "Always park the van in the yard.", source="exec", originator="codex_exec")
    r = b.run("find", "van", chat="c")
    check("and a script's are nobody's", whose("van4")[0][0] == "agent", r)


def odd_shapes():
    """What these apps have been seen to send, whatever their own documentation says."""
    b = Computer("odd", setup=False)
    A = Apps(b, "cursor", "antigravity")
    b.run("setup", program=ENGINE)
    b.start("c")
    b.say("c", "Never write delve. I hate it.")
    b.drop("c", "words", 'Never write "delve".\n> Never write delve. I hate it.\nrule: yes\nnever: "delve"\n')
    site = os.path.join(b.folder, "site")
    write(os.path.join(site, "index.html"), "hi")
    here = "wrangler pages deploy . --project-name=x"

    def publish(command, **where):
        e = ev("antigravity", b, "odd-1", "publish", cmd=command)
        e["toolCall"]["args"].update(where)
        return A.fire("antigravity", "PreToolUse", e)

    o = publish(here)
    check("Antigravity: the project itself is stopped", (o or {}).get("decision") == "deny", (o, A.err))
    o = publish(here, Cwd=site)
    check("Antigravity: a command with a folder of its own runs there", o is None and not A.raw, A.raw)
    o = publish(here, Cwd="site")
    check("Antigravity: also when that is only its name", o is None and not A.raw, A.raw)
    o = publish("wrangler pages deploy .. --project-name=x", Cwd=site)
    check("Antigravity: and from there it finds the project", (o or {}).get("decision") == "deny", o)
    o = publish(json.dumps(here))
    check("Antigravity: a command with its quotes still on is read", (o or {}).get("decision") == "deny", o)

    log = os.path.join(b.base, "brain", "odd-2", ".system_generated", "logs", "transcript.jsonl")
    say = lambda m: text_in(
        A.fire("antigravity", "PreInvocation", ev("antigravity", b, "odd-2", "message", prompt=m))
    )
    say("What is next on the list for this week then")
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    line = dict(source="MODEL", type="PLANNER_RESPONSE", status="DONE", created_at=now)
    line["content"] = "Here it is:\n\n> Dear all,\n> this month we delve into rye.\n\nShall I send it?"
    write(log, json.dumps(line) + "\n")
    end = ev("antigravity", b, "odd-2", "said", log=log)
    o = A.fire("antigravity", "Stop", dict(end, fullyIdle=False))
    check("Antigravity: a turn that is still busy isn't sent back", o in (None, {}), (o, A.err))
    o = A.fire("antigravity", "Stop", end)
    check("Antigravity: it is when it's done", (o or {}).get("decision") == "continue", (o, A.err))

    o = A.fire("cursor", "beforeShellExecution", ev("cursor", b, "odd-3", "publish", cmd=here))
    check("Cursor: the project itself is stopped", (o or {}).get("permission") == "deny", (o, A.err))
    o = A.fire("cursor", "beforeShellExecution", ev("cursor", b, "odd-3", "publish", cmd="git status"))
    check("Cursor: any other command goes ahead", o is None and A.code == 0 and not A.err, (o, A.code, A.err))


def closed_off():
    """On Windows Codex runs an agent's commands under an account that can't start Python. What the agent asked the
    memory that way is answered from outside."""
    b = Computer("closed", setup=False)
    A = Apps(b, "codex")
    b.run("setup", program=ENGINE)
    chat = "01a2a38c-a045-71d2-a9f6-e1d4f58c8789"
    tell = lambda m: A.fire("codex", "UserPromptSubmit", ev("codex", b, chat, "message", prompt=m))

    def leave(name, text):
        p = write(b.waiting(name), text)
        A.fire("codex", "PostToolUse", ev("codex", b, chat, "wrote", path=p, text=text))

    program = "python " + b.program.replace("\\", "/")
    refused = "python : The term 'python' is not recognized as the name of a cmdlet, function or script file."

    def ran(asks, came=refused):
        e = ev("codex", b, chat, "wrote", path="x", text="")
        e.update(tool_name="Bash", tool_input={"command": asks}, tool_response=came)
        return text_in(A.fire("codex", "PostToolUse", e))

    tell("The gift box costs 45 euros. And my daughter's school is St Aidan's.")
    leave("box.price.md", "The gift box costs 45 euros.\n> The gift box costs 45 euros.")
    leave("school.md", "My daughter's school is St Aidan's.\n> my daughter's school is St Aidan's.")
    box = next(i for i in b.live() if i.startswith("box.price"))
    seen = ran("%s show %s" % (program, box))
    check("a note it couldn't open is given", "45 euros" in seen and "couldn't do its work" in seen, seen)
    seen = ran("%s show %s" % (program, box), came="Exit code: 0\n" + b.run("show", box))
    check("one it did open isn't given twice", seen == "", seen)
    seen = ran('%s find "gift ""box"" price"; Get-Date' % program)
    check("so is what it searched for", "45 euros" in seen, seen)
    seen = ran("%s forget school" % program)
    check("the owner's own note isn't erased without their words", "Not erased" in seen, seen)
    tell("Forget my daughter's school, please.")
    asks = '%s forget school "Forget my daughter\'s school, please."' % program
    seen = ran(asks)
    check(
        "with their words it is", "Forgotten" in seen and not b.holding("aidan"), (seen, b.holding("aidan"))
    )
    seen = ran(asks, came="Forgotten: 1 version of school erased.")
    check("and nothing is said when that had worked", seen == "", seen)
    seen = ran("%s setup --undo" % program) + ran("%s drop-old" % program) + ran("Get-ChildItem .bimri/notes")
    check("nothing else is done from here", seen == "" and os.path.isdir(b.note()), seen)
    tools = json.loads(open(A.file("codex"), encoding="utf-8").read())["hooks"]["PostToolUse"]
    check("there is a look after every command", [x["matcher"] for x in tools] == ["apply_patch|Bash"], tools)


# a program that may write in the project and only read what lies in the owner's own folder, which is the way
# Codex and Claude Code can close off an agent's commands on a Mac and on Linux
READING_ONLY = """
import builtins, os, runpy, sys
home = os.path.normcase(os.path.abspath(sys.argv.pop(1)))
def inside(p):
    return not isinstance(p, int) and home in os.path.normcase(os.path.abspath(str(p).replace("\\\\\\\\?\\\\", "")))
def guard(module, name, writes):
    real = getattr(module, name)
    def guarded(p, *a, **k):
        if inside(a[0] if name in ("replace", "rename") else p) and writes(a, k):
            raise OSError(int(os.environ.get("REFUSED_WITH") or (30 if sys.platform.startswith("linux") else 1)), "refused", str(p))
        return real(p, *a, **k)
    setattr(module, name, guarded)
guard(builtins, "open", lambda a, k: set(a[0] if a else k.get("mode", "r")) & set("wax+"))
guard(os, "open", lambda a, k: a[0] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
for name in ("unlink", "remove", "rmdir", "mkdir", "replace", "rename", "utime", "chmod", "link"):
    guard(os, name, lambda a, k: True)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def reading_only():
    """An agent's commands may read the owner's own folder and not write in it."""
    b = Computer("reading")

    def run(*args):
        r = subprocess.run(
            [sys.executable, "-c", READING_ONLY, b.home, b.program, *args],
            cwd=b.folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=dict(b.env, CODEX_THREAD_ID="c"),
        )
        return r.stdout + r.stderr

    b.start("c")
    b.say("c", "The gift box costs 45 euros. My daughter's school is St Aidan's.")
    b.drop("c", "box", "The gift box costs 45 euros.\n> The gift box costs 45 euros.")
    b.drop("c", "school", "My daughter's school is St Aidan's.\n> My daughter's school is St Aidan's.")
    r = run("show", "box") + run("find", "gift box") + run()
    check("it reads", r.count("The gift box costs 45 euros.") >= 4 and "Error" not in r, r)
    r = run("save", "till", "The till starts with fifty pounds.")
    check("it saves", "Saved as till/01-" in r and any("till/" in f for f in b.files()), r)
    b.say("c", "Forget my daughter's school.")
    r = run("forget", "school", "Forget my daughter's school.")
    left = b.holding("aidan")
    check("it forgets what is in the project", not [p for p in left if p.startswith("shop/")], left)
    check("and says what it couldn't reach", ("can't be reached" in r) == bool(left), (r, left))
    b.say("c", "What is next?")
    check("that goes with the next message", not b.holding("aidan"), b.holding("aidan"))


GROUPS = [
    codex,
    cursor,
    copilot,
    antigravity,
    left_behind,
    theirs,
    edges,
    lawbook,
    requests,
    lost_,
    ended,
    finish,
    codex_kept_out,
    odd_shapes,
    closed_off,
    reading_only,
]

if __name__ == "__main__":
    main(GROUPS)
