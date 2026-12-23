# Troubleshooting

[Installation and capabilities](agent-integrations.md) | [Standalone checks](linting.md)

## Missing rules

First check whether your installation includes a session hook. A ZIP or skills CLI install supplies the skill only. Ask for `cyber-simple-english` by name. If the agent cannot find it, check the skill directory for `SKILL.md` and `references/` at the same level.

| Symptom | Check and recovery |
|---|---|
| Claude Code does not load the skill | Check the plugin list and run `node --version` in the environment that starts the agent. Enable the plugin, then start a new session. The rules load with the skill, not at session start. |
| Codex skips a hook | Open `/hooks` in an interactive session. Review each command before you grant trust. A plugin update that changes a hook needs a new review. Check the status before you use `codex exec`. |
| Gemini CLI does not list the skill | Check `/extensions list` for `cyber-simple-english`. If the extension is missing, [install it](agent-integrations.md#gemini-cli) and start a new session. Then look for the skill in `/skills list`. |
| Copilot CLI does not list the skill | Check `/plugin list` for `cyber-simple-english`. If the plugin is missing, [install it](agent-integrations.md#github-copilot-cli) and start a new session. Then look for the skill in `/skills list`. |
| Goose cannot find the skill | Run the [skills installer](agent-integrations.md#goose) and select Goose. Look for the skill in the skill list of Goose. |
| OpenCode applies no rules | The rules load with the skill. An `instructions` entry loads only a short text about the skill. [Install the plugin](agent-integrations.md#opencode), or run the skills installer and select OpenCode. Then restart OpenCode. |
| Antigravity shows no term table on startup | The rule loads for security text. Check that both rules are present and request a security rewrite. |
| Claude Code cannot find the output style | Use the [full style name](agent-integrations.md#claude-code) in the configuration. Check the selected style in `/config`. |

After the change, repeat the [rewrite test](agent-integrations.md#test-the-rewrite). To see the text that the session hook sends, run the activation script from the repository root.

```sh
node src/hooks/cyber-simple-english-activate.js --skill-pointer
```

The text starts with "The cyber-simple-english skill is installed." It holds no rules, because [the rules load with the skill](architecture.md#how-the-rules-load). Without `--skill-pointer`, the script prints the Codex text, which names the skill directory. If that output is empty, the script did not find `skills/cyber-simple-english/SKILL.md`. Restore the complete plugin and repeat the test.

## No file feedback

Use Claude Code, Codex, Gemini CLI, Copilot CLI, Antigravity, or OpenCode 2 with its plugin. In each of them, the checks are off until the skill loads in the session. Ask for `cyber-simple-english` by name first, or set `CYBER_SIMPLE_ENGLISH_CHECKS=on`. Then ask the agent to use its file writer to save this exact sentence in a new `sample.md` outside the agent configuration directory.

> You should simply read the log if the check fails.

Inspect the write result for three findings. In Codex, Gemini CLI, Copilot CLI, Antigravity, and OpenCode, the report goes to the agent, so ask the agent what the file check reported. A shell command that writes the file bypasses the editor hook. The Codex check, the Gemini CLI check, the Copilot CLI check, and the Antigravity check need Node.js and Python 3. If one is missing, the check stays quiet. The Codex check runs only after you trust its hooks in `/hooks`. The Antigravity check also needs Antigravity CLI 1.5.22 or later. The OpenCode check needs Python 3. If the result is silent, run `python3 evals/ste_lint.py SAMPLE_PATH` from the repository root. Replace `SAMPLE_PATH` with the absolute path of the sample file. The standalone check needs Python 3. If it finds the problems, check the hook configuration.

| Setting | Default | Effect |
|---|---|---|
| `CYBER_SIMPLE_ENGLISH_CHECKS` | The checks are off until the skill loads in the session | Set to `on` to run the file check and the reply check in every session. Set to `off` to stop both checks. |
| `CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE` | No extra exclusions | Absolute path patterns separated by `:` on Unix or `;` on Windows. The value `*` disables file checks. |
| `CYBER_SIMPLE_ENGLISH_STRICT` | Off | Set to `1` to check perfect tenses and changes among verification verbs. |
| `CLAUDE_CONFIG_DIR` | `~/.claude` | The hook skips this directory and any path that contains a `.claude`, `.gemini`, or `.copilot` directory. The agents keep their own Markdown there, such as plans and memory files. |

The file hook checks both the original and resolved paths. If a pattern matches your sample, move the sample outside the excluded path and repeat the write. Restart the agent after changes to its environment. The file check of OpenCode reads the variables in the OpenCode server. For the background service of OpenCode, run `opencode service set env NAME VALUE` and then `opencode service restart`. The reply check of OpenCode reads `CYBER_SIMPLE_ENGLISH_CHECKS` in the terminal UI, from the environment of your shell. Of these variables, only `CYBER_SIMPLE_ENGLISH_CHECKS` affects the reply check.

## Unexpected results

- A step passes the hook but fails the procedural check. The hook uses descriptive limits. Run the [procedural example](linting.md#try-a-failing-step-and-its-correction) for step-specific results.
- A rewrite loses a repeated value. The comparison counts distinct values. Check the number of occurrences and their order in both files.
- `codex exec` shows no message from the reply check. `codex exec` prints no hook message. Use the terminal UI of Codex to see the message.
- `opencode run` shows no message from the reply check. The reply check of OpenCode runs in the terminal UI. Start `opencode` to see the message.
- Copilot CLI shows no message from the reply check. The Copilot CLI plugin has no reply check.
- Antigravity shows no message from the reply check. The Antigravity plugin has no reply check.
- The reply check reports a problem but the command exits with status 0. Check the [five counts in the reply gate](linting.md#select-a-check). The automatic hook also flags filler. Its warnings do not change the command's exit status.
- The dictionary count stays zero. Check both `not-approved.tsv` and `approved.txt` in `tools/ste-dictionary/`. If either file is missing, the linter skips the dictionary check. [Build both lists](linting.md#check-terms-and-vocabulary) and confirm that the completion message appears. A word in both lists can still produce zero findings because the linter cannot distinguish parts of speech.
- A finding persists after a correction. Read the reported line and check for another occurrence. The hook limits the number of details in each report.
