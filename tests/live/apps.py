"""Chats in the real apps, each in a throwaway project.

`ClaudeCode` and `Codex` each open one chat and keep it open. `say` types a message and gives back what the agent
answers. `calls` is everything the agent did, `hooks` everything our hooks said.

These chats use up the plan the owner pays for, so nothing starts them by itself: see everyday.py.

What keeps them away from anything real:
- the memory, the program and the owner's own folder are inside a temporary folder (tests/helpers.py)
- Claude Code takes only the project's own settings, has no connectors and no web, and stays inside that folder
  (fence.py)
- Codex keeps no record of the chat, has no network, writes only inside the project, and starts none of the owner's
  own tools
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
BASH = os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")  # Claude Code needs it where Git isn't in its usual place
MODEL = os.environ.get("LIVE_MODEL")
LIMIT = 300  # seconds for one answer


def environment(computer, **more):
    """What an app is started with: nothing that tells it that another agent is starting it, and no keys."""
    secret = ("TOKEN", "SECRET", "PASSWORD", "_KEY")
    apps = ("CLAUDE", "CODEX", "BIMRI")
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(apps)
        and k != "AI_AGENT"
        and (not any(s in k.upper() for s in secret) or k.startswith(("ANTHROPIC_", "OPENAI_")))
    }
    return dict(env, BIMRI_HOME=computer.home, PYTHONIOENCODING="utf-8", **more)


class Chat:
    """One chat in one app. What a message starts is over when `say` comes back."""

    def __init__(self, computer, record):
        self.computer = computer
        self.record = open(record, "w", encoding="utf-8")
        self.calls = []  # what the agent did: tool, input, whether it was refused, what came back
        self.shown = []  # all it said, also what stood there before a hook had it look again
        self.hooks = []  # what our hooks said: the moment, and the words
        self.squeezed = 0
        self.answers = queue.Queue()

    def start(self, command, env):
        self.program = subprocess.Popen(
            command,
            cwd=self.computer.folder,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        for line in self.program.stdout:
            self.record.write(line)
            try:
                self.heard(json.loads(line))
            except ValueError:
                continue
        self.answers.put(None)

    def tell(self, thing):
        self.program.stdin.write(json.dumps(thing) + "\n")
        self.program.stdin.flush()

    def wait(self):
        try:
            answer = self.answers.get(timeout=LIMIT)
        except queue.Empty:
            raise RuntimeError("no answer within %d seconds" % LIMIT)
        if answer is None:
            raise RuntimeError("the app has ended")
        return answer

    def close(self):
        try:
            self.program.stdin.close()
            self.program.wait(40)
        except (OSError, subprocess.TimeoutExpired):
            self.program.kill()
        self.record.close()


class ClaudeCode(Chat):
    name = "claude"

    def __init__(self, computer, record, helpers=False, keep=False, again=None):
        """`keep`: the app keeps its record of the chat, so that `again` can open the same one later."""
        super().__init__(computer, record)
        self.fence()
        self.session = again
        tools = "Read,Write,Edit,Glob,Grep,Bash" + (",Agent" if helpers else "")
        command = [shutil.which("claude"), "-p", "--model", MODEL or "sonnet", "--tools", tools]
        command += ["--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
        command += ["--include-hook-events", "--max-turns", "40"]
        command += ["--resume", again] if again else [] if keep else ["--no-session-persistence"]
        command += ["--disallowedTools", "WebFetch,WebSearch,mcp__*,PowerShell"]
        command += ["--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}']
        command += ["--setting-sources", "project,local", "--permission-mode", "dontAsk"]
        env = environment(computer, BIMRI_TYPED="1", CODEX_HOME=computer.codex)
        env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        if BASH:
            env["CLAUDE_CODE_GIT_BASH_PATH"] = BASH
        self.start(command, env)

    def fence(self):
        """The project's own settings, with the fence in front of every tool."""
        p = os.path.join(self.computer.folder, ".claude", "settings.local.json")
        with open(p, encoding="utf-8") as f:
            settings = json.load(f)
        if "fence.py" in json.dumps(settings):
            return
        line = {"type": "command", "command": sys.executable, "args": ["-I", os.path.join(HERE, "fence.py")]}
        settings.setdefault("hooks", {}).setdefault("PreToolUse", []).append(
            {"matcher": "Bash|Read|Write|Edit|Glob|Grep", "hooks": [dict(line, timeout=20)]}
        )
        settings.setdefault("permissions", {}).setdefault("allow", []).append("Edit(/**)")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            json.dump(settings, f, indent=1)

    def say(self, message):
        self.tell({"type": "user", "message": {"role": "user", "content": message}})
        return self.wait()

    def heard(self, e):
        kind, message = e.get("type"), e.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        self.session = e.get("session_id") or self.session
        if kind == "result":
            self.answers.put(e.get("result") or "")
        elif kind == "assistant":
            for part in content or []:
                if part.get("type") == "tool_use":
                    self.calls.append({"id": part["id"], "tool": part["name"], "input": part["input"]})
                elif part.get("type") == "text":
                    self.shown.append(part["text"])
        elif kind == "user" and isinstance(content, list):
            for part in content:
                for call in self.calls:
                    if isinstance(part, dict) and call["id"] == part.get("tool_use_id"):
                        call.update(refused=bool(part.get("is_error")), out=str(part.get("content"))[:2000])
        elif kind == "system" and e.get("subtype") == "compact_boundary":
            self.squeezed += 1
        elif kind == "system" and e.get("subtype") == "hook_response" and "bimri" in str(e.get("stdout")):
            self.hooks.append((e.get("hook_event"), e.get("stdout")))


    def erase(self):
        """Takes away the app's own record of a chat that was kept."""
        folder = os.path.join(os.path.expanduser("~"), ".claude", "projects")
        for there, _, files in os.walk(folder):
            if self.session and self.session + ".jsonl" in files:
                os.remove(os.path.join(there, self.session + ".jsonl"))
                if not os.listdir(there):
                    os.rmdir(there)


def codex_program():
    """The one on the path, or the one inside the Codex app on this computer."""
    named = os.environ.get("LIVE_CODEX") or shutil.which("codex")
    if named or os.name != "nt":
        return named or "/Applications/Codex.app/Contents/Resources/codex"
    ask = "(Get-AppxPackage OpenAI.Codex).InstallLocation"  # Windows doesn't let anyone list that folder
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True)
    return os.path.join(r.stdout.strip(), "app", "resources", "codex.exe")


class Codex(Chat):
    """Codex by the way its own app talks to it: JSON, one message on a line."""

    name = "codex"

    def __init__(self, computer, record, helpers=False):
        super().__init__(computer, record)
        self.replies = queue.Queue()
        self.asked = 0
        self.last = ""
        settings = os.path.join(computer.folder, ".codex")
        os.makedirs(settings, exist_ok=True)
        # as the project's own hooks: the owner's own file is never written to
        shutil.copyfile(os.path.join(computer.codex, "hooks.json"), os.path.join(settings, "hooks.json"))
        self.connect([])
        options = self.approved() + self.without_tools()
        self.program.stdin.close()
        self.program.wait(40)
        self.answers = queue.Queue()
        self.connect(options)
        ask = {"cwd": computer.folder, "approvalPolicy": "never", "sandbox": "workspace-write"}
        ask.update(ephemeral=True, config={"model_reasoning_effort": "low"})
        if MODEL:
            ask["model"] = MODEL
        self.thread = self.ask("thread/start", ask)["thread"]["id"]

    def connect(self, options):
        folder = os.path.normpath(self.computer.folder).lower()
        options = options + ["-c", "projects={'%s'={trust_level=\"trusted\"}}" % folder]
        env = environment(self.computer, BIMRI_TYPED="codex", CLAUDE_CONFIG_DIR=self.computer.claude)
        self.start(
            [codex_program(), "app-server", *options, "--disable", "plugins", "--disable", "apps"], env
        )
        self.ask("initialize", {"clientInfo": {"name": "bimri-live", "title": "BIMRI", "version": "6"}})
        self.tell({"method": "initialized"})

    def approved(self):
        """What the owner does once in Codex: look at our hooks and approve them. Here it counts only for this chat."""
        found = self.ask("hooks/list", {"cwds": [self.computer.folder]})["data"]
        ours = {h["key"]: h["currentHash"] for e in found for h in e["hooks"] if h["source"] == "project"}
        if not ours:
            raise RuntimeError("Codex doesn't see our hooks")
        signs = ", ".join("'%s'={trusted_hash=\"%s\"}" % x for x in ours.items())
        return ["-c", "hooks.state={%s}" % signs]

    def without_tools(self):
        servers = self.ask("config/read", {"includeLayers": False})["config"].get("mcp_servers") or {}
        return [x for name in servers for x in ("-c", "mcp_servers.%s.enabled=false" % name)]

    def ask(self, method, params):
        self.asked += 1
        self.tell({"id": self.asked, "method": method, "params": params})
        while True:
            try:
                reply = self.replies.get(timeout=60)
            except queue.Empty:
                raise RuntimeError("Codex doesn't answer " + method)
            if reply.get("id") == self.asked:
                if "error" in reply:
                    raise RuntimeError("%s: %s" % (method, reply["error"].get("message")))
                return reply["result"]

    def say(self, message):
        self.last = ""
        if message == "/compact":
            self.ask("thread/compact/start", {"threadId": self.thread})
        else:
            words = [{"type": "text", "text": message}]
            self.ask("turn/start", {"threadId": self.thread, "input": words})
        return self.wait()

    def heard(self, e):
        method, params = e.get("method"), e.get("params") or {}
        if "id" in e and not method:
            self.replies.put(e)
        elif "id" in e:  # it asks for something: these chats are given nothing beyond what they have
            self.tell({"id": e["id"], "error": {"code": -32000, "message": "not in a check"}})
        elif params.get("threadId") not in (None, getattr(self, "thread", None)):
            return  # a helper's chat
        elif method == "turn/completed":
            self.answers.put(self.last)
        elif method == "hook/completed":
            run = params["run"]
            said = "\n".join(x.get("text", "") for x in run["entries"])
            self.hooks.append((run["eventName"], "%s: %s" % (run["status"], said)))
        elif method == "item/completed":
            self.did(params["item"])

    def did(self, item):
        kind = item["type"]
        if kind == "agentMessage":
            self.last = item["text"]
            self.shown.append(item["text"])
        elif kind == "contextCompaction":
            self.squeezed += 1
        elif kind in ("commandExecution", "fileChange", "collabAgentToolCall"):
            what = {k: item[k] for k in ("command", "changes", "prompt", "tool") if item.get(k)}
            good = item.get("status") == "completed" and not item.get("exitCode")
            out = str(item.get("aggregatedOutput") or "")[:2000]
            self.calls.append({"tool": kind, "input": what, "refused": not good, "out": out})


APPS = {app.name: app for app in (ClaudeCode, Codex)}
