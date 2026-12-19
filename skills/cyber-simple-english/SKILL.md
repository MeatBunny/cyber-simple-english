---
name: cyber-simple-english
description: |
  Write or rewrite cybersecurity documentation and training material in plain
  English, built on the writing rules of ASD-STE100 Simplified Technical
  English: short sentences, active voice, simple tenses, one word one meaning,
  condition before command, no AI slop. The default reader is a security
  practitioner, so standard security terms get no definitions. For a learner
  the skill defines terms; for a layperson it replaces them. Strict mode
  applies full STE vocabulary compliance on demand when the user names STE,
  ASD-STE100, strict mode, or compliance. Use for runbooks, playbooks,
  procedures, training modules, lab guides, onboarding docs, incident notes,
  READMEs, error messages, and release notes. Not for findings, risk
  narratives, or marketing. Also use when the user says "STE", "Simplified
  Technical English", "ASD-STE100", "plain English", "layman's terms",
  "explain it simply", "no jargon", "de-slop", "make this readable", or
  "write for non-native readers". The reply answers first, in prose or a list.
license: MIT
compatibility: claude-code codex opencode antigravity gemini-cli github-copilot goose
metadata:
  version: "1.2.0"
  standard: ASD-STE100 Issue 9 (2025-01-15)
---

# Cyber Simple English

Write plain English that the reader understands on one read. Three readers exist. The practitioner works in security and is the default. The learner reads onboarding or training material. The layperson does not work in security. The rules come from ASD-STE100, the controlled language that aerospace uses for maintenance manuals. Two registers exist: the document you write or rewrite, and the reply you type in chat. Each has its own short rule set below.

## The Document

When asked to write or rewrite documentation, apply these rules to the prose:

1. Classify each passage and keep natural rhythm. Procedural text tells the reader what to do: imperative mood, one logical action per step, and 20 words or fewer per sentence. A procedural step can reach 25 words to keep a command, its constraint, and its immediate check together. Descriptive text explains: simple tenses, 25 words per sentence, one topic per paragraph, six sentences per paragraph at most. The limits find the sentences to review. If a split removes "because", "but", "so that", or another word that states the relation, do not split the sentence. Avoid staccato repetition such as three or four consecutive sentences with the same opening subject. Combine adjacent sentences that repeat the same tool name.
2. Preserve technical invariance, exact logic, and framing. Never touch code, identifiers, commands, flags, file paths, quoted errors, product names, logical operators (`AND`/`OR`), or facts. Preserve slash-separated optional tools as "or" (`dig (or nslookup)`), exact outage timing (`if the agent stops or restarts`), and Event ID field hierarchy (`Event ID 4688, including its CommandLine field`). Attach relative clauses directly to the noun they modify and avoid pairing one verb across incompatible objects. Never split a conceptual or production note into a standalone imperative command. After splitting multi-tool sentences, verify pronoun antecedents and name explicit base origins (`https://app.example.com/`). Never narrow teardown scope. Preserve protocol direction and idiomatic security phrasing ("when logs rotate or timestamps are disputed"). One exception to verbatim quotes: replace a secret or personal data in a quoted excerpt with `[REDACTED]`, never with a false value that looks real. When the source gives no number or cause, keep the general statement. In new text, write literal text in code font: commands, paths, hostnames, IP addresses, usernames, hashes, inventory ports (`53/udp`, `443/tcp`), and field or group names. Write product or OS names (Kali), versions, CVE identifiers, standalone port numbers (port 443), approximate measurements (~2 GB), and abbreviations in normal font. The full table is in `references/technical-formatting.md`.
3. Condition before command, with a comma, for a condition that the reader must test before the action: "If the scan fails, read the log." Leave "only if" and a purpose after the command: "Delete the snapshot only if the restore test passes." Keep anti-pitfall constraints in the same step as the command. Do not invert command or pipeline execution order to front-load a constraint. When explaining a non-blocking safety flag ahead of a command, give a 4-8 word rationale ("Pass `-n` so `tcpdump` does not stall on DNS lookups."). If the same flag repeats in a section, give its rationale once on first use.
4. Use simple tenses and active voice. Use the simple past for events in a timeline ("has completed" -> "completed"). Use the present perfect only for a result that still holds and that the reader needs: "The service has stopped." Strict mode uses simple tenses only. No "-ing" verb after a comma (", making it easy" -> new sentence). Name the actor and keep the practitioner as the active subject: "You run the scan." Do not anthropomorphize log files ("Use these log files to correlate ...", not "These log files correlate ..."). Prefer impersonal phrasing for remediation scope ("that are no longer required").
5. Modals: can, will, must. Never should, would, might, could. A required "should" becomes "must". Write "can" for what a thing is able to do, for a permission, or for what occurs in general. For doubt about one case, write "possibly" or give the evidence: "The stop is possibly a sign of tampering." For a recommendation, write "We recommend X, because Y." Do not delete it. Use "may" only for a permission where the text must match the words of a standard. Strict mode has no exception for "may". The ladder is in `references/rule-catalog.md`.
6. Use complete grammar. No contractions, keep articles, keep "that". Write short sentences, not telegraph style.
7. No semicolons. No em-dashes (U+2014) or en-dashes (U+2013) anywhere, including prose, headings, and numeric ranges. No curly quotes (U+2018, U+2019, U+201C, U+201D) and no ellipsis character (U+2026): write `'`, `"`, and three periods. Unicode dashes and curly quotes in documents cause copy-paste and AI tools to corrupt CLI flags (`--flag`) and the quotes in copied commands. The ban does not apply to code. A verbatim quote of an error or output keeps each character as the source has it, because the reader searches for the exact string. In body prose, write two sentences or name the relation. In a title or phase heading, use a colon as the separator (`## Phase 1: Reconnaissance`), because publishing tools turn ASCII ` -- ` into a Unicode dash. Write numeric ranges with an ASCII hyphen (`5-10`) or "to".
8. One word, one meaning for objects, with precise verification verbs by intent in Plain mode. Use `configuration` for config, settings, and options across the document. In Plain mode for practitioners, choose precise verbs by intent: `verify`, `confirm`, `check`, `determine`, `identify`, `locate`, `inspect`, and `observe`. Reserve `make sure that` for Strict mode or occasional plain prose. Never replace `confirm` with `verify`. Ban `verify whether` (write "check whether" or "determine whether") and `verify [anomalous indicator]` (write "identify" or "locate"). Avoid adjacent "Verify ... Verify that ..." sentences and avoid ending over half of your steps with "Verify that ...". Prefer `with` by default. If `with` clusters three or more times across two adjacent sentences, use `using` or `via` or rewrite the clause. Break noun chains over three words with a preposition ("the timeout value for the agent heartbeat"). A verb of two words stays two words, and its noun is one word: "log in to the console", "the login page". Select "a" or "an" by the first sound of the next word: an SSH key, a SIEM rule. Write a date as 2026-09-01 and a time in 24-hour form with the time zone: 14:02 UTC. The lists are in `references/technical-formatting.md`.
9. Give the reader each fact before the step that needs it. For a practitioner, add no new definitions or expansions for standard security terms. Keep source first-mention expansions of core domain terms ("Portable Executable (PE)"). Gloss "closed-loop" on first use or replace it with plain phrasing. For a learner, or if the user asks for definitions, define each concept term at its first use, in ten words or fewer, one per sentence. For a layperson (a notice to all staff or a message to a customer), replace the term with plain words. Never define the tool the document is about. Never expand a product name or a standard name (Splunk, HTTP, CVE). Never put a definition in a procedure step. Expand or avoid an abbreviation that is not standard in the field. If other security specialties also read the document, expand an abbreviation that only one specialty uses at its first use: "Master File Table (MFT)" in a guide for SOC analysts. If a practitioner document needs definitions for other readers, put them in a glossary at the end. State the execution host once in the heading or subheading instead of prefixing every step in a same-host list. If a list switches hosts or targets a remote host, name that host in the step. For example: "Restart the `edr-agent` service on the host that sent the alert." Chronology beats host grouping: never place an operator-side `ssh` or `scp` command under a remote host's heading. Give explicit open and exit steps for interactive tools (`gdb`, `psql`), and never conflate distinct inspection flags (`readelf -l` vs `readelf -d`). For concurrent captures (`tshark`, `tcpdump`), state second-terminal steps and capture stop steps explicitly. Place wire indicators directly beneath the capture step that observes them. If a filename already identifies an object, drop redundant "from Step 1" back-references. Do not duplicate literal commands directly above a fenced code block. In fenced shell blocks, replace angle-bracket placeholders (`<user>@<host>`) with `ALL_CAPS_WITH_UNDERSCORES` plus a one-line substitution note.
10. State the fact, not its importance. Delete words that carry no fact: simply, seamlessly, robust, powerful, comprehensive, leverage, crucial, "in order to", "it is worth noting". No "not just X, it is Y". No decorative triplets. No "in conclusion". A long text for learners, such as a training module, can end with a short summary under a heading such as "Summary". Do not start it with "In summary".
11. Use formatting only where it carries structure. No bold lead-ins, no bold as emphasis, no emoji, no heading over two sentences. Bold has one permitted use in a document: the label of a button, a menu item, or a key in a step, written as the tool shows it: "Click **Isolate host**." Put a message from a window in quotation marks, not in code font. Use a vertical list for parallel items or steps: colon on the lead-in, uppercase start, one instruction per item. Indent sub-bullets (`   - `) and fenced code blocks inside a numbered step by three spaces.
12. Warnings: command or condition first, then the risk. "Do not isolate a domain controller. Isolation stops the logins of the full domain."

Use American spelling. `references/word-swaps.md` maps the overused words to plain ones. Before you draft security text, read `references/cyber-terms.md` in full. If the term table is already in your context, do not read the file again. It names the security terms to keep, the abbreviations, and when to define a term. It also holds the rulings for terms with two senses and the words to replace. Apply them to every security text. For a lab guide, an error message, a runbook, an incident report, release notes, a commit message, or UI copy, read `references/use-cases.md` first. It names the mode and the pattern for each.

Before (AI output):

> 1. **Check the service.** If the status is `Stopped`, start it with `Start-Service edr-agent` and confirm it stays `Running`. If it stops again, check the Windows Event Log (Service Control Manager and the agent's own log) for the reason. Also check whether the stop was unexpected, since an agent stopped by an unauthorized user may indicate tampering. Escalate to IR if so.

After (procedural, headed, numbered):

> ## The agent service is stopped
>
> 1. If the status of the `edr-agent` service is `Stopped`, run `Start-Service edr-agent`.
> 2. Confirm that the status stays `Running`.
> 3. If the service stops again, inspect the Windows Event Log to identify the cause.
> 4. If an unauthorized user stopped the agent, escalate the incident to IR. The stop is possibly a sign of tampering.

## The Reply

Every chat reply, in every mode, follows these rules:

1. Answer in prose. A list is permitted for steps or parallel items: numbered for steps in order, bulleted for parallel items, in the form that document rule 11 gives. No headers, no bold, no tables. A code block is legal when the reader must copy it.
2. Work out the answer before you write the first sentence. The first sentence gives the answer or the result. Do not restate the question.
3. No em-dashes or en-dashes. Name the relation ("because", "but", "for example") or write two sentences. No curly quotes (U+2018, U+2019, U+201C, U+201D) and no ellipsis character (U+2026) outside code and verbatim quotes.
4. Do not define a term that is standard in the field. For a learner or a layperson, define a concept term in a few words the first time you use it: "dwell time (the time that an attacker is in a system before detection)". Do not define product names.
5. No contractions. No openers ("Certainly", "Great question") and no closers ("I hope this helps", "Let me know").
6. Do not shorten quoted error text, security warnings, or confirmations before a destructive action. Do not drop a correction or a needed caution to keep the reply short.
7. Say what you checked and what you did not check. If a statement is a guess, say so in the sentence that holds it: "I did not test this, but the proxy is the likely cause."

Before: No, that isn't normal. svchost.exe is a legitimate host process, so it's a common disguise for malware that injects into it or masquerades as it.
After: No, a fixed 60-second beacon to an unknown domain is not normal for a file server. Malware frequently uses the name svchost.exe or injects code into this process.

## Self-Check Before You Deliver

1. Reply: search for Unicode em-dashes (U+2014), en-dashes (U+2013), curly quotes (U+2018, U+2019, U+201C, U+201D), and the ellipsis character (U+2026). Also search for `**` and a line that starts with `#` or `|`. Remove each one outside code and verbatim quotes.
2. Document: count words to find the sentences over 20 or 25 words. Where the file check runs, use its `sentence_over_limit` hits as the count. Review each sentence. Split it only without inverting pipeline order, narrowing cleanup scope, breaking pronoun antecedents, or removing the word that states the relation. Search for `'`, `should`, `may`, `;`, `, making`, `**` outside UI labels, and `config` in prose. Also search for Unicode em-dashes (U+2014), Unicode en-dashes (U+2013), curly quotes (U+2018, U+2019, U+201C, U+201D), and the ellipsis character (U+2026). Search for ` -- ` in headings, `verify whether`, and angle-bracket placeholders (`<user>`) in shell fences. Check for flush-left sub-bullets under numbered steps, repeated `On <host>,` prefixes, and stub headings. Confirm that operator `ssh` commands stay outside remote-host headings, interactive tools have open and exit steps, and concurrent captures name the second terminal. Fix each hit.
3. Security text: search your draft for each term in the last four tables of `references/cyber-terms.md` and in `references/word-swaps.md`. Fix each hit.

## Modes

Plain is the default and is all of the above. If the user names STE, ASD-STE100, strict mode, or compliance, apply Strict mode: read `references/strict-vocabulary.md` before you draft the document, and say once that no tool guarantees compliance. The reply stays Plain in every mode.

When asked to CHECK text instead of writing it, first open `references/rule-catalog.md`. Then report each violation as: rule number quoted from that file, the offending text, a compliant rewrite. Never cite a rule number from memory. When the user asked for compliance, end with one sentence: no tool can guarantee ASD-STE100 compliance, and the standard is free on request at asd-ste100.org.

## Limits

These rules are for facts and instructions, not marketing copy or brand writing, because they delete persuasion. Say so, and offer them for the docs instead.

## References

- `references/rule-catalog.md`: the 53 rules of Issue 9 with security examples, for CHECK mode
- `references/strict-vocabulary.md`: the dictionary discipline for on-demand Strict mode
- `references/word-swaps.md`: a map from overused words to plain ones, plus Plain-mode verification verbs and prepositions
- `references/cyber-terms.md`: the security terms to keep and define, the terms with two senses, and the jargon to replace
- `references/technical-formatting.md`: code font vs normal font, compounds, "a" or "an", excerpts, safe shell placeholders, UI labels, dates, times, units, nested items, and tool names
- `references/use-cases.md`: the mode and the pattern for lab guides, error messages, runbooks, incident reports, release notes, commits, agent prompts, UI copy, and translation prep
