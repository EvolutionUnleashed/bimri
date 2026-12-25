"""Keeps a live check inside its own folder: the agent may use what lies in there, and nothing else on the computer.

Claude Code starts this before every tool. A command that stays inside is allowed. For any other command there is no
answer from here, and Claude Code then refuses it by itself, because these chats are started in the way in which
nothing is ever asked. A file outside is refused in so many words.
"""
import json
import os
import re
import sys

# what a check never needs: anything online, another agent, another shell, whole folders deleted
NEVER = r"\b(curl|wget|git|gh|claude|codex|powershell|pwsh|cmd|pip|npm|npx|wrangler|ssh)\b|\brm\s+-r"
OUTSIDE = r"(?:^|[\s=\"'(])/(?:[\s\"')*]|$)|\.\./|~|\$home|%userprofile%|[a-z]:/|//|/etc|/tmp|/c/"


def plain(path):
    """One way of writing a path, however the agent wrote it."""
    path = path.replace("\\\\", "/").replace("\\", "/").lower()
    return re.sub(r"(?<![\w.])/([a-z])/", r"\1:/", path)


def without_texts(command):
    """The command without the words of a note in it: they may hold any sign there is."""
    command = re.sub(r"<<-?\s*'?\"?(\w+)'?\"?[\s\S]*?\n\s*\1\b", " ", command, flags=re.I)
    return re.sub(r"\b(echo|printf)\s+(\"[^\"]*\"|'[^']*')", " ", command)


def answer(event, inside):
    tool, inputs = event.get("tool_name"), event.get("tool_input") or {}
    if tool == "Bash":
        command = plain(without_texts(str(inputs.get("command") or "")))
        for known in (inside, plain(sys.executable)):
            command = command.replace(known, ".")
        return "" if re.search(NEVER + "|" + OUTSIDE, command) else "allow"
    path = plain(str(inputs.get("file_path") or inputs.get("path") or ""))
    rooted = re.match(r"[a-z]:/|/|~", path)
    return "deny" if ".." in path.split("/") or rooted and not path.startswith(inside + "/") else ""


if __name__ == "__main__":
    # the folder of the check: the project lies in it, with a home folder beside it
    folder = os.path.dirname(os.environ.get("CLAUDE_PROJECT_DIR", "").rstrip("/\\"))
    got = answer(json.load(sys.stdin), plain(folder))
    if got:
        decision = {"hookEventName": "PreToolUse", "permissionDecision": got}
        decision["permissionDecisionReason"] = "a live check stays inside its own folder"
        print(json.dumps({"hookSpecificOutput": decision}))
