#!/usr/bin/env python3
"""Advisory writing checks for Claude Code hooks. Never blocks.

Both checks are off until the cyber-simple-english skill loads in the session. The
activation script then makes an empty file with the name of the session id in
$CLAUDE_PLUGIN_DATA/sessions, and this hook looks for it. If the hook cannot read
that state, the checks stay off and the hook prints nothing. Set
CYBER_SIMPLE_ENGLISH_CHECKS=on to run the checks in every session, for example in a
project that holds only security documentation, or =off to stop them.

PostToolUse (Write|Edit|MultiEdit on a .md file): lint the file with evals/ste_lint.py
and, when it has violations, print the offending text and line number for
each hit (capped at MAX_HOOK_HITS) to stderr and exit 2 so the model sees
it. The same check names each cybersecurity term that
skills/cyber-simple-english/references/cyber-terms.md says to replace. After a
Write, the report covers the whole file, because all of its text is new. After an
Edit or MultiEdit, it covers only the lines of new_string that old_string does not
have at its start or at its end, so older text of the file gets no report. If the
file does not hold new_string, for example because another hook changed the file,
the report covers the whole file. For Edit
and MultiEdit, it also names each protected item (code, number, URL, quoted
string, flag) that old_string has and new_string lacks. Write carries no old
text, so it gets no comparison. Exit 2 on PostToolUse is advisory: the tool already ran. Agent-internal
Markdown, such as memory files under the Claude configuration directory, is
skipped. The writing rules do not govern it, and a summary of its
violations only spends tokens. Each path with a `.claude` directory component is
also skipped. Set CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE to skip more paths: glob
patterns for absolute paths, separated by os.pathsep. `*` also matches `/`, a
leading `~` is expanded, and the value `*` stops the file check. Set
CYBER_SIMPLE_ENGLISH_STRICT=1 to enable the Strict STE checks: synonym rotation
(check/verify/confirm/validate/ensure) and the perfect tenses.

Stop: read `last_assistant_message`, check the reply register (no headers, bold, tables,
Unicode or prose dashes, curly quotes, ellipsis character, slop words, or
filler), and return a systemMessage only when the reply breaks it. Always exit 0, so the session never loops.
"""
import bisect
import fnmatch
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "evals"))
sys.path.insert(0, str(ROOT / "tools" / "ste-dictionary"))

MAX_HOOK_HITS = 12
CLAUDE_DIR = ".claude"
ON = ("1", "true", "yes", "on")
OFF = ("0", "false", "no", "off")
OPENERS = re.compile(r"^\s*(certainly|great question|you're absolutely right|sure[,!]|absolutely[,!])", re.I)
CLOSERS = re.compile(r"(i hope this helps|let me know if|feel free to)", re.I)


def load_linter():
    try:
        import ste_lint  # noqa: WPS433
        return ste_lint
    except Exception:  # noqa: BLE001
        return None


def cyber_lines(text):
    """One line for each cyber term to replace. The dictionary and slop tables stay out."""
    try:
        import ste_dict_lint  # noqa: WPS433
        hits = ste_dict_lint.lint(text, ste_dict_lint.EMPTY, ste_dict_lint.EMPTY)["cyber_hits"]
    except Exception:  # noqa: BLE001
        return []
    return [f"  cyber term: {entry}" for entry in dict.fromkeys(h["entry"] for h in hits)]


def absolute(path, cwd=None):
    """Make the path absolute. The harness can send it relative to the session directory."""
    return pathlib.Path(cwd or ".", pathlib.Path(path).expanduser()).absolute()


def variants(path):
    """The path as written and the path with symlinks resolved. An exclusion matches either form.

    A symlink hides a directory name in both directions. `notes.md` can point into `.claude`,
    and `.claude` itself can point at a dotfiles repository. Both forms must miss for the
    file to reach the linter.
    """
    return {pathlib.Path(os.path.normpath(path)), path.resolve()}


def excluded(target):
    """True for agent-internal Markdown and for the paths the user excludes."""
    config_dirs = variants(absolute(os.environ.get("CLAUDE_CONFIG_DIR") or f"~/{CLAUDE_DIR}"))
    raw = os.environ.get("CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE", "").split(os.pathsep)
    patterns = [os.path.expanduser(p) for p in raw if p]
    for form in variants(target):
        if CLAUDE_DIR in form.parts or any(form.is_relative_to(d) for d in config_dirs):
            return True
        if any(fnmatch.fnmatch(str(form), p) for p in patterns):
            return True
    return False


def strict_mode():
    val = os.environ.get("CYBER_SIMPLE_ENGLISH_STRICT", "").strip().lower()
    return val in ON


def active(event):
    """True when the checks run in this session: the variable says so, or the skill loaded."""
    val = os.environ.get("CYBER_SIMPLE_ENGLISH_CHECKS", "").strip().lower()
    if val in ON + OFF:
        return val in ON
    data, session = os.environ.get("CLAUDE_PLUGIN_DATA"), event.get("session_id")
    if not data or not isinstance(session, str) or not re.fullmatch(r"[\w-]+", session):
        return False
    return pathlib.Path(data, "sessions", session).is_file()


def post_tool_use(event):
    path = (event.get("tool_input") or {}).get("file_path") or ""
    if not path.endswith(".md"):
        return 0
    target = absolute(path, event.get("cwd"))
    if excluded(target):
        return 0
    lint = load_linter()
    if lint is None:
        return 0
    try:
        text = target.read_text(encoding="utf-8")
    except OSError:
        return 0
    text = text.replace("\r\n", "\n")
    tool_input = event.get("tool_input") or {}
    written = written_lines(text, tool_input)
    detail = lint.lint_detail(text, "descriptive", strict=strict_mode())
    where = target.name
    if written is not None:
        where = f"the new text in {target.name}"
        detail = [h for h in detail if written.intersection(h.get("lines", [h["line"]]))]
        # The other lines become empty. Fence lines stay, so that code stays code.
        text = "\n".join(line if n in written or line.lstrip().startswith(("```", "~~~")) else ""
                         for n, line in enumerate(text.split("\n"), 1))
    cyber = cyber_lines(text)
    lost = lost_lines(lint, tool_input, target.name)
    if not detail and not cyber:
        return advise(lost)
    lines = [f"cyber-simple-english: {where} has {len(detail)} STE violations and {len(cyber)} cyber term(s) to replace."]
    for h in detail[:MAX_HOOK_HITS]:
        lines.append(f"  line {h['line']}, {h['category']}: {h['text']}")
    if len(detail) > MAX_HOOK_HITS:
        lines.append(f"  and {len(detail) - MAX_HOOK_HITS} more hit(s).")
    lines += cyber[:MAX_HOOK_HITS]
    lines.append("The listed text does not follow the Cyber Simple English rules."
                 " The agent corrects these findings only in the text that the agent wrote.")
    return advise(lines + lost)


def shared(a, b):
    """The number of items that two lists have in common at their start."""
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n


def written_lines(text, tool_input):
    """The line numbers that the new text of an Edit or MultiEdit covers.

    None when the report covers the whole file: for a Write, because all of its text is new,
    and for an edit when the file does not hold its new text.
    """
    edits = tool_input.get("edits") or [tool_input]
    if not any("new_string" in edit for edit in edits):
        return None
    starts = [m.end() for m in re.finditer("\n", text)]
    lines = set()
    for edit in edits:
        old, new = ((edit.get(key) or "").replace("\r\n", "\n") for key in ("old_string", "new_string"))
        if not new.strip():
            continue
        old, parts = old.split("\n"), new.split("\n")
        # The lines that new_string repeats from the start and the end of old_string are not new. A blank line holds no text.
        head = shared(old, parts)
        tail = shared(old[head:][::-1], parts[head:][::-1])
        changed = [n for n in range(head, len(parts) - tail) if parts[n].strip()]
        # ponytail: each place that holds the new text counts, because tool_input does not name the place of the edit.
        start = text.find(new)
        if start == -1:
            return None
        while start != -1:
            first = bisect.bisect_right(starts, start) + 1
            lines.update(first + n for n in changed)
            start = text.find(new, start + len(new))
    return lines


def lost_lines(lint, tool_input, name):
    """The protected items that an Edit or MultiEdit removed. Write carries no old text."""
    old, new = set(), set()
    for edit in tool_input.get("edits") or [tool_input]:
        old |= lint.protected_items(edit.get("old_string") or "")
        new |= lint.protected_items(edit.get("new_string") or "")
    lost = sorted(old - new)
    if not lost:
        return []
    lines = [f"cyber-simple-english: the edit removed {len(lost)} protected item(s) from {name}."
             " Protected items are code, numbers, URLs, quoted text, and flags."]
    lines += [f"  removed: {item}" for item in lost[:MAX_HOOK_HITS]]
    if len(lost) > MAX_HOOK_HITS:
        lines.append(f"  and {len(lost) - MAX_HOOK_HITS} more item(s).")
    lines.append("If the edit was not meant to remove these items, restore them.")
    return lines


def advise(lines):
    if not lines:
        return 0
    sys.stderr.write("\n".join(lines) + "\n")
    return 2


def stop(event):
    reply = event.get("last_assistant_message") or ""
    problems = []
    lint = load_linter()
    if lint is not None:
        c = lint.reader_check(reply)["counts"]
        for key, label in (("em_dash", "Unicode or prose dash"), ("non_ascii_punct", "curly quote or ellipsis character"),
                           ("bold_spans", "bold span"), ("headers", "header"), ("tables", "table")):
            if c[key]:
                problems.append(f"{c[key]} {label}(s)")
        slop = lint.lint(reply, "descriptive")["violations"].get("slop_word", 0)
        if slop:
            problems.append(f"{slop} slop word(s)")
    if OPENERS.search(reply):
        problems.append("a filler opener")
    if CLOSERS.search(reply):
        problems.append("a filler closer")
    if problems:
        print(json.dumps({"systemMessage": "cyber-simple-english reply check: " + ", ".join(problems)
                          + ". Replies use prose or a list, ASCII punctuation, and no headers, bold, tables, or filler."}))
    return 0


def main():
    try:
        event = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        return 0
    try:
        if not active(event):
            return 0
        name = event.get("hook_event_name", "")
        if name == "PostToolUse":
            return post_tool_use(event)
        if name == "Stop":
            return stop(event)
    except Exception:  # noqa: BLE001  advisory hook: a crash must never block or loop the session
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
