# Rule catalog: ASD-STE100 Issue 9 for security text

Read this file for CHECK mode, for Strict mode, or when a rule number is in question. The core skill in `SKILL.md` names the rules that move output the most. This file holds the whole catalog.

53 rules in 9 sections, paraphrased from ASD-STE100 Issue 9 with security examples. Rules marked (S) are Strict mode only (see `references/strict-vocabulary.md`). The official wording is in the free standard at asd-ste100.org.

### Section 1: Words (Rules 1.1-1.14)

| Rule | Instruction |
|---|---|
| 1.1-1.4, 1.6 (S) | Use only approved words, as their listed part of speech, meaning, and form. |
| 1.5 | You can use domain words as technical nouns ("hash", "payload", "endpoint"). |
| 1.7 | Do not use technical nouns as verbs. |
| 1.8 | Use the technical nouns of your project or industry. |
| 1.9 | When you pick a technical noun, pick a short and clear one. |
| 1.10 | No regional, slang, or jargon words as technical nouns. |
| 1.11 | One item, one name. Do not call it "config" here and "settings" there. |
| 1.12 | You can use domain verbs as technical verbs ("isolate", "quarantine", "patch"). The standard names computer verbs as legal: click, type, copy, paste, delete, save, install, download, update, and more. When a common verb does the same job, prefer it: "find" instead of "detect". |
| 1.13 | Do not use technical verbs as nouns. |
| 1.14 | Use American English spelling. |

In Plain mode, rules 1.5, 1.8, and 1.12 make your domain vocabulary legal.

Cybersecurity terms (a table of this project, not of the standard): `references/cyber-terms.md` names the security terms that these rules make legal. It permits eight words as a noun and as a verb, as an exception to rules 1.7 and 1.13.

Before: You can sinkhole the domain, then do an isolate of the host.
After: Redirect the domain to the sinkhole. Then isolate the host.

### Section 2: Multi-word nouns (Rules 2.1-2.2)

| Rule | Instruction |
|---|---|
| 2.1 | Write multi-word nouns of three words or fewer. |
| 2.2 | When a technical noun needs more than three words, write it in full once, then give a short form or hyphenate the units. |

Break long noun chains with prepositions (of, on, in, for):

Before: the EDR agent heartbeat timeout value
After: the timeout value for the heartbeat of the EDR agent

### Section 3: Verbs (Rules 3.1-3.7)

| Rule | Instruction |
|---|---|
| 3.1 (S) | Use only the verb forms that the dictionary gives. |
| 3.2 | Use only: infinitive, imperative, simple present, simple past, simple future, past participle as adjective. |
| 3.3 | Use the past participle only as an adjective ("the quarantined file"). |
| 3.4 | No auxiliary verbs for complex constructions. No present perfect, no "is to be installed". |
| 3.5 | Use an "-ing" form only as a technical noun or inside one ("logging", "the mounting bracket"), never as a verb. |
| 3.6 | Active voice. In descriptive text, passive is legal only when the agent is unknown. To repair an agentless passive, use "you" (the reader) or "we" (your company): "Agents are not installed on the lab hosts" -> "We do not install agents on the lab hosts." |
| 3.7 | Describe an action with a verb, not a noun ("compress the file", not "perform compression of the file"). |

Tenses in Plain mode (an editorial rule of this project): the present perfect is permitted for a result that still holds and that the reader needs: "The service has stopped." A timeline stays in the simple past. Rules 3.2 and 3.4 apply in full in Strict mode.

Approved modals: can, will, must. Banned: should, would, may, might, could. In Plain mode, "may" is permitted for a permission where the text must match the words of a standard. The modal ladder at the end of this file gives the replacement for each banned modal.

Active subject and remediation scope (editorial rules of this project): keep the practitioner as the active subject. Do not anthropomorphize log files ("Use these log files to correlate ...", not "These log files correlate ..."). For remediation and hardening scope, prefer impersonal phrasing ("that are no longer required" instead of "that you no longer need").

### Section 4: Sentences (Rules 4.1-4.5)

| Rule | Instruction |
|---|---|
| 4.1 | Write short and clear sentences. |
| 4.2 | Do not omit words or use contractions to shorten sentences. Keep articles, keep "that". |
| 4.3 | Use a vertical list for complex text: colon on the lead-in, uppercase start, a period only on full-sentence items, no mixed instructions and facts. Keep procedural lists flat, or indent sub-bullets (`   - `, three spaces) beneath a numbered step. |
| 4.4 | Use connecting words between sentences on related topics ("Then", "As a result"). |
| 4.5 | Put an article (the, a, an) or a demonstrative adjective (this, these) before nouns where applicable. Exception: no article before a noun when an identifier follows it: "Isolate host FIN-LT-0231". |

Rule 4.2 is the anti-terseness rule. Plain English is short sentences with complete grammar, not telegraph style:

Wrong shortening: Ensure file exists before running.
Plain: Confirm that the file exists before you run the command. (Strict STE: Make sure that the file exists before you run the command.)

Sentence rhythm, technical precision, and grammar guards (editorial rules of this project):

- Sentence rhythm: keep sentences short without staccato repetition. Avoid three or four consecutive sentences with the same opening subject ("You ..." or "They ..."). Combine adjacent sentences that repeat the same tool name.
- Optional tool lists: preserve slash-separated optional tools as "or" (`dig (or nslookup)`). Never convert optional alternatives into mandatory "and".
- Failure and outage timing clauses: preserve exact failure conditions (`if the agent stops or restarts`, not `even after the agent restarts`).
- Event ID and property hierarchy: do not coordinate an event field as a sibling of an Event ID (`Event ID 4688, including its CommandLine field`, not `Event ID 4688 and CommandLine`).
- Relative-clause attachment: attach a relative clause directly to the noun it modifies ("Inspect the TLS certificate that expires tomorrow on port 443").
- No verb zeugma: do not pair one verb across incompatible objects. Write "Run `curl` and `ssh`, then send a UDP probe", not "Run `curl`, `ssh`, and a UDP probe".

### Section 5: Procedural writing (Rules 5.1-5.5)

| Rule | Instruction |
|---|---|
| 5.1 | Maximum 20 words per sentence. Warnings and cautions included. |
| 5.2 | One instruction per sentence, unless two actions happen at the same time. A step can add one sentence for an immediate result or limit. |
| 5.3 | Write instructions in the imperative: "Isolate the host." |
| 5.4 | When the reader must know about a condition first, put it before the command, divided by a comma: "If the scan fails, read the log." |
| 5.5 | Notes give information, never instructions or limits. A limit belongs with its action. Notes test: the procedure must still work for a reader who deletes all notes. |

Before: You'll want to grab the API token from the EDR console before configuring the collector, which you can do under Settings.
After: Get the API token from the EDR console, under Settings. Then configure the collector with this token.

Procedural length note: Rule 5.1 sets a 20-word limit (enforced in Strict mode). In Plain mode, a step can reach 25 words to keep a command, its constraint, and its immediate check together.

Procedural framing, host scoping, and lab ergonomics (editorial rules of this project):

- Conceptual and production framing: never split a conceptual or production note into a standalone imperative command. Keep the colon and explicit framing ("Document the production control: route client web traffic through the proxy.", never ". Route client web traffic ...").
- Trailing conditions: leave "only if" and a purpose after the command ("Delete the snapshot only if the restore test passes.").
- Pipeline order and safety-flag rationales: never invert command or pipeline order to front-load a constraint. Write "Do not read unfiltered logs. Run `journalctl --since` and filter with `grep`" (not "Filter with `grep`, then run `journalctl`"). For a non-blocking safety flag ahead of a command, give a 4-8 word rationale ("Pass `-n` so `tcpdump` does not stall on DNS lookups."). If the same flag repeats in a section, give its rationale once on first use.
- Interactive tools and distinct inspection flags: give explicit open and exit steps for interactive tools (`gdb`, `psql`, `sqlite3`). Start the tool, run subcommands at its prompt, and exit cleanly. Never conflate distinct inspection flags that read different structures (`readelf -l` for program headers vs `readelf -d` for the dynamic section).
- Concurrent capture terminals: for a concurrent capture (`tshark` or `tcpdump`) paired with traffic generation, state explicitly which commands run in a second terminal. State explicitly how to stop the capture in the first terminal.
- Cleanup and command scope: never narrow command scope as you tighten sentences. If the source states that two teardown commands remove artifacts, keep both.
- Host scoping and chronology: state the execution host once in the heading or subheading (`#### From analyst01`, `#### On web01`, `#### On dns01 (via container shell)`). Do not prefix every step in a same-host list with `On <host>,`. If a numbered list switches hosts mid-list, add a per-step host prefix. Chronology beats host grouping: never place an operator-side `ssh` or `scp` command under a remote host's heading just to group by host.
- Indicator placement and host containment: place wire indicators directly beneath the capture step that observes them. Never place commands for a second container or host inside another host's section.
- Indentation and safe shell placeholders: indent sub-bullets (`   - `) and fenced code blocks inside a numbered step by three spaces. In fenced shell blocks, replace angle-bracket placeholders (`<user>@<host>`, `<config.yaml>`) with `ALL_CAPS_WITH_UNDERSCORES` (`USERNAME@TARGET_HOST`, `CONFIG_FILE`) plus a one-line substitution note. Never fence incomplete fragments or invent flags.
- Back-references and code-block concision: if a filename or artifact name (`sample.bin`, `baseline.yar`) already identifies an object, drop redundant "from Step 1" back-references. Never duplicate literal commands in prose directly above a fenced block that already displays them.

### Section 6: Descriptive writing (Rules 6.1-6.6)

| Rule | Instruction |
|---|---|
| 6.1 | Give information gradually: one new fact per sentence. |
| 6.2 | Use key words and phrases to give the text a logical structure. |
| 6.3 | Maximum 25 words per sentence. |
| 6.4 | Group related information in paragraphs. |
| 6.5 | One topic per paragraph. |
| 6.6 | Maximum six sentences per paragraph. |

### Section 7: Safety instructions (Rules 7.1-7.3)

| Rule | Instruction |
|---|---|
| 7.1 | Use a word that shows the risk level ("WARNING" = injury, "CAUTION" = damage). If the two risks occur together, use "WARNING". |
| 7.2 | Start with a clear command or condition. |
| 7.3 | Then give the risk or the possible result. |

Put the instruction before the explanation. Use the same pattern for destructive CLI flags and migrations that you cannot undo.

Before: Note that evidence loss may occur in some circumstances if the host happens to be rebooted before the memory image is taken.
After: CAUTION: Do not restart the host before you collect the memory image. A restart deletes the evidence in memory.

### Section 8: Punctuation and word count (Rules 8.1-8.7)

| Rule | Instruction |
|---|---|
| 8.1 | All standard punctuation is legal except the semicolon. Write two sentences instead. |
| 8.2 | Use hyphens to connect words that act as one unit. |
| 8.3 | Parentheses are legal for references, item numbers, abbreviations, plural forms, explanations, alternatives. |
| 8.4 | In a vertical list, the lead-in colon ends a sentence for word count. Each item after the colon counts as a new sentence and gets its own 20/25-word budget. |
| 8.5-8.7 | Count as one word each: text in parentheses, a hyphenated word, numbers, numbers with units, abbreviations, identifiers, quoted text, titles, labels, proper nouns. |

Rule 8.6 matters for technical text: `iocscan run --config iocscan.yaml` in backticks counts as one word.

Dashes, quotes, and the ellipsis (a rule of this skill, not of the standard): outside code, Unicode em-dashes (U+2014), Unicode en-dashes (U+2013), curly quotes (U+2018, U+2019, U+201C, U+201D), and the ellipsis character (U+2026) are banned everywhere. The ban includes prose, headings, and ranges. Reason: these characters cause copy-paste and AI workflows to corrupt CLI flags (`--flag` turned into an em-dash followed by `flag`). They also break the quotes in copied commands. A verbatim quote of an error or output keeps its characters. In body prose, do not splice two statements with any dash. Name the relation ("because", "but", "for example") or write two sentences. In a title or phase heading, use a colon as the separator (`## Phase 1: Reconnaissance`). Publishing tools turn ASCII ` -- ` into a Unicode dash. Write numeric ranges with an ASCII hyphen (`5-10`) or "to" (`5 to 10`). A list marker (`- `) and a CLI flag (`--force`) are not punctuation dashes.

### Section 9: Writing practices (Rules 9.1-9.4, GR-1 to GR-8)

| Rule | Instruction |
|---|---|
| 9.1 | When a word-for-word replacement does not work, restructure the sentence. |
| 9.2 (S) | Use each approved word correctly: approved meaning, approved part of speech. |
| 9.3 | Prefer the one-word verb over the phrasal verb ("decrease", not "go down"; "install", not "set up"). Strict mode: the phrasal verb is a violation. |
| 9.4 | Keep one consistent style and terminology through the whole document. |

General recommendations: keep "that" (GR-1) and put the primary verb first before "with" (GR-2: "Fetch the URL with curl"). If `with` clusters three or more times across two adjacent sentences in Plain mode, use `using` or `via` or rewrite the clause. Keep pronoun referents clear (GR-3): after splitting multi-tool sentences, name explicit base origins (`https://app.example.com/`) instead of vague pointers to endpoint paths (`/api/status`). Use "this + noun" (GR-4) and inclusive language (GR-7). GR-6: "e.g." -> "for example", "i.e." -> "that is", delete "etc." and name the items.

### The modal ladder

| You wrote | Write instead |
|---|---|
| should (requirement) | must |
| should (recommendation) | "We recommend X, because Y." Do not delete the recommendation. |
| should (inverted conditional: "should a failure occur") | if: "If a failure occurs" |
| may / might / could (ability, or what occurs in general) | can |
| may / might / could (doubt about one case) | "possibly", or give the evidence: "The stop is possibly a sign of tampering." |
| may (permission) | can. In Plain mode, keep "may" where the text must match the words of a standard. |
| would (hypothetical) | can, or restructure: "If X occurs, Y occurs." |

The STE dictionary approves "possibly" and "recommend", so Strict mode uses this ladder too, with no exception for "may".

## Signs of AI Writing

AI text drifts in known directions (Wikipedia "Signs of AI writing"). The rules above remove some already. Guard against the rest by direction, in documents and replies alike:

- Inflated significance: no "vital", "crucial", "a testament". State the fact.
- Negative parallelism: no "not just X, it is Y".
- Rule of three: no decorative triplets.
- Vague attribution: no "studies show". Name the source, or drop the claim.
- False ranges: no "ranging from X to Y" without real limits.
- Restating summaries: no "in conclusion" paragraphs. A long text for learners can end with a short summary of the key points.
- Editorializing asides: no "it is important to note".
- Collaborative leftovers: no "I hope this helps", no "Let me know".
- Formatting habits: no bold as decoration, no bold lead-ins, no emoji as structure, no heading for two sentences.

For the specific overused words, `references/word-swaps.md` maps each one to a plain replacement. If a word carries no fact, delete it instead.

## Word Choice

One word, one meaning, one part of speech, for the whole document (Rules 1.11, 9.4).

- The settings file is `configuration`, never config, settings, or options in the same document.
- Verification and inspection verbs (Plain mode): choose precise verbs by intent (`verify`, `confirm`, `check`, `determine`, `identify`, `locate`, `inspect`, `observe`). Never replace `confirm` with `verify`. Ban `verify whether` and `verify [anomalous indicator]`. Avoid adjacent "Verify ... Verify that ..." sentences and avoid ending over half of your steps with "Verify that ...". In Strict mode, route verification verbs with `references/strict-vocabulary.md`.
- Preposition choice (Plain mode): prefer `with` by default. If `with` clusters three or more times across two adjacent sentences, use `using` or `via` or rewrite the clause.
- Impersonal remediation scope: prefer impersonal phrasing ("that are no longer required" instead of "that you no longer need").
- Plain glosses: gloss "closed-loop" on first use or replace it ("re-test from the analyst host to confirm that the block works").
- Common swaps: however (but), therefore (as a result), since (because), perform (do), avoid (prevent), repeat (do again), acceptable (permitted), now (delete it).

