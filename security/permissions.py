"""Which tool calls need a human.

The sandbox decides what is possible.These rules only decide what is worth
interrupting you for: read-only commands run silently,risky ones ask or stop.
"""

import re
import shlex
from fnmatch import fnmatchcase
from pathlib import Path

# Last matching rule wins, so the catch-all goes first.
RULES = {
    "*": "ask",
    # read-only: run without asking
    "ls": "allow",
    "ls *": "allow",
    "pwd": "allow",
    "echo *": "allow",
    "cat *": "allow",
    "head *": "allow",
    "tail *": "allow",
    "wc *": "allow",
    "grep *": "allow",
    "rg *": "allow",
    "find *": "allow",
    "git status*": "allow",
    "git diff*": "allow",
    "git log*": "allow",
    "git show*": "allow",
    "pytest*": "allow",
    "python -m pytest*": "allow",
    "python3 -m pytest*": "allow",
    # never, even if you say yes
    "rm *": "deny",
    "sudo *": "deny",
    "git push*": "deny",
    "git reset*": "deny",
    "git clean*": "deny",
}

# Redirection or command substitution turns any command into a writer.
UNSAFE = re.compile(r"[<>`]|\$\(")

# Flags that make a read-only command write files or run other commands.
WRITE_FLAGS = {
    "find": ("-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"),
    "rg": ("--pre",),
    "git": ("--output",),
}


def writes(part):
    """Does this one command write or execute, despite matching an allow rule?"""
    if UNSAFE.search(part):
        return True
    try:
        tokens = shlex.split(part)
    except ValueError:
        return True  # unbalanced quotes: can't tell, so don't trust it
    flags = WRITE_FLAGS.get(tokens[0], ()) if tokens else ()
    return any(t == f or t.startswith(f + "=") for t in tokens for f in flags)


def split_command(command):
    """Split on && || | ; and newlines, but never inside quotes."""
    parts, current, quote = [], [], None
    i = 0
    while i < len(command):
        char = command[i]
        if quote:
            current.append(char)
            if char == quote:
                quote = None
        elif char == "\\":
            current.append(char)
            i += 1
            if i < len(command):
                current.append(command[i])
        elif char in "\"'":
            quote = char
            current.append(char)
        elif char in "&|;\n":
            parts.append("".join(current))
            current = []
            while i + 1 < len(command) and command[i + 1] in "&|":
                i += 1
        else:
            current.append(char)
        i += 1
    parts.append("".join(current))
    return [p.strip() for p in parts if p.strip()]


def decide(command):
    """Rate every part of a compound command. The strictest verdict wins."""
    verdicts = []
    for part in split_command(command):
        action = "ask"
        for pattern, rule in RULES.items():
            if fnmatchcase(part, pattern):
                action = rule
        if action == "allow" and writes(part):
            action = "ask"
        verdicts.append(action)

    for strictest in ("deny", "ask"):
        if strictest in verdicts:
            return strictest
    return "allow"


def check(name, args):
    """Return (action, reason). Action is allow, ask or deny."""
    if name in ("run_command", "start_server"):
        return decide(args["command"]), f"run: {args['command']}"

    path = Path(args.get("path", ""))
    if name in ("read_file", "write_file", "edit_file") and path.name.startswith(".env"):
        return "deny", f"{name} on a secrets file: {path}"

    # git runs whatever .git/config tells it to, even on `git status`.
    if name in ("write_file", "edit_file") and ".git" in path.parts:
        return "ask", f"{name} inside .git: {path}"

    return "allow", None