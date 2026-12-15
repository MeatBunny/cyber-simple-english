# How the skill works

[Overview](../README.md) | [Integration table](agent-integrations.md) | [Contributor checks](../CONTRIBUTING.md)

The agent writes the text. The [skill](../skills/cyber-simple-english/SKILL.md) supplies the writing rules and examples. The Python checks run independently of the model.

```text
Session start                         User request
      |                                    |
      v                                    v
Rules from a hook or instructions    Skill and references
      |                                    |
      +---------------> Agent <------------+
                          |
              +-----------+-----------+
              v                       v
          Markdown edit            Chat reply
              |                       |
       Optional file check      Claude Code Stop
              |                       |
       Feedback after edit      Advisory message
```

## How the rules load

The [Claude Code](../.claude-plugin/plugin.json) and [Codex](../.codex-plugin/hooks.json) hooks run the [Node script](../src/hooks/cyber-simple-english-activate.js). It looks for the [system prompt](../prompts/system-prompt.md) under the plugin root, then checks paths relative to the script. It extracts the rule block and adds instructions for finding the skill.

If the prompt is missing or the result exceeds 9,500 characters, the script returns a short fallback. It writes a warning to standard error for an oversized result. The limit keeps the output below the Claude Code cap.

- Claude Code requests the skill through the Skill tool or a slash command. The hooks send the term table in sections on `PostToolUse` or `UserPromptExpansion`. Each event has four part requests. An unused part returns no text.
- If the script finds the term table, it gives Codex the absolute path. The agent reads the file for security text. The hook runs on startup, resume, clear, compaction, and fork after trust approval.
- Antigravity loads [the general rules](../rules/AGENTS.md) automatically and selects [the term table](../rules/cyber-terms.md) by task.
- OpenCode reads the configured instructions. Its [plugin](../src/hooks/opencode-plugin.mjs) supplies a file check on the current runtime or registers the skill on v2.
- With a skill-only installation, the agent reads the references on demand. The installation includes no event hooks.

## Trace an edit

1. After a Claude Code `Write`, `Edit`, or `MultiEdit`, the [Python hook](../src/hooks/lint_hook.py) resolves the path. It skips excluded paths and files without the `.md` suffix.
2. The hook checks the whole file as descriptive text. It also checks security terms marked for replacement.
3. For edits with old and new text, it reports protected items that disappeared. A full write has no prior text. For both additions and losses, use [the standalone comparison](linting.md#compare-two-files).
4. The hook sends findings to standard error with exit status 2. It limits each list of writing, terminology, and removal findings to 12 entries. The edit already took place.

OpenCode passes the file path for `write` and `edit` and appends findings to the tool output. It supplies no old text for comparison.

## Trace a reply

The Claude Code `Stop` hook reads the final assistant message. If it finds a problem such as a filler opening, it returns a `systemMessage`. It exits with status 0 so the reply check cannot force a retry. The file exclusions do not affect replies. See [the standalone reply check](linting.md#select-a-check) for the findings that affect its exit status.
