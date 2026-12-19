# Use cases beyond documentation

STE was built for aircraft maintenance manuals. The same properties transfer to any text where a misreading has a cost: one meaning per word, short sentences, condition-first commands. Each case below names the mode and the adaptations.

## Lab guides and training modules

Mode: mixed. Use descriptive text for background, objectives, topology inventories, and expected telemetry. Use procedural text for student steps. If maximum vocabulary control for non-native readers is required, use Strict mode on demand.

- Audience and verbs: use Practitioner by default for intermediate or advanced courses. Choose precise verification verbs by intent (`verify`, `confirm`, `check`, `determine`, `identify`, `locate`, `inspect`, `observe`). Never replace `confirm` with `verify`. Ban `verify whether` and `verify [anomalous indicator]`. Avoid adjacent "Verify ... Verify that ..." sentences and avoid ending over half of your steps with "Verify that ...". For introductory courses, use Learner with first-use definitions (10 words or fewer) outside procedure steps.
- Domain fidelity: preserve exact security compounds (`UDP payload`, `timestamp manipulation`, `world-readable`, `memory dump`, `wordlist`, `SSO/SAML`, MITRE ATT&CK `tactics` and `techniques`). Keep source first-mention expansions of core terms ("Portable Executable (PE)"). Gloss "closed-loop" on first use or replace it with plain phrasing. Keep protocol direction clear and use idiomatic security phrasing ("when logs rotate or timestamps are disputed").
- Host scoping and chronology: state the execution host once in the heading or subheading (`#### From analyst01`, `#### On web01`, `#### On dns01 (via container shell)`). Do not prefix every step in a same-host list with `On <host>,`. If a numbered list switches hosts mid-list, add a per-step prefix. Chronology beats host grouping: never place an operator-side `ssh` or `scp` command under a remote host's heading.
- Step structure: keep one logical action (command, constraint, and immediate check) in one step. Cap flat step lists around 6-7 items. Place optional alternatives or retries in three-space-indented sub-steps (`   - `) under their step, not in notes and not in sibling numbered steps. A note gives information only. Place wire indicators directly beneath the capture step that observes them. Never place commands for a second container or host inside another host's section.
- Labs that teach a skill: give full steps the first time and for each dangerous action. In later exercises, give the goal, the check of the result, and fewer steps. Each step that you write still follows the rules in this section.
- Interactive tools and concurrent captures: give explicit open and exit steps for interactive tools (`gdb`, `psql`, `sqlite3`). Never conflate distinct inspection flags that read different structures (`readelf -l` for program headers vs `readelf -d` for the dynamic section). For a concurrent capture (`tshark` or `tcpdump`) paired with traffic generation, state explicitly which commands run in a second terminal. State explicitly how to stop the capture in the first terminal.
- Concision and rhythm: avoid three or four consecutive sentences with the same opening subject ("You ..." or "They ..."). Combine adjacent sentences that repeat the same tool name. If a filename (`sample.bin`, `baseline.yar`) already identifies an object, drop redundant "from Step 1" back-references. Do not duplicate literal commands in prose directly above a fenced code block.
- Placeholders, order, and invariance: replace angle-bracket placeholders (`<user>@<host>`, `<config.yaml>`) in fenced shell blocks with `ALL_CAPS_WITH_UNDERSCORES` plus a one-line substitution note. Never invert pipeline order to front-load a constraint ("Do not read unfiltered logs. Run `journalctl --since` and filter with `grep`."). For a non-blocking safety flag, give a 4-8 word rationale ("Pass `-n` so `tcpdump` does not stall on DNS lookups."). If the same flag repeats in a section, give its rationale once on first use. Preserve `AND`/`OR` logic, slash-separated optional tools as `or` (`dig (or nslookup)`), and failure timing (`if the agent stops or restarts`). Preserve Event ID field hierarchy (`Event ID 4688, including its CommandLine field`). Keep the practitioner as the active subject. Attach relative clauses directly to the noun they modify and avoid pairing one verb across incompatible objects. Never split a conceptual or production note into a standalone imperative command. After splitting multi-tool sentences, verify pronoun antecedents and name explicit base origins (`https://app.example.com/`). Never narrow teardown scope. Use ASCII punctuation only: no Unicode dashes, curly quotes, or ellipsis character outside code and verbatim quotes. Use a colon in phase headings (`## Phase 1: Reconnaissance`) and ASCII hyphens (`5-10`) or "to" for ranges.
- Self-check: check for flush-left sub-bullets under numbered steps and repeated `On <host>,` prefixes. Confirm that operator `ssh` commands stay outside remote-host headings, interactive tools have open and exit steps, and concurrent captures name the second terminal. Search for angle-bracket placeholders (`<user>`) in shell fences.

## Error messages and CLI output

Mode: procedural. An error message is an instruction to a reader who is in the middle of a failure.

Pattern: state what happened (simple past), state the cause if known, then give the fix. Give the fix as a command only if the cause is known. If the cause is not known, say so and give the check to run.

> Before: Oops! Something went wrong while attempting to sign you in. Please ensure your code has been entered correctly and try again.
> After: The sign-in failed. The code was not correct, or it expired. Open your authenticator app. Type the new code, then sign in again.

## Runbooks and standard operating procedures

Mode: procedural. A SOC runbook is a maintenance manual, which is the text type that STE was written for.

- Every step is imperative, one instruction per step. A condition that the reader must test comes first.
- A warning comes before its step: command first, risk second.
- No sentence has more than 20 words, but a step can reach 25 words to keep a command, its constraint, and its check together.
- The lab guide rules above for host scoping, step structure, interactive tools, concurrent captures, placeholders, and the self-check also apply to a runbook.

## Incident reports and postmortems

Mode: descriptive. Write the timeline in the simple past. A timeline in present perfect ("we have identified") hides when things happened.

> Before: We have identified suspicious activity that may have impacted a user account.
> After: At 09:20 UTC, the attacker signed in to the account of one finance user from an unfamiliar IP address. The SOC disabled the account at 09:41 UTC.

State each item as confirmed, assessed, or unknown. For an assessed item, give the evidence and the likelihood: "Assessed, likely: the attacker read the mailbox. Evidence: 14 access events from the same address." A modal verb such as "may have impacted" is not an assessment, because it gives no evidence and no likelihood. In Strict mode, use the approved words: known, possible or very possible, and unknown, with "indication" for evidence.

## Commit messages and PR descriptions

Mode: imperative subject line, descriptive body. The convention already matches STE. Apply the word swaps and the 25-word limit to the body. Delete "this PR aims to".

## API changelogs and release notes

Mode: descriptive. One entry, one change, one sentence where possible. A "Breaking:" entry follows the warning pattern, command first: "Update each dashboard that reads `src_ip`. The field is now `source.ip`."

## Instructions for AI agents (prompts, AGENTS.md, skills)

Mode: procedural. A system prompt is a procedure for a reader that cannot ask questions.

- One instruction per sentence keeps each rule quotable and hard to half-follow.
- One word, one meaning: use one name for one operation. A reader cannot tell whether "check", "verify", and "validate" are three operations or one.
- For a condition that the model must test before the action, put the condition first: "If the scan fails, stop."
- Write "must" for a requirement. When a cheaper option competes, some models obey "should" less than "must". For a recommendation, write "We recommend X, because Y."

## Support macros and status-page updates

Mode: descriptive, 25-word limit. Many readers of these messages are non-native speakers.

> Before: We sincerely apologize for any inconvenience this may have caused.
> After: The sign-in service was down for 18 minutes. No account data changed. You can sign in now.

## Translation and localization prep

Mode: strict. STE was written so that non-native maintenance crews can read English manuals. The same rules prepare text for machine translation. One meaning per word and complete grammar (articles, "that") remove many ambiguities that a translator must otherwise guess at.

## UI copy and empty states

Mode: procedural, hard length limits. Buttons and labels are technical names and are exempt. `technical-formatting.md` says how a step names a label. Body copy follows the rules: "No alerts yet. Connect a log source to start."

## Where STE does not fit

Do not use STE for marketing pages, launch posts, blog posts, or brand writing. STE removes persuasion. Write those texts in your own voice, and use STE for the docs that they link to.
