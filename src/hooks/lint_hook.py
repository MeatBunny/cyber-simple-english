#!/usr/bin/env python3
"""Advisory writing checks for Claude Code, Codex, Gemini CLI, Copilot CLI and Antigravity hooks, and for the OpenCode plugin. Never blocks.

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
also skipped. So is each path with a `.gemini` or `.copilot` component, where Gemini
CLI, Antigravity and Copilot CLI keep their plans and memory. Set CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE to skip more paths: glob
patterns for absolute paths, separated by os.pathsep. `*` also matches `/`, a
leading `~` is expanded, and the value `*` stops the file check. Set
CYBER_SIMPLE_ENGLISH_STRICT=1 to enable the Strict STE checks: synonym rotation
(check/verify/confirm/validate/ensure) and the perfect tenses.

PostToolUse in Codex (apply_patch): the patch in tool_input.command names the files and
the lines. The check reads each added or updated .md file as above: an added file as a
Write, each run of changed lines of an updated file as an Edit. The report goes to
stdout as additionalContext with exit status 0, because Codex adds that text to the
context of the model, and exit status 2 replaces the result of the tool there.

AfterTool in Gemini CLI (write_file, replace): tool_input has the keys of a Write or an
Edit, so the check is the same. The report goes to stdout as additionalContext with exit
status 0. Gemini CLI appends that text to the result of the tool, and exit status 2
replaces the result there. The extension has no data directory from Gemini CLI, so its
hook commands set CLAUDE_PLUGIN_DATA to a directory in the home directory of the user.

postToolUse in Copilot CLI (create, edit, apply_patch): the event has other field names, and
copilot() gives it the form above. A model of the Codex family gets apply_patch in place of
create and edit, with the patch format of Codex. The report goes to stdout as
additionalContext at the top level of the output, with exit status 0. Copilot CLI appends
that text to the result of the tool. It runs the hook only after a tool that succeeded.
Copilot CLI has no reply check: its agentStop hook gets the path of a transcript and no
reply text.

PostToolUse in Antigravity (write_file, edit_file): the event has other field names, and
antigravity() gives it the form above. Antigravity has no field that adds text to the result
of a tool. The hook gets that result and returns it as overwriteResult, with the report after
it, and exit status 0. Antigravity runs the hook after a tool that failed too, and the hook
then prints nothing. The plugin data directory comes as PLUGIN_DATA, and the hook commands
pass it on as CLAUDE_PLUGIN_DATA. Antigravity has no reply check: its Stop hook gets no reply
text, and its only answer keeps the agent running.

execute.after in OpenCode (write, edit): the plugin in src/opencode runs in the OpenCode server and
has no hook command. It sends this script a PostToolUse event of Claude Code, with the input of
write as a Write and the input of edit as an Edit, and it appends the report to the result of the
tool. It sets CLAUDE_PLUGIN_DATA to the same directory as the Gemini CLI extension.

Stop: read `last_assistant_message`, check the reply register (no headers, bold, tables,
Unicode or prose dashes, curly quotes, ellipsis character, slop words, or
filler), and return a systemMessage only when the reply breaks it. Always exit 0, so the session never loops.

AfterAgent in Gemini CLI: the same check on `prompt_response`. A "decision" field or exit
status 2 starts a retry turn there, so the hook prints only the systemMessage.

The end of a turn in OpenCode: the part of the plugin for the terminal UI sends a Stop event with
the last assistant message, and shows the systemMessage as a toast.
"""
import bisect
import fnmatch
import itertools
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
# Codex cuts a hook message at about 2,500 tokens.
MAX_CONTEXT_CHARS = 6000
CLOSING = ("The listed text does not follow the Cyber Simple English rules."
           " The agent corrects these findings only in the text that the agent wrote.")
STOP = "The report stops here, because it is too long for one hook message."
CLAUDE_DIR = ".claude"
# Each agent keeps its own Markdown, such as plans and memory, below one of these directories.
AGENT_DIRS = {CLAUDE_DIR, ".gemini", ".copilot"}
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
        if AGENT_DIRS.intersection(form.parts) or any(form.is_relative_to(d) for d in config_dirs):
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
    tool_input, cwd = event.get("tool_input") or {}, event.get("cwd")
    if event.get("tool_name") == "apply_patch":
        return context(event, [line for edit in patch_edits(tool_input.get("command")) for line in report(edit, cwd)])
    if event.get("hook_event_name") == "AfterTool":
        # Gemini CLI runs the hook after a tool that failed too, and that tool wrote no text.
        failed = (event.get("tool_response") or {}).get("error")
        return 0 if failed else context(event, report(tool_input, cwd))
    if event.get("hook_event_name") == "postToolUse" or "result" in event:
        return context(event, report(tool_input, cwd))
    return advise(report(tool_input, cwd))


COPILOT_KEYS = {"path": "file_path", "file_text": "content", "old_str": "old_string", "new_str": "new_string"}


def copilot(event):
    """A postToolUse event of Copilot CLI in the form of the other agents.

    create gets the tool_input of a Write, and edit that of an Edit. apply_patch takes its patch as plain
    text, and gets the tool_input of a Codex apply_patch call. Another tool gets an empty tool_input.
    """
    name, args = event.get("toolName"), event.get("toolArgs")
    tool_input = {}
    if name == "apply_patch":
        tool_input = {"command": args}
    elif name in ("create", "edit") and isinstance(args, dict):
        tool_input = {COPILOT_KEYS[key]: value for key, value in args.items() if key in COPILOT_KEYS}
    return {"hook_event_name": "postToolUse", "session_id": event.get("sessionId"), "cwd": event.get("cwd"),
            "tool_name": name, "tool_input": tool_input}


def antigravity(event):
    """A PostToolUse event of Antigravity in the form of the other agents.

    write_file gets the tool_input of a Write, or of an Edit with no old text when it appends. edit_file gets
    that of a MultiEdit. Another tool, and a tool that failed, gets an empty tool_input. A subagent gets the
    session of its top-level conversation. "result" is the result of the tool, which the report goes after.
    """
    name, args = event["toolCall"].get("name"), event["toolCall"].get("args")
    tool_input = {}
    if isinstance(args, dict) and not event.get("error"):
        if name == "write_file":
            tool_input = {"file_path": args.get("Path"), **({"new_string": args.get("Content")} if args.get("Append") else {})}
        elif name == "edit_file":
            tool_input = {"file_path": args.get("Path"), "edits": [{"old_string": edit.get("Target"), "new_string": edit.get("Replacement")}
                                                                    for edit in args.get("Edits") or [args]]}
    return {"hook_event_name": "PostToolUse", "session_id": event.get("rootConversationId") or event.get("conversationId"),
            "cwd": event.get("cwd"), "tool_name": name, "tool_input": tool_input, "result": event.get("result")}


def report(tool_input, cwd):
    """The lines of the report on one file. tool_input has the form of a Claude Code Write, Edit or MultiEdit."""
    path = tool_input.get("file_path") or ""
    if not path.endswith(".md"):
        return []
    target = absolute(path, cwd)
    if excluded(target):
        return []
    lint = load_linter()
    if lint is None:
        return []
    try:
        text = target.read_text(encoding="utf-8")
    except OSError:
        return []
    text = text.replace("\r\n", "\n")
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
        return lost
    lines = [f"cyber-simple-english: {where} has {len(detail)} STE violations and {len(cyber)} cyber term(s) to replace."]
    for h in detail[:MAX_HOOK_HITS]:
        lines.append(f"  line {h['line']}, {h['category']}: {h['text']}")
    if len(detail) > MAX_HOOK_HITS:
        lines.append(f"  and {len(detail) - MAX_HOOK_HITS} more hit(s).")
    lines += cyber[:MAX_HOOK_HITS]
    lines.append(CLOSING)
    return lines + lost


def patch_edits(patch):
    """The tool_input of a Write or a MultiEdit for each file that a Codex apply_patch call adds or updates."""
    files, hunks = [], None
    for line in str(patch).replace("\r\n", "\n").split("\n"):
        kind, _, path = line.partition(": ")
        if kind == "*** Add File":
            # All text of an added file is new, as after a Write.
            files.append({"file_path": path.strip()})
            hunks = None
        elif kind == "*** Update File":
            hunks = [[]]
            files.append({"file_path": path.strip(), "hunks": hunks})
        elif kind == "*** Move to" and hunks:
            files[-1]["file_path"] = path.strip()
        elif line.startswith(("*** Delete File", "*** End Patch")):
            hunks = None
        elif hunks and line.startswith("@@"):
            hunks.append([])
        elif hunks and line[:1] in ("", " ", "+", "-"):
            # A line with no sign is an empty line that the file keeps.
            hunks[-1].append((line[:1] or " ", line[1:]))
    for file in files:
        if "hunks" in file:
            file["edits"] = [edit for hunk in file.pop("hunks") for edit in hunk_edits(hunk)]
    # An update with no changed line, such as a move, wrote no text.
    return [file for file in files if file.get("edits") != []]


def hunk_edits(hunk):
    """One edit for each run of changed lines, with the lines that the file keeps on each side of the run.

    written_lines() finds the place of the edit with the kept lines and leaves them out of the report.
    """
    runs = [(kept, list(group)) for kept, group in itertools.groupby(hunk, key=lambda line: line[0] == " ")]
    edits = []
    for n, (kept, run) in enumerate(runs):
        if kept:
            continue
        before, after = (runs[i][1] if 0 <= i < len(runs) else [] for i in (n - 1, n + 1))
        old, new = ("\n".join(text for sign, text in before + run + after if sign in " " + own) for own in "-+")
        edits.append({"old_string": old, "new_string": new})
    return edits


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


def cut(lines):
    """The lines that fit in one hook message. A report that is too long stops after a whole item, and the closing line stays."""
    if len("\n".join(lines)) <= MAX_CONTEXT_CHARS:
        return lines
    end = [STOP, CLOSING]
    room = MAX_CONTEXT_CHARS - len("\n".join(end))
    kept = []
    for line in lines:
        room -= len(line) + 1
        if room < 0:
            break
        kept.append(line)
    # A header with no item below it tells the agent nothing.
    while kept and kept[-1].startswith("cyber-simple-english: "):
        kept.pop()
    return kept + end


def context(event, lines):
    """Print the report as additionalContext, which Codex, Gemini CLI and Copilot CLI add to the context of the model.

    Codex ignores plain text here, and in Codex and Gemini CLI, exit status 2 replaces the result of the tool.
    Antigravity gets the result of the tool again, with the report after it.
    """
    text = "\n".join(cut(lines))
    name = event.get("hook_event_name")
    if text and "result" in event:
        # Antigravity CLI before 1.5.22 gives no result. The hook then prints nothing, so the model keeps the result of the tool.
        if isinstance(event["result"], str):
            print(json.dumps({"overwriteResult": "\n\n".join(filter(None, (event["result"], text)))}))
    elif text:
        # Copilot CLI reads the field at the top level of the output.
        output = {"additionalContext": text}
        print(json.dumps(output if name == "postToolUse" else {"hookSpecificOutput": {"hookEventName": name, **output}}))
    return 0


def stop(event):
    # Gemini CLI gives the reply as prompt_response.
    reply = event.get("last_assistant_message") or event.get("prompt_response") or ""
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
        if "toolName" in event:
            event = copilot(event)
        elif "toolCall" in event:
            event = antigravity(event)
        if not active(event):
            return 0
        name = event.get("hook_event_name", "")
        if name in ("PostToolUse", "AfterTool", "postToolUse"):
            return post_tool_use(event)
        if name in ("Stop", "AfterAgent"):
            return stop(event)
    except Exception:  # noqa: BLE001  advisory hook: a crash must never block or loop the session
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
