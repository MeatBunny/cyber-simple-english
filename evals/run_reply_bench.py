#!/usr/bin/env python3
"""Reply-register benchmark: what a reader sees in a chat reply.

For each prompt in reply_scenarios.json, runs `claude -p` once per condition
and scores the reply with ste_lint.reader_check: sentences (list items count),
em-dashes, curly quotes and ellipsis characters, bold spans, headers, tables,
bullets, contractions, and whether the first sentence holds a filler opener.

Each condition appends the text that a real install loads (see ARMS):
  baseline  no text
  skill     Claude Code after the skill loads
  rules     a tool with no skill support
Each --skill label=path adds a condition that appends that whole file, for
example an older rule text.

    python3 evals/run_reply_bench.py --out evals/results/reply-run
"""
import argparse
import itertools
import json
import os
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_numbers  # noqa: E402
import ste_lint  # noqa: E402

ROOT = HERE.parent
HOOK = ROOT / "src" / "hooks" / "cyber-simple-english-activate.js"
SKILL = ROOT / "skills" / "cyber-simple-english" / "SKILL.md"
PROMPT = ROOT / "prompts" / "system-prompt.md"
# The event has no session ID, so the hook makes no session file.
SKILL_EVENT = json.dumps({"hook_event_name": "PostToolUse", "tool_input": {"skill": "cyber-simple-english"}})

OPENER = re.compile(r"^\s*\W*(certainly|great question|sure[,!]|absolutely|you're (absolutely )?right|good question|happy to)", re.I)
CLOSER = re.compile(r"(i hope this helps|let me know|feel free to reach out)", re.I)


def score(text):
    r = ste_lint.reader_check(text)
    lint = ste_lint.lint(text, "descriptive")
    out = dict(r["counts"])
    out.update(words=r["words"], visible_total=r["visible_total"],
               opener=bool(OPENER.search(text)), closer=bool(CLOSER.search(text)),
               slop_word=lint["violations"]["slop_word"], viol_per_100w=lint["violations_per_100w"])
    return out


def hook(*args):
    """What the Claude Code hook script prints, so that a run uses the shipped text."""
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT), "PLUGIN_ROOT": str(ROOT)}
    return subprocess.run(["node", str(HOOK), *args], input=SKILL_EVENT, env=env,
                          capture_output=True, text=True, check=True).stdout


def skill_text():
    parts = [hook("--skill-pointer"), SKILL.read_text()]
    for n in itertools.count(1):
        part = hook("--cyber", str(n))
        if not part:
            break
        parts.append(json.loads(part)["hookSpecificOutput"]["additionalContext"])
    return "\n\n".join(parts)


# label -> (what the text is, how to get it). `claude -p` appends the text to the system prompt.
ARMS = {
    "hook": ("Claude Code at session start: the text that the session hook prints", lambda: hook("--skill-pointer")),
    "skill": ("Claude Code after the skill loads: the session-start text of the hook, the file SKILL.md, "
              "and the term table in the parts that the hook sends", skill_text),
    "rules": ("A tool with no skill support: the rule block of prompts/system-prompt.md", lambda: check_numbers.rule_block(PROMPT.read_text())),
}


def conditions(*labels):
    """The appended text and its description, for baseline and each named arm."""
    conds, what = {"baseline": None}, {"baseline": "no text"}
    for label in labels:
        what[label], text = ARMS[label]
        conds[label] = text()
    return conds, what


def generate(prompt, system, model, effort):
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json", "--setting-sources", "",
           "--disallowedTools", "Bash,Read,Write,Edit,Glob,Grep,WebFetch,WebSearch"]
    if system:
        cmd += ["--append-system-prompt", system]
    if effort:
        cmd += ["--effort", effort]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd="/tmp")
    return extract_result(r.stdout)


def extract_result(stdout):
    """claude -p --output-format json returns one object or a list of events."""
    try:
        data = json.loads(stdout)
    except Exception:  # noqa: BLE001
        return stdout.strip()
    if isinstance(data, dict):
        return data.get("result", "")
    for item in reversed(data):
        if isinstance(item, dict) and item.get("type") == "result":
            return item.get("result", "")
    return ""


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-sonnet-4-6")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report-only", action="store_true")
    return ap


def replies(scen, conds, a):
    """Each saved reply as (scenario, condition, text). Without --report-only, a missing reply comes from the model."""
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for s in scen:
        for cond, system in conds.items():
            f = out / f"{cond}__{s['id']}.txt"
            if not f.exists() or not f.read_text().strip():
                if a.report_only:
                    continue
                reply = generate(s["prompt"], system, a.model, a.effort)
                if "session limit" in reply or "Not logged in" in reply:
                    print(f"SKIP {f.name}: harness message, not cached", file=sys.stderr)
                    continue
                f.write_text(reply)
            text = f.read_text()
            if "session limit" in text or "Not logged in" in text:
                print(f"SKIP {f.name}: harness message, not a reply", file=sys.stderr)
                continue
            yield s, cond, text


def main():
    ap = parser()
    ap.add_argument("--skill", action="append", default=[], help="label=path, repeatable")
    a = ap.parse_args()
    conds, what = conditions("skill", "rules")
    for item in a.skill:
        label, path = item.split("=", 1)
        conds[label], what[label] = pathlib.Path(path).read_text(), f"the whole file {path}"
    scen = json.loads((HERE / "reply_scenarios.json").read_text())
    rows = []
    for s, cond, text in replies(scen, conds, a):
        sc = score(text); sc.update(cond=cond, id=s["id"]); rows.append(sc)
        print(f"{cond:9} {s['id']:12} sent={sc['sentences']:2} em={sc['em_dash']} bold={sc['bold_spans']} hdr={sc['headers']} bul={sc['bullets']} words={sc['words']}", flush=True)
    (pathlib.Path(a.out) / "scores.json").write_text(json.dumps(rows, indent=1))
    print()
    print("| condition | n | words | sentences | em-dash | bold | headers | bullets | openers | linter viol/100w |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cond in conds:
        rs = [r for r in rows if r["cond"] == cond]
        n = len(rs)
        if not n:
            continue
        print(f"| {cond} | {n} | {sum(r['words'] for r in rs)/n:.0f} | {sum(r['sentences'] for r in rs)/n:.1f} | "
              f"{sum(r['em_dash'] for r in rs)} | {sum(r['bold_spans'] for r in rs)} | {sum(r['headers'] for r in rs)} | {sum(r['bullets'] for r in rs)} | "
              f"{sum(r['opener'] for r in rs)} | {sum(r['viol_per_100w'] for r in rs)/n:.2f} |")
    print()
    for cond in conds:
        print(f"{cond}: {what[cond]}")


if __name__ == "__main__":
    main()
