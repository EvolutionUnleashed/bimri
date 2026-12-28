"""A throwaway computer for every check: an owner's own folder, a project in it, and the apps that start the
memory's hooks.

Nothing here ever touches a memory you really use. Every program that gets started is told that the owner's
folder, Claude's settings and Codex's settings are inside a temporary folder, and that folder goes afterwards.
"""
import atexit
import datetime
import glob
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.name == "nt"
PYTHON = sys.executable
# the program that is checked: this repository's own, or another one to compare it with
ENGINE = os.path.abspath(os.environ.get("BIMRI_ENGINE") or os.path.join(os.path.dirname(HERE), "bimri.py"))
VERSION5 = os.path.join(HERE, "version5")  # version 5's own program, for everything about moving in

if os.environ.get("BIMRI_TESTS"):  # run.py made a folder for every group, inside one for all of them
    TEMP = os.environ["BIMRI_TESTS"]
    SHARED = os.path.dirname(TEMP)
else:
    TEMP = SHARED = tempfile.mkdtemp(prefix="bimri-tests-")
    if not os.environ.get("KEEP"):
        atexit.register(lambda: wipe(TEMP) or print("Still held by another program: " + TEMP))

for name in list(os.environ):  # an app these checks are started from must not be taken for one of theirs
    if name.startswith(("CLAUDE", "CODEX", "CURSOR", "COPILOT", "BIMRI_")) and name not in (
        "BIMRI_ENGINE",
        "BIMRI_TESTS",
    ):
        del os.environ[name]


def wipe(p, patience=10):
    """Is it gone? A program that has just ended can hold on to its folder for a while."""

    def force(function, path, _):
        os.chmod(path, 0o700)
        function(path)

    until = time.time() + patience
    while os.path.isdir(p):
        try:
            shutil.rmtree(p, onerror=force)
        except OSError:
            if time.time() > until:
                return False
            time.sleep(0.5)
    return True


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, text, age=0, mode="w", encoding="utf-8"):
    """`age`: how many seconds ago it was written."""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode, encoding=encoding, newline="\n") as f:
        f.write(text)
    if age:
        os.utime(p, (time.time() - age,) * 2)
    return p


def number_of(p):
    """The long number that is published with a file, and shows it is that file."""
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def pages(folder):
    """Both pages of a memory, as one text."""
    both = (os.path.join(folder, ".bimri", x) for x in ("page.md", "now.md"))
    return "".join(read(p) for p in both if os.path.isfile(p))


def very_long(p):
    """The same path, also when it is longer than the 260 characters Windows takes."""
    p = os.path.abspath(p)
    if not WINDOWS or p.startswith("\\\\?"):
        return p
    return "\\\\?\\UNC" + p[1:] if p.startswith("\\\\") else "\\\\?\\" + p


def network_name(p):
    """The same folder by the name this computer's drive has on the network, where Windows gives it one."""
    p = os.path.abspath(p)
    name = "\\\\localhost\\%s$%s" % (p[0], p[2:])
    return name if WINDOWS and p[1] == ":" and os.path.isdir(name) else ""


def link_folder(link, target):
    """A folder that is really another folder: a junction on Windows, a link anywhere else. A network drive
    has no such thing, and then this says so."""
    if WINDOWS:
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", os.path.normpath(link), os.path.normpath(target)],
            capture_output=True,
        )
    else:
        os.symlink(target, link)
    return os.path.isdir(link)


def unlink_folder(link):
    os.rmdir(link) if WINDOWS else os.unlink(link)


class Closed:
    """A file that nobody else can read for a while: locked on Windows, without permission anywhere else."""

    def __init__(self, path):
        self.path = path

    def __enter__(self):
        if WINDOWS:
            import msvcrt

            self.file = open(self.path, "r+b")
            msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1000)
        else:
            self.file = open(self.path, "rb")
            os.fchmod(self.file.fileno(), 0)

    def __exit__(self, *_):
        if not WINDOWS:  # it may have another name by now
            os.fchmod(self.file.fileno(), 0o600)
        self.file.close()


class Locked:
    """A program that has version 5's own lock, taken the way it takes it on this kind of computer."""

    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.file = open(self.path, "r+b")
        if WINDOWS:
            import msvcrt

            msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def __exit__(self, *_):
        if WINDOWS:
            import msvcrt

            self.file.seek(0)
            msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
        self.file.close()


def hold_open(path):
    """Another program has the file open and lets nobody else near it, as only Windows can. Gives back a function
    that lets go."""
    if not WINDOWS:
        return lambda: None
    import ctypes

    handle = ctypes.windll.kernel32.CreateFileW(path, 0x80000000, 0, None, 3, 0, None)
    return lambda: ctypes.windll.kernel32.CloseHandle(handle)


ONE_AT_A_TIME = threading.Lock()


def load(folder, claude=None, codex=None):
    """The program itself, loaded for a check that has to look or reach inside. `folder`: its .bimri folder. It reads
    where that is as it loads, so two live situations that run side by side may not load it in the same moment.
    """
    base = os.path.dirname(folder)
    with ONE_AT_A_TIME:
        os.environ["BIMRI_HOME"] = folder
        os.environ["BIMRI_TYPED"] = "1"
        os.environ["CLAUDE_CONFIG_DIR"] = claude or os.path.join(base, "claude-config")
        os.environ["CODEX_HOME"] = codex or os.path.join(base, "codex")
        load.count = getattr(load, "count", 0) + 1
        spec = importlib.util.spec_from_file_location("bimri_%d" % load.count, ENGINE)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module


def put_in_version5(folder, env=None):
    """Version 5's own installation. It gives Python five seconds to start, and a busy computer may need more."""
    for _ in range(6):
        r = subprocess.run(
            [PYTHON, os.path.join(VERSION5, "bimri-engine.py"), "install", "--target", folder],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        if "five-second" not in r.stdout + r.stderr:
            break
    assert r.returncode == 0, r.stdout + r.stderr


class Computer:
    """One owner's computer, with one project on it."""

    def __init__(self, name, project="shop", setup=True):
        self.base = os.path.join(TEMP, name)
        wipe(self.base)
        self.home = os.path.join(self.base, "home", ".bimri")
        self.folder = os.path.join(self.base, project)
        os.makedirs(self.folder)
        self.claude = os.path.join(self.base, "claude-config")
        self.codex = os.path.join(self.base, "codex")
        self.program = os.path.join(self.home, "bimri.py")
        self.env = dict(
            os.environ,
            BIMRI_HOME=self.home,
            BIMRI_TYPED="1",  # somebody is typing, though no app is there to say so
            BIMRI_LOUD="1",  # a hook that fails says so here
            CLAUDE_CONFIG_DIR=self.claude,
            CODEX_HOME=self.codex,
            PYTHONIOENCODING="utf-8",
        )
        if setup:
            self.setup = self.run("setup", program=ENGINE)

    def folder_beside(self, name):
        """Another project on the same computer, with a memory of its own."""
        folder = os.path.join(self.base, name)
        os.makedirs(folder)
        self.run("setup", cwd=folder)
        return folder

    def note(self, *parts):
        return os.path.join(self.folder, ".bimri", "notes", *parts)

    def waiting(self, *parts):
        return os.path.join(self.folder, ".bimri", "in", *parts)

    def run(self, *args, program=None, cwd=None, chat="", stdin=None, **env):
        """A command an agent types. `chat`: the chat it is typed in. How it ended is in `code`."""
        env = dict(self.env, **env)
        if chat:
            env["CLAUDE_CODE_SESSION_ID"] = chat
        r = subprocess.run(
            [PYTHON, "-I", program or self.program, *args],
            cwd=cwd or self.folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            input=stdin,
        )
        self.code = r.returncode
        return (r.stdout + ("\nERR " + r.stderr if r.stderr.strip() else "")).strip()

    def hook(self, kind, event, project=None, **env):
        """What an app does at one moment: it starts the memory's line, and gives its agent what comes back."""
        event = dict({"cwd": self.folder}, **event)
        env = dict(self.env, CLAUDE_PROJECT_DIR=project or self.folder, **env)
        if project == "":
            env.pop("CLAUDE_PROJECT_DIR")
        r = subprocess.run(
            [PYTHON, "-I", "-c", self.guard(), "hook", kind],
            cwd=event["cwd"] if os.path.isdir(event["cwd"]) else self.folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            input=json.dumps(event),
        )
        if r.returncode or r.stderr.strip():
            return "HOOK FAILED %s %s" % (r.returncode, r.stderr[-1500:])
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def guard(self):
        """The very line the app starts, taken from the program that is installed on this computer."""
        source = read(self.program if os.path.isfile(self.program) else ENGINE)
        return re.search(r"(?sm)^GUARD = \"\"\"(.*?)\"\"\"", source).group(1)

    def start(self, chat, source="startup", cwd=None, codex=None, **more):
        event = {"session_id": chat, "source": source}
        event.update({k: v for k, v in (("cwd", cwd), ("codex", codex)) if v is not None})
        return self.hook("start", event, **more)

    def say(self, chat, message, cwd=None, transcript_path=None, **more):
        event = {"session_id": chat, "prompt": message}
        event.update({k: v for k, v in (("cwd", cwd), ("transcript_path", transcript_path)) if v is not None})
        return self.hook("message", event, **more)

    def drop(self, chat, name, text, where=None, tool="Write", cwd=None, transcript_path=None, **more):
        """An agent saves a note: it writes a small file in the memory's own `in` folder."""
        if not (name.endswith(".md") or re.search(r"\.\w+$", name) and name.count(".") != 1):
            name += ".md"
        p = write(os.path.join(where or self.waiting(), name), text)
        event = {"session_id": chat, "tool_name": tool, "tool_input": {"file_path": p, "content": text}}
        if tool != "Write":
            event["tool_input"] = {"command": "cat > .bimri/in/x"}
        event.update({k: v for k, v in (("cwd", cwd), ("transcript_path", transcript_path)) if v is not None})
        return self.hook("wrote", event, **more)

    def wrote(self, chat, path, text, **more):
        """An agent writes any other file. The file itself isn't made."""
        inputs = {"file_path": os.path.join(self.folder, path), "content": text}
        return self.hook("wrote", {"session_id": chat, "tool_name": "Write", "tool_input": inputs}, **more)

    def quick(self, most, work):
        """Does it take less time than so many ordinary messages? Everything takes longer on a computer that has other
        things to do, so both are timed at the same moment. Gives back the seconds, and whether it was quick.
        """

        def seconds(f):
            began = time.time()
            f()
            return time.time() - began

        ordinary = lambda: self.say("pace", "hello")
        before, took = seconds(ordinary), seconds(work)
        return took, took < most * max(before, seconds(ordinary))

    def page(self):
        return pages(self.folder)

    def room(self, **sizes):
        """Make the pages of this memory smaller, so that a note has to arrive by itself: room(notes=600)."""
        source = read(self.program)
        for name, size in sizes.items():
            name = name.strip("_").upper()
            line = "ROOM_%s = %d" % (name, size)
            source, n = re.subn(r"(?m)^ROOM_%s = \d+" % name, line, source)
            assert n == 1, name
        write(self.program, source)

    def memory(self):
        """The program, and what this project's memory holds."""
        module = load(self.home, self.claude, self.codex)
        return module, module.Memory(self.folder)

    def live(self):
        return {n["id"]: n for n in self.memory()[1].live}

    def says(self):
        """What stands on each subject."""
        return {n["about"]: n["text"] for n in self.live().values()}

    def files(self):
        found = glob.glob(os.path.join(self.note(), "**", "*.md"), recursive=True)
        return sorted(os.path.relpath(p, self.folder).replace("\\", "/") for p in found)

    def holding(self, word, where=None):
        """Every file on this computer with a word in it."""
        out = []
        for folder, _, names in os.walk(where or self.base):
            for name in names:
                p = os.path.join(folder, name)
                with open(p, encoding="utf-8", errors="replace") as f:
                    if word.lower() in f.read().lower():
                        out.append(os.path.relpath(p, self.base).replace("\\", "/"))
        return out


class Apps:
    """The other agent apps on the same computer, each started the way that app starts a hook: its own file, its
    own shell, its own words."""

    def __init__(self, computer, *apps):
        self.computer = computer
        self.user = os.path.join(computer.base, "home")
        self.folders = {
            "codex": computer.codex,
            "cursor": os.path.join(self.user, ".cursor"),
            "copilot": os.path.join(self.user, ".copilot"),
            "antigravity": os.path.join(self.user, ".gemini", "antigravity"),
        }
        for app in apps:
            os.makedirs(self.folders[app], exist_ok=True)

    def file(self, app):
        return {
            "codex": os.path.join(self.folders["codex"], "hooks.json"),
            "cursor": os.path.join(self.user, ".cursor", "hooks.json"),
            "copilot": os.path.join(self.user, ".copilot", "hooks", "bimri.json"),
            "antigravity": os.path.join(self.user, ".gemini", "config", "hooks.json"),
        }[app]

    def entry(self, app, event, kind=""):
        settings = json.loads(read(self.file(app)))
        for h in (settings["bimri"] if app == "antigravity" else settings["hooks"])[event]:
            text = json.dumps(h)
            if "bimri-hook" in text and (
                " hook " + kind in text or '"hook", "%s"' % kind in text or not kind
            ):
                return h["hooks"][0] if "hooks" in h else h
        raise LookupError("%s has no hook of ours for %s %s" % (app, event, kind))

    def command(self, app, entry):
        """How the app starts it. Off Windows every one of them hands the line to a plain shell."""
        if app == "copilot":
            return [entry["exec"]] + entry["args"]
        if not WINDOWS:
            return ["sh", "-c", entry["command"]]
        if app == "antigravity":
            return ["cmd", "/c", entry["command"]]
        return ["powershell", "-NoProfile", "-Command", entry["command"]]

    def fire(self, app, event, data, env=None, cwd=None, kind=""):
        """Run it as the app does, and give back exactly what the app would read."""
        r = subprocess.run(
            self.command(app, self.entry(app, event, kind)),
            input=json.dumps(data, ensure_ascii=False).encode("utf-8"),
            capture_output=True,
            cwd=cwd or self.computer.folder,
            env=dict(self.computer.env if env is None else env),
        )
        self.code = r.returncode
        self.raw = r.stdout.decode("utf-8", "replace").strip()
        self.err = r.stderr.decode("utf-8", "replace")
        # Windows' own word about a folder on a network drive
        self.err = re.sub(r"(?s)^'\\\\.{1,600}Defaulting to Windows directory\.", "", self.err).strip()
        try:
            self.out = json.loads(self.raw) if self.raw else None
        except ValueError:
            self.out = {"BROKEN": self.raw[:400]}
        return self.out


def text_in(answer):
    """The text an app would hand to its agent, wherever in the answer it sits."""
    if not answer:
        return ""
    return (
        (answer.get("hookSpecificOutput") or {}).get("additionalContext")
        or answer.get("additional_context")
        or answer.get("additionalContext")
        or "".join(s["systemMessage"]["systemMessage"] for s in answer.get("injectSteps", []))
    )


TODAY = datetime.date.today()


def in_days(n):
    return TODAY + datetime.timedelta(days=n)


def day_month(day, how="%d %B"):
    """The way people write a day: "14 January". A date typed into a check is over one day, and then the check is."""
    return day.strftime(how).lstrip("0").replace(" 0", " ")


def seed(
    computer,
    about,
    text,
    said="owner",
    kind="",
    when=None,
    n=1,
    never="",
    until="",
    quote="",
    replaces=None,
    **more,
):
    """A note that is there as if it had been saved long ago. Gives back its name."""
    name = "%02d-%s" % (n, "abcdefghjk"[n % 10] * 3)
    head = dict(said=said, when=when or in_days(-60).isoformat() + "T10:00:00+00:00", replaces=replaces)
    head.update(kind=kind, never=never, until=until, **more)
    if not PROGRAM:
        PROGRAM.append(load(computer.home, computer.claude, computer.codex))
    # only the program files a note in the owner's name: with its seals, and their words underneath
    quote = quote or (text if said in ("owner", "reported") else "")
    write(computer.note(about, name + ".md"), PROGRAM[0].note_file_text(head, text, quote))
    return about + "/" + name


PROGRAM = []


# ---------------------------------------------------------------- counting

RESULTS = []


def check(name, passed, seen=""):
    """One thing that has to be so. `seen`: what was there instead, shown when it isn't."""
    RESULTS.append(bool(passed))
    print("  ok    " + name if passed else "  FAIL  %s   <<< %s" % (name, str(seen)[:1100]), flush=True)


def main(groups):
    """python test_x.py            every group in the file
    python test_x.py <group>    only that one"""
    names = sys.argv[1:]
    for group in groups:
        if not names or group.__name__ in names:
            print("%s: %s" % (group.__name__, (group.__doc__ or "").strip().split("\n")[0]))
            group()
    failed = RESULTS.count(False)
    print("%d checks, %d failed" % (len(RESULTS), failed))
    sys.exit(1 if failed or not RESULTS else 0)
