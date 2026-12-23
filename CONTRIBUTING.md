# Contribute to Cyber Simple English

Use an issue for a question or a bug. Pull requests are welcome.

- Before you push, run the six commands in [check.yml](.github/workflows/check.yml).
- The rule block, the session text, the term table, and the version each have copies in more than one file. The start of `evals/check_numbers.py` lists the copies. Change all copies together.
- If an agent wrote the code, say so in the pull request.
- Do not put attribution trailers on commits or pull requests.
- A change to a row of the term table ([cyber-terms.md](skills/cyber-simple-english/references/cyber-terms.md)) needs the approval of the maintainer.

For a new row in the term table, record these items in the pull request:

- The spelling and the capitals that the maker or the standard uses, and the source that you opened
- The permitted part of speech
- Each second meaning, and each word that is almost the same
- For an abbreviation: if it is standard in the field, and how a person says it (for "a" or "an")
- Code font or normal font
- A definition in ten words or fewer
- Plain words for a layperson
- If the linter can flag the term when it does not know the sense

## Find the files to change

| Change | Files to keep together |
|---|---|
| Rule block | [System prompt](prompts/system-prompt.md), [output style](output-styles/cyber-simple-english.md). |
| Session text | The `ABOUT` sentences in the [hook script](src/hooks/cyber-simple-english-activate.js), the [text for Antigravity and OpenCode](rules/AGENTS.md), and the [context file for Gemini CLI](.gemini-extension/GEMINI.md). Each text ends with the way that its agent loads the skill. |
| Reply rules | Update the rule block and the reply section of [SKILL.md](skills/cyber-simple-english/SKILL.md). |
| Term table | Copy the [skill reference](skills/cyber-simple-english/references/cyber-terms.md) into [the conditional rule](rules/cyber-terms.md). Keep its front matter. |
| Version | Update the skill, [Claude plugin](.claude-plugin/plugin.json), [Claude marketplace](.claude-plugin/marketplace.json), [Codex plugin](.codex-plugin/plugin.json), [Antigravity plugin](.antigravity-plugin/plugin.json), [Gemini CLI extension](.gemini-extension/gemini-extension.json), and [Copilot CLI plugin](.github/plugin/plugin.json). |

## Check a change

Run these commands from the repository root. The [CI workflow](.github/workflows/check.yml) uses Node.js 22 and Python 3.12.

```sh
python3 evals/ste_lint.py --self-test
node --test src/hooks/cyber-simple-english-activate.test.js
python3 src/hooks/test_lint_hook.py
python3 tools/ste-dictionary/ste_dict_lint.py --self-test
python3 evals/check_numbers.py
python3 tests/agents/fake_model.py --self-test
```

Each command must exit with status 0. If `evals/check_numbers.py` reports a mismatch, find the affected row above. Compare the copies with the intended text and preserve file-specific instructions. Run the check again after the correction.

For changes to a benchmark runner in `evals/`, also run `python3 -m unittest discover -s evals`. These tests run locally with Node.js and without a model account. See the [evaluation guide](evals/README.md) for live runs.

## Test the agent integrations

The agent tests start the real agent CLIs: Claude Code, OpenCode 2, Codex, Gemini CLI, GitHub Copilot CLI, Goose, and Antigravity (`agy`). Each agent gets this repository as the [install guide](docs/agent-integrations.md) tells users. The Codex test first runs a prompt that names the skill, to show that the prompt alone starts the checks. Gemini CLI gets the extension that `tools/gemini-extension.sh` builds, as in a release. Its test first runs the prompt in a session that has `CYBER_SIMPLE_ENGLISH_CHECKS=off`, to show that the variable reaches the hooks of the extension. Copilot CLI gets the plugin from a marketplace in the copy of the repository. Its test first runs the prompt with a model of the Codex family, which writes the file with `apply_patch`. OpenCode gets the plugin as a package, from a git repository that the test makes from the copy. Its test first runs the prompt with the older installation: the skill from the skills CLI, the `instructions` entry, and the path of the plugin directory. That session shows that the model gets the skill and the session text one time. A second session runs the prompt with a model of the GPT family, which writes the file with `patch`. In the OpenCode test, the fake model also edits the file after the write, to show that the report covers only the new text. The fake model then starts a subagent that writes a second file, to show that the check runs in the session of a subagent. The tests check what the hooks, the plugins, and the skill send to the model. They need no API key and no vendor account. Each agent talks to the [fake model server](tests/agents/fake_model.py) on 127.0.0.1 inside the test machine, and a firewall rule blocks all other traffic of the agent. The agents run with every approval bypassed, so run them only in a throwaway machine, never on your workstation.

Run the tests in VMs on a libvirt host. For the final push, or if that host is busy, use the [agents workflow](.github/workflows/agents.yml) on GitHub-hosted runners instead. The workflow runs on a pull request, on a push to `main`, and on request.

To run the tests in VMs, copy `tests/agents/local.sh.example` to `tests/agents/local.sh` and set the host. Then run this command from the repository root. To run fewer agents, give their names: `claude`, `opencode`, `codex`, `gemini`, `copilot`, `goose`, `agy`.

```sh
tests/agents/vm.sh
```

If the `cse-test` network or the golden Ubuntu 24.04 image in `/var/lib/libvirt/images/cse/` is missing, the script makes it. It rebuilds the image after 30 days and after a change to the image setup in the script. If the network has no `no-ping` option for its DHCP server and no VM of the tests exists, the script makes the network again. It starts one VM with 4 GB of RAM for each agent and destroys each VM after its run. If the new VMs and the running VMs need more RAM than the host has, the host is busy. Exit status 0 means that all checks passed, 1 that a check failed, and 2 that the host was busy or the run broke.

The results are in `scratch/agent-tests/<run id>/<agent>/`. The file `assertions.txt` has one PASS or FAIL line for each check. The folder also holds the agent version, the request log of the fake model, and the agent output. Two files are for work on the speed of the tests. The file `times.txt` has the time of each step of the run, and `boot.txt` has the boot times of the test machine.

In another throwaway Linux machine with Node.js 22.20 or later, Python 3, curl, nftables, and bzip2, run `sudo tests/agents/run.sh claude` from a copy of the repository. Give one agent name. The results are then in `/var/tmp/cse-results/`. The OpenCode test also needs git. The Codex, Gemini CLI, and OpenCode tests also need tmux. They read the message of the reply check on the screen of the terminal UI. If tmux is missing, the script installs it with `apt-get`.

To work on the checks without an agent, run them on the results of an earlier run. Give the results folder of one agent and the name of that agent. This example uses the Claude Code results of run `20261222-213000`.

```sh
REPLAY=scratch/agent-tests/20261222-213000/claude tests/agents/run.sh claude
```

The command starts no agent CLI. It needs no VM and no root, so you can run it on your workstation. It runs only the checks of `run.sh` on the recorded files: the request log, the agent output, the session marks, and the screen of the terminal UI. It prints one PASS or FAIL line for each check and writes nothing to the folder. A replay shows only that the checks agree with a recording. It shows nothing about an agent, so run the tests in VMs after you change a check. If an older version of `run.sh` recorded the folder, a file that a check reads can be missing, and that check fails.

## Release process

A tag push that matches `v*` starts the [release workflow](.github/workflows/release.yml). For example, tag `v1.2.0` selects the section that starts with `## 1.2.0,` in the [changelog](CHANGELOG.md). An empty notes file stops the release.

The workflow publishes the notes and a ZIP archive of the skill directory. The archive excludes the plugin hooks. The workflow also publishes the Gemini CLI extension in two files with the same content, `linux.cyber-simple-english.tar.gz` and `darwin.cyber-simple-english.tar.gz`. Gemini CLI selects the file whose name starts with the platform of the user. The files of the extension root are in `.gemini-extension/`. To build the extension in a new directory, run `tools/gemini-extension.sh DIRECTORY`. To install that build, run `gemini extensions install DIRECTORY`.

To inspect a local archive without publishing a release, run these commands in a Bash shell with Git and Python 3.

```sh
work=$(mktemp -d)
git archive --format=zip -o "$work/skill.zip" --prefix=cyber-simple-english/ HEAD:skills/cyber-simple-english
python3 -m zipfile -l "$work/skill.zip"
```

Look for `cyber-simple-english/SKILL.md` and six reference files. The archive contains the committed version.

[Architecture](docs/architecture.md) | [Project overview](README.md)
