# How the skill works

[Overview](../README.md) | [Integration table](agent-integrations.md) | [Contributor checks](../CONTRIBUTING.md)

The agent writes the text. The [skill](../skills/cyber-simple-english/SKILL.md) supplies the writing rules and examples. The Python checks run independently of the model.

```text
Session start                         User request
      |                                    |
      v                                    v
Short text about the skill           Skill and references
      |                                    |
      +---------------> Agent <------------+
                          |
              +-----------+-----------+
              v                       v
          Markdown edit            Chat reply
              |                       |
       Optional file check         Stop hook
              |                       |
       Feedback after edit      Advisory message
```

## How the rules load

At session start, the [Claude Code](../.claude-plugin/plugin.json), [Codex](../.codex-plugin/hooks.json), and [Copilot CLI](../.github/plugin/plugin.json) hooks run the [Node script](../src/hooks/cyber-simple-english-activate.js). The script prints a short text of 300 to 500 characters and no rules. The text says that the skill is installed and that its rules are for cybersecurity documentation and training material. It also says that the agent loads the skill before it writes, rewrites, or checks security text. The rules arrive only when the skill loads.

- Claude Code loads the skill through the Skill tool or a slash command. The hooks then send the term table in sections on `PostToolUse` or `UserPromptExpansion`. Each event has four part requests. An unused part returns no text. Each part stays below the Claude Code cap of 10,000 characters for the output of one hook.
- The Codex text gives the absolute path of the skill directory. For security text, the agent reads `SKILL.md` and the term table in that directory. If the script does not find the skill, it prints nothing. The hook runs on startup, resume, clear, compaction, and fork after trust approval.
- Antigravity loads [a short text](../rules/AGENTS.md) as a rule that is always on. The text starts with the same sentences as the hook text, and `evals/check_numbers.py` compares the two. For security text, the agent reads `SKILL.md` from its list of skills. Antigravity selects [the term table](../rules/cyber-terms.md), a second rule, by task.
- Gemini CLI loads [the context file](../.gemini-extension/GEMINI.md) of its extension at the start of each session, with the other context of the session. The file starts with the same sentences as the hook text, and `evals/check_numbers.py` compares them too. The agent loads the skill with the `activate_skill` tool, and `SKILL.md` tells the agent to read the term table.
- The Copilot CLI text names the `skill` tool. The `sessionStart` hook prints the text as `additionalContext`, and Copilot CLI puts that text in the conversation before the first prompt. `SKILL.md` tells the agent to read the term table.
- The OpenCode [plugin](../src/opencode/index.js) reads the same short text from `rules/AGENTS.md` in its package. It adds the text to the system instructions of each model request. If an `instructions` entry of `opencode.json` loaded the text, the plugin adds nothing. The plugin also registers the skill from its package. The agent loads the skill with the `skill` tool, and `SKILL.md` tells the agent to read the term table. The plugin runs the file check after a write, an edit, or a patch.
- With a skill-only installation, the agent gets only its list of skills at session start. The agent reads the references on demand. The installation includes no event hooks.

No installation loads the rule block on its own. The rule block is in [the standalone prompt](../prompts/system-prompt.md) for a tool with no skill support. It is also in [the output style](../output-styles/cyber-simple-english.md) that a Claude Code user selects.

## When the checks run

In Claude Code, Codex, Gemini CLI, Copilot CLI, Antigravity, and OpenCode, the checks are off at session start. When the skill loads, the Node script makes an empty file. The file is in the `sessions` directory of the plugin data directory (`CLAUDE_PLUGIN_DATA`), and its name is the session ID. The [Python hook](../src/hooks/lint_hook.py) looks for that file before each check. If the hook does not find the file, it prints nothing.

- In Claude Code, the first `--cyber` command of the Node script makes the file.
- Codex has no Skill tool. The agent reads `SKILL.md` with a shell command, and that read loads the skill. After each shell command, a `PostToolUse` hook runs the Node script with `--skill-read`. The hook gets the output of the command. If the output shows the line `name: cyber-simple-english` from the start of `SKILL.md`, the script makes the file. A command that fails makes no file. If a prompt names the skill with `$cyber-simple-english:cyber-simple-english`, Codex puts `SKILL.md` in the conversation and runs no shell command. A `UserPromptSubmit` hook runs the Node script with `--skill-named`. If the prompt names this skill, the script makes the file. Codex gives its plugin data directory to the hooks as `CLAUDE_PLUGIN_DATA` too.
- Gemini CLI loads the skill with the `activate_skill` tool. After that tool, an `AfterTool` hook runs the Node script with `--skill-activated`. If the tool loaded this skill, the script makes the file. Gemini CLI gives no data directory to an extension. Thus the hook commands of the extension set `CLAUDE_PLUGIN_DATA` to `~/.local/state/cyber-simple-english`.
- Copilot CLI loads the skill with the `skill` tool. After that tool, a `postToolUse` hook runs the Node script with `--copilot-skill`. If the tool loaded this skill, the script makes the file. Copilot CLI gives its plugin data directory to the hooks as `CLAUDE_PLUGIN_DATA` too.
- Antigravity has no skill tool. The agent reads `SKILL.md` with `read_file`, and that read loads the skill. After each `read_file` call, a `PostToolUse` hook in [`hooks.json`](../hooks.json) runs the Node script with `--antigravity-skill`. If the tool read `SKILL.md` of this skill, the script makes the file. Its name is the ID of the top-level conversation, so the checks also run for the subagents of that conversation. Antigravity gives the data directory of the plugin to the hooks as `PLUGIN_DATA`. The hook commands pass it on as `CLAUDE_PLUGIN_DATA`. Without `PLUGIN_DATA`, they use `~/.local/state/cyber-simple-english`.
- OpenCode loads the skill with the `skill` tool. The OpenCode plugin runs in the OpenCode server and has no hook command. After that tool, its `execute.after` hook calls the function of the Node script that makes the file. A subagent of OpenCode runs in a child session. The plugin asks OpenCode for the parent of the session. It makes the file, and runs the file check, with the ID of the session that the user started. OpenCode gives no data directory to a plugin. Thus the plugin uses `~/.local/state/cyber-simple-english`, and it gives that directory to the Python hook as `CLAUDE_PLUGIN_DATA`.
- If you resume the session, the file stays and the checks stay on. A forked session has a new session ID. When the skill loads again, the checks of the forked session start.
- At each skill load, the script removes the files that are older than 30 days.
- `CYBER_SIMPLE_ENGLISH_CHECKS=on` runs the checks in every session. `CYBER_SIMPLE_ENGLISH_CHECKS=off` stops them.
- The file check of the OpenCode plugin reads the variable from the environment of the OpenCode server. The background service of OpenCode does not get the environment of the shell. `opencode service set env` sets a variable for the service. The reply check of the plugin runs in the terminal UI and reads the variable from the environment of the shell.

## Trace an edit

1. After a Claude Code `Write`, `Edit`, or `MultiEdit` in a session where the checks run, the Python hook resolves the path. It skips excluded paths and files without the `.md` suffix.
2. The hook checks the file as descriptive text. It also checks security terms marked for replacement. After a `Write`, the report covers the whole file, because all of its text is new. After an `Edit` or a `MultiEdit`, the report covers only the lines that the edit changed. A line that the new text repeats from the start or the end of the old text is not a changed line. If the edit changes a sentence that starts on an older line, a finding on that sentence stays in the report. If the new text is at more than one place in the file, the report covers each place. If the file does not hold the new text, for example because another hook changed the file, the report covers the whole file.
3. For edits with old and new text, it reports protected items that disappeared. A full write has no prior text. For both additions and losses, use [the standalone comparison](linting.md#compare-two-files).
4. The hook sends findings to standard error with exit status 2. It limits each list of writing, terminology, and removal findings to 12 entries. The edit already took place. The last line of the report says that the agent corrects the findings only in the text that the agent wrote.

Codex edits a file with `apply_patch`, and the hook input holds the patch. In a session where the checks run, the Python hook checks each Markdown file that the patch adds or updates. It applies the same exclusions, limits, and last line as in Claude Code.

- For a file that the patch adds, the report covers the whole file. For a file that the patch updates, the report covers only the lines that the patch added. The hook also reports the protected items that the patch removed.
- The hook finds the place of the added lines with the unchanged lines that the patch gives around them. If the file does not hold those lines in that form, the report covers the whole file.
- The hook prints the report as `additionalContext` with exit status 0. Codex adds that text to the context of the model. In Codex, exit status 2 replaces the tool result, so the hook does not use it.
- Codex cuts a hook message at about 2,500 tokens. The hook stops the report at 6,000 characters, after a whole finding, and says so. The last line of the report stays after that notice.
- If `node` or `python3` is missing, the hook command exits with status 0 and no output.
- The hook command starts Python with `-B`, so Python writes no `__pycache__` directory in the copy of the plugin.
- A shell command that writes a file with another tool, such as `printf`, starts no file check.

Gemini CLI writes a file with `write_file` and edits a file with `replace`. The input of each tool has the keys of a Claude Code `Write` or `Edit`. Thus, in a session where the checks run, the report is the same as in Claude Code, with the same exclusions, limits, and last line.

- The `AfterTool` hook prints the report as `additionalContext` with exit status 0. Gemini CLI appends that text to the result of the tool. In Gemini CLI, exit status 2 replaces the tool result, so the hook does not use it.
- Gemini CLI also runs the hook after a tool that failed. That tool wrote no text, so the hook prints nothing.
- The hook stops the report at 6,000 characters, as in Codex.
- If `node` or `python3` is missing, the hook command exits with status 0 and no output. Gemini CLI reads the error text of a failed command as a decision.
- The hook command starts Python with `-B`, so Python writes no `__pycache__` directory in the extension. If a file in the directory of an extension is new or changed, Gemini CLI skips the extension.
- A shell command that writes a file starts no file check.

Copilot CLI writes a file with `create` and edits a file with `edit`. The Python hook gives the input of each tool the keys of a Claude Code `Write` or `Edit`. Thus, in a session where the checks run, the report is the same as in Claude Code, with the same exclusions, limits, and last line.

- Copilot CLI gives a model of the Codex family `apply_patch` in place of `create` and `edit`. The hook input holds the patch in the format of Codex, and the report is the same as in Codex.
- The `postToolUse` hook prints the report as `additionalContext` with exit status 0. Copilot CLI appends that text to the result of the tool. In Copilot CLI, exit status 2 shows the error text to the user and not to the model, so the hook does not use it.
- Copilot CLI runs the hook only after a tool that succeeded.
- The hook stops the report at 6,000 characters, as in Codex.
- If `node` or `python3` is missing, the hook command exits with status 0 and no output.
- A shell command that writes a file starts no file check.

Antigravity writes a file with `write_file` and edits a file with `edit_file`. The Python hook gives the input of each tool the keys of a Claude Code `Write`, `Edit`, or `MultiEdit`. Thus, in a session where the checks run, the report is the same as in Claude Code, with the same exclusions, limits, and last line.

- If `write_file` appends to a file, the report covers only the appended text.
- Antigravity has no hook output that adds text to a tool result. The `PostToolUse` hook gets the result of the tool. It returns that result, with the report after it, as `overwriteResult` with exit status 0. The model sees both in the result of the tool.
- Antigravity CLI before 1.5.22 gives the hook no tool result. The hook then prints nothing, so the model keeps the result of the tool.
- Antigravity also runs the hook after a tool that failed. That tool wrote no text, so the hook prints nothing.
- The hook stops the report at 6,000 characters, as in Codex.
- If `node` or `python3` is missing, the hook command exits with status 0 and no output.
- The hook command starts Python with `-B`, so Python writes no `__pycache__` directory in the plugin. Antigravity keeps the directory of an installed plugin read-only.
- Antigravity reads the hooks of a plugin from `hooks.json` in the root of the plugin. The other integrations declare their hooks in other files.
- A shell command that writes a file starts no file check.

OpenCode writes a file with `write` and edits a file with `edit`. The OpenCode plugin gives the input of each tool the keys of a Claude Code `Write` or `Edit`. It sends that event to the Python hook. OpenCode gives a model of the GPT family the `patch` tool in place of the two. The patch has the format of a Codex `apply_patch` call, so the plugin sends it to the Python hook as that call. The report then has the form of the Codex report, and the plugin adds it to the tool result. Thus, in a session where the checks run, the report is the same as in Claude Code, with the same exclusions, limits, and last line.

- The plugin appends the report to the content of the tool result. The model sees both in the result of the tool.
- The `execute.after` hook also gets a tool that failed. That tool wrote no text, so the plugin adds nothing.
- If `python3` is missing, the plugin adds nothing.
- A shell command that writes a file starts no file check.

## Trace a reply

In a session where the checks run, the `Stop` hook of Claude Code or Codex reads the final assistant message. If it finds a problem such as a filler opening, it returns a `systemMessage`, which the agent shows to the user. It exits with status 0 so the reply check cannot force a retry. The terminal UI of Codex shows the message as a hook warning. `codex exec` prints no hook message.

Gemini CLI has no `Stop` event. Its `AfterAgent` hook reads the final text of the turn and returns the same `systemMessage`. In Gemini CLI, a `decision` field or exit status 2 starts a retry turn, so the hook uses neither. The terminal UI of Gemini CLI shows the message. `gemini -p` prints the message to standard error, after the words "Hook system message".

Copilot CLI has no reply check. Its `agentStop` hook gets the path of a session log and no reply text. The documentation of Copilot CLI does not give the format of that log.

Antigravity has no reply check. Its `Stop` hook gets no reply text. The only answer that Antigravity reads from that hook, `continue`, keeps the agent running.

OpenCode has no `Stop` hook. The OpenCode plugin has [a part](../src/opencode/tui.js) that runs in the terminal UI. At the event `session.execution.succeeded`, that part reads the last assistant message after the last user message of the session. It sends the text to the Python hook as a `Stop` event and shows the `systemMessage` as a toast. A toast adds no message and no turn to the session. The final message of a subagent gets no toast. `opencode run` has no terminal UI, so it shows no message.

The file exclusions do not affect replies. See [the standalone reply check](linting.md#select-a-check) for the findings that affect its exit status.
