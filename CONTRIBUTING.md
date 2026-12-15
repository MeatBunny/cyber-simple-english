# Contribute to Cyber Simple English

Use an issue for a question or a bug. Pull requests are welcome.

- Before you push, run the six commands in [check.yml](.github/workflows/check.yml).
- The rule block, the term table, and the version each have copies in more than one file. The start of `evals/check_numbers.py` lists the copies. Change all copies together.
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
| Session rules | [System prompt](prompts/system-prompt.md), [agent rules](rules/AGENTS.md), [output style](output-styles/cyber-simple-english.md). Keep the extra instruction at the end of the agent rules. |
| Reply rules | Update the session rules and the reply section of [SKILL.md](skills/cyber-simple-english/SKILL.md). |
| Term table | Copy the [skill reference](skills/cyber-simple-english/references/cyber-terms.md) into [the conditional rule](rules/cyber-terms.md). Keep its front matter. Copy the last four tables into the skill. |
| Version | Update the skill, [Claude plugin](.claude-plugin/plugin.json), [Claude marketplace](.claude-plugin/marketplace.json), [Codex plugin](.codex-plugin/plugin.json), and [Antigravity plugin](.antigravity-plugin/plugin.json). |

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

For changes to the Pi runner, also run `python3 -m unittest discover -s evals`. These tests run locally without a model account. See the [evaluation guide](evals/README.md) for live runs.

## Test the agent integrations

The agent tests start the real Claude Code and OpenCode CLIs and check what the hooks and the plugin send to the model. They need no API key and no vendor account. Each agent talks to the [fake model server](tests/agents/fake_model.py) on 127.0.0.1 inside the test machine, and a firewall rule blocks all other traffic of the agent. The agents run with every approval bypassed, so run them only in a throwaway machine, never on your workstation.

To run the tests in VMs on a libvirt host, copy `tests/agents/local.sh.example` to `tests/agents/local.sh` and set the host. Then run this command from the repository root.

```sh
tests/agents/vm.sh claude opencode
```

If the `cse-test` network or the golden Ubuntu 24.04 image in `/var/lib/libvirt/images/cse/` is missing, the script makes it. It rebuilds the image after 30 days. It starts one VM for each agent and destroys each VM after its run. Exit status 0 means that all checks passed, 1 that a check failed, and 2 that the host was busy or the run broke.

The results are in `scratch/agent-tests/<run id>/<agent>/`. The file `assertions.txt` has one PASS or FAIL line for each check. The folder also holds the agent version, the request log of the fake model, and the agent output.

In another throwaway Linux machine with Node.js 22.20 or later, Python 3, curl, and nftables, run `sudo tests/agents/run.sh claude` from a copy of the repository. The results are then in `/var/tmp/cse-results/`.

## Release process

A tag push that matches `v*` starts the [release workflow](.github/workflows/release.yml). For example, tag `v1.2.0` selects the section that starts with `## 1.2.0,` in the [changelog](CHANGELOG.md). An empty notes file stops the release.

The workflow publishes the notes and a ZIP archive of the skill directory. The archive excludes the plugin hooks. To inspect a local archive without publishing a release, run these commands in a Bash shell with Git and Python 3.

```sh
work=$(mktemp -d)
git archive --format=zip -o "$work/skill.zip" --prefix=cyber-simple-english/ HEAD:skills/cyber-simple-english
python3 -m zipfile -l "$work/skill.zip"
```

Look for `cyber-simple-english/SKILL.md` and six reference files. The archive contains the committed version.

[Architecture](docs/architecture.md) | [Project overview](README.md)
