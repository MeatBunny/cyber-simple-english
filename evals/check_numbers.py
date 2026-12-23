#!/usr/bin/env python3
"""Check that the copies of the rule block, the session text and the version strings agree.

Run it before you push. CI runs it on every push and pull request.

    python3 evals/check_numbers.py            # exit 1 on a mismatch

Checks:
- The rule block: prompts/system-prompt.md and output-styles/cyber-simple-english.md carry the
  same text, and SKILL.md carries the same reply rules.
- The session text: rules/AGENTS.md, which Antigravity and OpenCode load in each session, starts
  with the sentences that the hook script sends to Claude Code, Codex and Copilot CLI. It holds no
  rule block. The context file of the Gemini CLI extension, .gemini-extension/GEMINI.md, starts
  with them too.
- rules/cyber-terms.md is a copy of the term table in the skill, after its frontmatter.
  The frontmatter `trigger: model_decision` makes Antigravity load the rule only for a task
  that matches its description. Without a valid trigger, Antigravity drops the rule.
- The version string in SKILL.md and the six manifests.

The project publishes no benchmark numbers yet. When it does, add the check of
each published number against its raw files here.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TERMS_FRONTMATTER = ('---\ntrigger: model_decision\n'
                     'description: "The cybersecurity term table. Read it before you write or check security text."\n---\n\n')
HOOK = ROOT / "src" / "hooks" / "cyber-simple-english-activate.js"
# Each session text goes on with this clause. Its end says how that agent loads the skill.
BEFORE = "Before the agent writes, rewrites, or checks security text, it "
MAX_START_CHARS = 700  # the limit of the hook text in cyber-simple-english-activate.test.js
problems = []


def rule_block(text):
    """The text between the first two --- lines, or the body after the frontmatter."""
    parts = re.split(r"^---[ \t]*$", text, flags=re.M)
    return parts[1].strip() if len(parts) >= 3 else text.strip()


def sync():
    prompt = rule_block((ROOT / "prompts" / "system-prompt.md").read_text(encoding="utf-8"))
    style = (ROOT / "output-styles" / "cyber-simple-english.md").read_text(encoding="utf-8")
    style = re.sub(r"^---\n.*?\n---\n", "", style, count=1, flags=re.S).strip()
    table = (ROOT / "skills" / "cyber-simple-english" / "references" / "cyber-terms.md").read_text(encoding="utf-8")
    copy = (ROOT / "rules" / "cyber-terms.md").read_text(encoding="utf-8")
    if copy != TERMS_FRONTMATTER + table:
        problems.append("rules/cyber-terms.md (the Antigravity copy of the term table) differs from "
                        "skills/cyber-simple-english/references/cyber-terms.md. Make the copy again.")
    if prompt != style:
        problems.append("rule block differs between prompts/system-prompt.md and output-styles/cyber-simple-english.md")
    skill = (ROOT / "skills" / "cyber-simple-english" / "SKILL.md").read_text(encoding="utf-8")
    for phrase in ("Answer in prose", "No em-dashes", "No contractions", "first sentence gives the answer",
                   "Condition before command", "make sure that", "Never touch", "what you did not check",
                   "Never should, would, might, could"):
        for name, text in (("SKILL.md", skill), ("prompts/system-prompt.md", prompt)):
            if phrase.lower() not in text.lower():
                problems.append(f"{name} lacks the rule phrase {phrase!r}")


def session_text():
    hook = HOOK.read_text(encoding="utf-8")
    about = re.search(r"const ABOUT = '([^']+)'", hook).group(1)
    for name, agents in (("rules/AGENTS.md", "Antigravity and OpenCode"), (".gemini-extension/GEMINI.md", "Gemini CLI")):
        text = (ROOT / name).read_text(encoding="utf-8")
        if not text.startswith(f"{about} {BEFORE}"):
            problems.append(f"{name} (the session text of {agents}) does not start with ABOUT in "
                            f"src/hooks/cyber-simple-english-activate.js and then {BEFORE!r}")
        if len(text) > MAX_START_CHARS:
            problems.append(f"{name} has {len(text)} characters. It loads in each session, so the limit is {MAX_START_CHARS}.")
    if hook.count(f"${{ABOUT}} {BEFORE}") != 3:
        problems.append(f"the Claude Code, Codex and Copilot CLI texts in the hook script do not each go on with {BEFORE!r}")


def versions():
    v = {}
    v["SKILL.md"] = re.search(r'version: "([^"]+)"', (ROOT / "skills/cyber-simple-english/SKILL.md").read_text()).group(1)
    for f in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".codex-plugin/plugin.json",
              ".antigravity-plugin/plugin.json", ".gemini-extension/gemini-extension.json", ".github/plugin/plugin.json"):
        v[f] = re.search(r'"version":\s*"([^"]+)"', (ROOT / f).read_text()).group(1)
    if len(set(v.values())) != 1:
        problems.append(f"version strings differ: {v}")


def main():
    sync()
    session_text()
    versions()
    if problems:
        print("MISMATCH")
        for p in problems:
            print(" -", p)
        return 1
    print("check_numbers OK: the rule block copies, the session texts and the version strings agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
