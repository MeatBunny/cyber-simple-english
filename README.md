# Cyber Simple English

Cyber Simple English helps coding agents write cybersecurity procedures, training material, incident notes, and chat replies. It adapts [ASD-STE100 Simplified Technical English](https://www.asd-ste100.org/) to security work.

## Try a rewrite

1. [Choose your agent and install the skill](docs/agent-integrations.md).
2. Start a new session and paste this request.

   > Use cyber-simple-english to rewrite this runbook step for an analyst. "You should simply read `agent.log` if the check fails."

3. Check that the condition comes first and the file name stays the same.

   > If the check fails, read `agent.log`.

The agent writes the text. A separate linter can flag wording problems and changes to commands, numbers, or quoted errors. You can [try the linter](docs/linting.md) with Python 3 and a local copy of this repository.

## Choose a guide

| I want to... | Guide |
|---|---|
| Compare the seven integrations or install without a plugin | [Installation and feature table](docs/agent-integrations.md) |
| Write for a different reader or request a review | [Writing examples](docs/writing.md) |
| Check a file, compare edits, or set up CI | [Linting](docs/linting.md) |
| Diagnose a missing skill or a silent check | [Troubleshooting](docs/troubleshooting.md) |
| Trace how the rules reach an agent | [Architecture](docs/architecture.md) |
| Run an offline example or compare model output | [Evaluation](evals/README.md) |
| Change rules, run tests, or inspect a release | [Contributing](CONTRIBUTING.md) |

## Scope

Use the skill for security text that tells the reader what to do or what happened: runbooks, playbooks, training modules, lab guides, incident notes, READMEs, error messages, release notes, status updates, and the chat replies in that work. The rules do not apply to other work unless you ask for this style.

Avoid the skill for persuasive text and documents with mandatory wording.

- A risk narrative or an executive summary argues for a decision. Plain mode permits an assessment with its evidence and a likelihood ("Assessed, likely: the attacker read the mailbox."), but the rules give no pattern for an argument.
- A breach notification, an attestation, or a legal filing has wording that a law or a contract fixes.
- Marketing text needs persuasion. The rules delete it.

In a mixed document, such as a penetration test report, apply the skill only to the procedural sections: the reproduction steps and the remediation instructions.

The [skill](skills/cyber-simple-english/SKILL.md) uses Plain mode by default. Ask for Strict mode to apply the STE vocabulary rules. No tool can guarantee compliance with ASD-STE100.

## Credit and legal

This project started from [SimpleEnglish](https://github.com/AminBlg/SimpleEnglish) 2.1.1 by AminBlg, who wrote the rule engine, the skill, and the evaluation tools. The license is [MIT](LICENSE).

This project is unofficial. ASD and STEMG are not affiliated with it and do not endorse it. ASD-STE100 is a registered trademark of ASD. The repository paraphrases the rules. It contains no text from the specification and no content from the dictionary.
