# Install and verify an integration

[Start here](../README.md) | [Writing examples](writing.md) | [Troubleshooting](troubleshooting.md)

Install your agent first. Choose one path below. A skill supplies instructions on request. A hook runs automatically on an event such as a session start or a file edit.

| Agent | Skill | At session start | Security terms | Markdown check | Reply check |
|---|---|---|---|---|---|
| [Claude Code](#claude-code) | Included | Short text about the skill | On skill load | After skill load | After skill load |
| [OpenAI Codex](#openai-codex) | Included | Short text from a trusted hook | File path in context | After skill load | After skill load |
| [Gemini CLI](#gemini-cli) | Included | Short text from a context file | Skill reference | After skill load | After skill load |
| [GitHub Copilot CLI](#github-copilot-cli) | Included | Short text from a hook | Skill reference | After skill load | No |
| [Goose](#goose) | Skills CLI | Nothing | Skill reference | No | No |
| [OpenCode](#opencode) | Included | Short text from the plugin | Skill reference | After skill load | After skill load, in the terminal UI |
| [Google Antigravity](#google-antigravity) | Included | Short text from a rule | Conditional rule | After skill load | No |

The table describes the integrations in this repository. The [agent tests](../CONTRIBUTING.md#test-the-agent-integrations) start each agent in the table and check what reaches the model. Other agents that accept [Agent Skills](https://agentskills.io) can try the manual install. The project has not tested those agents.

## Claude Code

Install Node.js and Python 3 for the hooks. Run these commands in a terminal.

```
claude plugin marketplace add MeatBunny/cyber-simple-english
claude plugin install cyber-simple-english@cyber-simple-english
```

The plugin includes these components.

- The skill
- A hook that tells each session that the skill is installed. The agent loads the skill for security text, and the rules load with the skill.
- A hook that adds the term table to the skill
- A check of each Markdown file that the agent writes or edits
- A check of each reply
- An output style

The checks are advisory and block nothing. They are off until the skill loads in a session. To run them in every session, set `CYBER_SIMPLE_ENGLISH_CHECKS=on`, for example in a project that holds only security documentation. To stop them, set `CYBER_SIMPLE_ENGLISH_CHECKS=off`.

The output style is optional. Select it in `/config` under **Output style**, or add this line to `~/.claude/settings.json`. The short name does not resolve.

```json
{"outputStyle": "cyber-simple-english:cyber-simple-english"}
```

To exclude files from the file check, set `CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE` to a list of glob patterns for absolute paths. Separate the patterns with `:` (on Windows, with `;`). To stop the file check, set the variable to `*`. To enable the Strict STE checks in the file hook, set `CYBER_SIMPLE_ENGLISH_STRICT=1`. They count synonym rotation (`check`/`verify`/`confirm`/`validate`/`ensure`) and the perfect tenses.

To verify the file check, ask the agent to load the skill. Then ask it to write the [test sentence](troubleshooting.md#no-file-feedback) to a new Markdown file. Look for a report after the write.

## OpenAI Codex

Install Node.js and Python 3 for the hooks. Run these commands in a terminal.

```
codex plugin marketplace add MeatBunny/cyber-simple-english
codex plugin add cyber-simple-english@cyber-simple-english
```

The plugin includes these components.

- The skill
- A hook that tells each session where the skill is. The agent reads the skill for security text, and the rules load with the skill.
- A hook that records the session where a shell command reads the skill
- A hook that records the session where your prompt names the skill with `$cyber-simple-english:cyber-simple-english`
- A check of each Markdown file that the agent adds or updates with `apply_patch`
- A check of each reply

The checks are advisory and block nothing. They are off until the agent reads the skill in a session, or until your prompt names the skill. The settings `CYBER_SIMPLE_ENGLISH_CHECKS`, `CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE`, and `CYBER_SIMPLE_ENGLISH_STRICT` work as in [Claude Code](#claude-code). The report of the file check goes to the agent. The terminal UI of Codex shows the message of the reply check as a hook warning. `codex exec` prints no hook message.

Codex does not run a hook until you trust it. Start Codex one time in interactive mode. At the "Hooks need review" prompt, review each command in `/hooks` and press **t** to trust it. If you do not trust a hook, `codex exec` skips it and shows no warning. After a plugin update that changes a hook or its script, Codex asks for a new review. The hooks run in the Codex CLI too, not only in the desktop app. The agent tests show this with `codex exec`.

Start a new session. Check the hook status in `/hooks` and run the rewrite below. To verify the file check, ask the agent to read the skill. Then ask it to write the [test sentence](troubleshooting.md#no-file-feedback) to a new Markdown file, and ask what the file check reported.

## Gemini CLI

Install Node.js and Python 3 for the hooks. Run this command in a terminal on Linux or macOS.

```
gemini extensions install https://github.com/MeatBunny/cyber-simple-english
```

Gemini CLI shows what the extension adds, with its hooks, and asks for your consent. When an update changes what the extension adds, Gemini CLI asks again. The extension includes these components.

- The skill
- A context file that tells each session that the skill is installed. The agent loads the skill with the `activate_skill` tool for security text, and the rules load with the skill.
- A hook that records the session where the agent loads the skill
- A check of each Markdown file that the agent writes with `write_file` or edits with `replace`
- A check of each reply

The checks are advisory and block nothing. They are off until the agent loads the skill in a session. The settings `CYBER_SIMPLE_ENGLISH_CHECKS`, `CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE`, and `CYBER_SIMPLE_ENGLISH_STRICT` work as in [Claude Code](#claude-code). The report of the file check goes to the agent, in the result of the tool. The terminal UI of Gemini CLI shows the message of the reply check. `gemini -p` prints the message to standard error. The hooks keep one empty file for each session in `~/.local/state/cyber-simple-english`.

Gemini CLI gets the extension from the latest [release](https://github.com/MeatBunny/cyber-simple-english/releases). It uses the file `linux.cyber-simple-english.tar.gz` or `darwin.cyber-simple-english.tar.gz`. The repository root is not an extension. A release has no file for Windows. On Windows, install the skill with the [skills CLI](#goose).

The skills CLI puts a copy of the skill in `~/.agents/skills`. Gemini CLI uses that copy before the copy in the extension. If no other agent reads that copy, remove it with `npx skills remove cyber-simple-english -g`.

Start a new session. Check `/extensions list` and `/skills list` for `cyber-simple-english`, then request the rewrite below. To verify the file check, ask the agent to load the skill. Then ask it to write the [test sentence](troubleshooting.md#no-file-feedback) to a new Markdown file, and ask what the file check reported.

## GitHub Copilot CLI

Install Node.js and Python 3 for the hooks. Run these commands in a terminal.

```
copilot plugin marketplace add MeatBunny/cyber-simple-english
copilot plugin install cyber-simple-english@cyber-simple-english
```

Copilot CLI runs the hooks of an installed plugin and does not ask you to review them. The plugin includes these components.

- The skill
- A hook that tells each session that the skill is installed. The agent loads the skill with the `skill` tool for security text, and the rules load with the skill.
- A hook that records the session where the agent loads the skill
- A check of each Markdown file that the agent writes with `create`, edits with `edit`, or changes with `apply_patch`

The file check is advisory and blocks nothing. It is off until the agent loads the skill in a session. The settings `CYBER_SIMPLE_ENGLISH_CHECKS`, `CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE`, and `CYBER_SIMPLE_ENGLISH_STRICT` work as in [Claude Code](#claude-code). The report of the file check goes to the agent, in the result of the tool. The hooks are Bash commands. They keep one empty file for each session in `~/.copilot/plugin-data`.

The plugin has no reply check. At the end of a turn, Copilot CLI gives a hook the path of a session log and no reply text. The documentation of Copilot CLI does not give the format of that log.

The skills CLI puts a copy of the skill in `~/.agents/skills`. Copilot CLI uses that copy before the copy in the plugin. If no other agent reads that copy, remove it with `npx skills remove cyber-simple-english -g`.

Start a new session. Check `/plugin list` and `/skills list` for `cyber-simple-english`, then request the rewrite below. To verify the file check, ask the agent to load the skill. Then ask it to write the [test sentence](troubleshooting.md#no-file-feedback) to a new Markdown file, and ask what the file check reported.

## Goose

Install Node.js 22.20 or later with `npx`. Run the installer.

```
npx skills add MeatBunny/cyber-simple-english -g
```

This command uses the [skills CLI](https://github.com/vercel-labs/skills). It installs the skill only, with no hooks and no output style. Without `-g`, the skill installs in the current project only.

Select each target agent in the installer. Check its skill list for `cyber-simple-english`, then request the rewrite below.

## OpenCode

These steps are for OpenCode 2. The project does not support OpenCode 1.

Install Python 3 for the checks. Run this command in a terminal.

```
opencode plugin add github:MeatBunny/cyber-simple-english
```

The command installs this repository as a package and adds it to the `plugins` array of your global `opencode.json`. The plugin includes these components.

- The skill
- A short text in each session. The text says that the skill is installed. It also says that the agent loads the skill before it writes, rewrites, or checks security text.
- A hook that records the session where the agent loads the skill with the `skill` tool
- A check of each Markdown file that the agent writes with `write`, edits with `edit`, or changes with `patch`
- A check of each reply, in the terminal UI

The rules load with the skill. The package stays on the version that you installed. To get a new version, run `opencode plugin update`.

The checks are advisory and block nothing. They are off until the agent loads the skill in a session. A subagent gets the file check of the session that started it. The report of the file check goes to the agent, in the result of the tool. The plugin keeps one empty file for each session in `~/.local/state/cyber-simple-english`.

The reply check runs in the terminal UI of OpenCode. If the final reply of a turn breaks the reply rules, the terminal UI shows the message of the check for 10 seconds. The message goes to you and not to the agent. `opencode run` has no terminal UI, so it shows no message.

The settings `CYBER_SIMPLE_ENGLISH_CHECKS`, `CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE`, and `CYBER_SIMPLE_ENGLISH_STRICT` work as in [Claude Code](#claude-code). The file check runs in the OpenCode server and reads them from the environment of the server. The background service of OpenCode does not get the environment of your shell. To set a variable for the service, run these commands.

```
opencode service set env CYBER_SIMPLE_ENGLISH_CHECKS on
opencode service restart
```

The reply check reads `CYBER_SIMPLE_ENGLISH_CHECKS` from the environment of the terminal UI, which is the environment of your shell.

Restart OpenCode. Try the rewrite below. To verify the file check, ask the agent to load the skill. Then ask it to write the [test sentence](troubleshooting.md#no-file-feedback) to a new Markdown file, and ask what the file check reported.

You can install the skill and the short text without the plugin. That installation has no checks. Install Node.js 22.20 or later with `npx`. Run the installer and select OpenCode.

```
npx skills add MeatBunny/cyber-simple-english -g
```

The installer puts the skill in `~/.agents/skills/cyber-simple-english`. OpenCode reads that directory and shows the skill to the agent in each session.

Then add this URL to the `instructions` array of `opencode.json`. OpenCode then loads the short text in each session.

```json
{
  "instructions": [
    "https://raw.githubusercontent.com/MeatBunny/cyber-simple-english/main/rules/AGENTS.md"
  ]
}
```

The text holds no rules. Without the skill, the agent gets no rules. If you add the plugin later, you can keep the `instructions` entry, because the plugin does not add the text a second time. The skills CLI puts a copy of the skill in `~/.agents/skills`. OpenCode uses that copy before the copy in the plugin. If no other agent reads that copy, remove it with `npx skills remove cyber-simple-english -g`.

An older installation has a clone of this repository, and the `plugins` array holds the path of the `src/opencode` directory in the clone. That installation still works. To update it, run `git pull` in the clone. To change to the package, remove the path from the `plugins` array. Then run the `opencode plugin add` command above.

## Google Antigravity

Install Node.js and Python 3 for the hooks. Run this command in a terminal.

```
agy plugin install https://github.com/MeatBunny/cyber-simple-english
```

Antigravity runs the hooks of an enabled plugin and does not ask you to review them. If an older version of the plugin is installed, the same command replaces it. The plugin includes these components.

- The skill
- A rule that is always on. It is a short text. It says that the skill is installed and that the agent loads the skill for security text. The writing rules arrive with the skill.
- A rule with the term table, which the agent reads only for security text
- A hook that records the session where the agent reads the skill
- A check of each Markdown file that the agent writes with `write_file` or edits with `edit_file`

The file check is advisory and blocks nothing. It is off until the agent reads `SKILL.md` of the skill in a session. The settings `CYBER_SIMPLE_ENGLISH_CHECKS`, `CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE`, and `CYBER_SIMPLE_ENGLISH_STRICT` work as in [Claude Code](#claude-code). The report of the file check goes to the agent, in the result of the tool. The file check needs Antigravity CLI 1.5.22 or later. With an older version, the check stays quiet. The hooks are `sh` commands. They keep one empty file for each session in the data directory that Antigravity gives to the plugin. For Antigravity CLI, that directory is `~/.gemini/antigravity-cli/plugin_data/cyber-simple-english`.

The agent tests run the plugin in Antigravity CLI on Linux. The project has not tested the hooks in the Antigravity App, in the Antigravity IDE, or on Windows.

The plugin has no reply check. At the end of a turn, Antigravity gives a hook no reply text. The only answer that Antigravity reads from that hook keeps the agent running.

Start a new session. Run `agy plugin list --json` and check the output for the skill, both rules, and the hook `cyber-simple-english`. Try the rewrite below with a security term such as `blocklist`. To verify the file check, ask the agent to read the skill. Then ask it to write the [test sentence](troubleshooting.md#no-file-feedback) to a new Markdown file, and ask what the file check reported.

## Manual install

Each [release](https://github.com/MeatBunny/cyber-simple-english/releases) has the file `cyber-simple-english-skill-<version>.zip`. Unzip it into the skills directory of your agent, for example `~/.claude/skills/` or `~/.agents/skills/`. The file holds the skill only, with no hooks and no output style.

Check that `cyber-simple-english/SKILL.md` and its `references/` directory sit directly under the skills directory. Restart the agent.

## An agent with no skill support

Paste the rule block of [prompts/system-prompt.md](../prompts/system-prompt.md) into the system prompt, `AGENTS.md`, or `.cursorrules`.

## Test the rewrite

Start a new session and paste this request.

> Use cyber-simple-english to rewrite this step for an analyst. "You should simply read the log if the check fails."

A suitable result is "If the check fails, read the log." The wording can vary. A good rewrite alone cannot prove that the hook ran. Check the agent's skill or hook status too. If the skill is missing, [check the installation](troubleshooting.md#missing-rules).
