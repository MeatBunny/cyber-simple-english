# Write for the reader

[Overview](../README.md) | [Install](agent-integrations.md) | [Check a file](linting.md)

Name the reader, the task, and any facts that must stay exact. For a rewrite, include the source passage.

## One event, three readers

> Use cyber-simple-english to rewrite this incident note for a new analyst. "At 09:20 UTC, the team blocked a phishing message."

Change the reader in the prompt to try each version.

| Reader | Example result |
|---|---|
| Security practitioner (default) | At 09:20 UTC, the team blocked a phishing message. |
| Learner | Phishing uses false messages to trick people into unsafe actions. At 09:20 UTC, the team blocked a phishing message. |
| General staff | At 09:20 UTC, the team blocked a message that tried to trick people. |

Keep the time and the action in each version. The source gives no evidence that anyone opened the message. Leave that question open.

The [term table](../skills/cyber-simple-english/references/cyber-terms.md) lists definitions, abbreviations, and words with distinct meanings. For a learner, define a new concept in ten words or fewer before the step that needs it.

## Choose the task

| Task | Request | What to expect |
|---|---|---|
| Write in Plain mode | "Write a runbook step for an analyst. If the export fails, read the log." | One action with its condition first. |
| Write in Strict mode | "Rewrite this timeline in Strict STE. The export has failed." | "The export failed." Strict mode applies [vocabulary restrictions](../skills/cyber-simple-english/references/strict-vocabulary.md) and simple tenses. |
| Review a passage | Check this step with cyber-simple-english. `Read the log if the export fails.` | The rule number, the original wording, and a correction for each finding. |
| Ask in chat | "Which step failed? The export failed. The upload did not start." | "The export failed." Replies stay in Plain mode, even during a Strict review. |

For the review example, [rule 5.4](../skills/cyber-simple-english/references/rule-catalog.md) puts the condition first. A correction is "If the export fails, read the log." Keep a restriction such as "only if" after the command.

When the current state matters, Plain mode permits "The service has stopped". Use the simple past for a timeline in either mode. No tool guarantees ASD-STE100 compliance.

## Review a technical rewrite

1. Compare the original commands, flags, quoted errors, and values with the rewrite. Use [the comparison tool](linting.md#compare-two-files) for a first pass.
2. Read each step in order. Check who performs it, where it runs, and which condition permits it.
3. Preserve uncertainty. For an incident, distinguish confirmed facts, assessments with evidence, and unknowns.

See [use cases](../skills/cyber-simple-english/references/use-cases.md) for labs, incident reports, error messages, and release notes. The [formatting guide](../skills/cyber-simple-english/references/technical-formatting.md) covers technical values. The [word list](../skills/cyber-simple-english/references/word-swaps.md) suggests shorter alternatives.
