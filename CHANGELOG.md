# Changelog

## Unreleased

Changes from a review of the size and the scope of the skill text.

- `SKILL.md`: the file no longer holds a copy of the last four tables of `references/cyber-terms.md`. The term table has one source, and the agent reads it before it drafts security text. `evals/check_numbers.py` no longer checks for the copy.
- Rules for one case: `SKILL.md` and the rule block keep the general rules. The rules that name one tool, one flag, or one document type are now only in the reference files. Examples are the rules for interactive tools, concurrent captures, host headings, flag rationales, shell placeholders, and `with` clusters. `references/use-cases.md` holds the rules for lab guides and runbooks, with a self-check. `references/technical-formatting.md` holds the format rules, and `references/word-swaps.md` holds the rules for verification verbs and prepositions. `SKILL.md` names the file to read for each document type.
- Scope: the rule block and `SKILL.md` say that the rules are for cybersecurity documentation and training material, and for the chat replies in that work. The rules do not apply to other work unless the user asks for this style. The reply rules no longer cover every chat reply. A format that the user asks for, such as a table or headers, wins over the reply format rule.
- Strict mode: the words "strict mode" or "compliance" alone no longer select Strict mode. The user names STE or ASD-STE100, or asks for the strict mode or the compliance check of this skill.
- `SKILL.md` description: each trigger is for text about security, and the sentence about the reply is gone. The description has 948 characters.
- Modal verbs: the rule block agrees with `SKILL.md`. "May" is only for a permission where the text must match the words of a standard, and Strict mode does not use it. `evals/check_numbers.py` compares the modal rule in the two files.
- Session start in Claude Code and Codex: the hook no longer sends the rule block into each session of each project. It sends a short text of 400 to 500 characters. The text says that the skill is installed and that its rules are for cybersecurity documentation and training material. It also says that the agent loads the skill before it writes, rewrites, or checks security text. The rules arrive with the skill. The hook no longer reads `prompts/system-prompt.md`, and it has no fallback rule set.
- Checks in Claude Code: the file check and the reply check are off until the skill loads in the session. Before, they ran in every session of every project. At a skill load, the hook makes an empty file for the session in the plugin data directory, and the checks look for that file. If you resume the session, the file stays. Set `CYBER_SIMPLE_ENGLISH_CHECKS=on` to run the checks in every session, or `off` to stop them. Before, the reply check had no off switch. The OpenCode plugin still checks each Markdown file after a write or an edit.
- File check in Claude Code: after an `Edit` or a `MultiEdit`, the report covers only the lines that the edit changed. Before, a one-line edit got a report on the whole file. After a `Write`, the report still covers the whole file. If the file does not hold the new text, for example because another hook changed the file, the report also covers the whole file. The last line of the report no longer tells the agent to fix the file. It says that the listed text does not follow the rules. It also says that the agent corrects the findings only in the text that the agent wrote. The OpenCode plugin gets no new text from OpenCode, so its report covers the whole file after an edit too.
- Reply check: the check counts each Markdown table in a reply, outside code. Before, the message of the Claude Code reply check named tables, but the code did not find them. `evals/ste_lint.py --type reply` reports the count as `tables`, and the reply gate adds it to `visible_total`.
- Codex: `.codex-plugin/hooks.json` no longer sets `additionalContextLimit` to 0. The short text is far below the default limit of about 2,500 tokens. The hook definition changed, so Codex skips the hook until you review and trust it again.

## 1.2.0, 2026-12-14

Changes from a review of the published evidence on the rules, and two decisions of the maintainer: lists in replies and ASCII punctuation.

- OpenCode: the project supports OpenCode 2 only. OpenCode 1 is no longer supported. The plugin uses the plugin API of OpenCode 2. It moves to the directory `src/opencode`, because OpenCode 2 skips a plugin path that names a single file. Add the absolute path of that directory to the `plugins` array of `opencode.json`. After a `write` or an `edit` of a Markdown file, the plugin adds the findings of the file check to the tool result. The plugin no longer registers the skill. Install the skill with the skills CLI. The `instructions` entry does not change. The plugin is tested in a live OpenCode 2.5.1 session.
- Replies: a reply can use a list for steps or parallel items. Headers, bold, and tables stay banned. The reply check reports list items as information and no longer counts them as problems.
- Replies: a reply says what the agent checked and what it did not check, and it marks a guess in the sentence that holds it. The agent works out the answer before the first sentence. It does not drop a correction or a needed caution to keep the reply short.
- Lists in documents: a vertical list is for parallel items or steps, with no minimum number of items.
- ASCII punctuation: curly quotes (U+2018, U+2019, U+201C, U+201D) and the ellipsis character (U+2026) join the ban on Unicode dashes, in documents and replies, outside code. A verbatim quote of an error or output keeps its characters. `evals/ste_lint.py` counts these characters as `non_ascii_punct`, and the reply check reports them.
- Heading separator: a colon replaces ASCII `--` (`## Phase 1: Reconnaissance`), because publishing tools turn ` -- ` into a Unicode dash. The linter flags ` -- ` in a heading.
- Modal verbs in Plain mode: "can" is for ability, for a permission, and for what occurs in general. Doubt about one case takes "possibly" or the evidence. A recommendation takes "We recommend X, because Y." "May" stays only for a permission where the text must match the words of a standard. Strict mode keeps can, will, and must.
- Tenses in Plain mode: the present perfect is permitted for a result that still holds and that the reader needs ("The service has stopped."). A timeline stays in the simple past. Strict mode keeps simple tenses only. The linter counts the perfect tenses only with `--strict` or `CYBER_SIMPLE_ENGLISH_STRICT=1`.
- Sentence limits: the limits find the sentences to review. A split must keep the word that states the relation ("because", "but", "so that"). Where the file check runs, its count replaces the agent's own count.
- Incident reports: `references/use-cases.md` states each item as confirmed, assessed, or unknown. An assessed item gives the evidence and the likelihood.
- Conditions: a condition that the reader must test before the action comes first. "Only if" and a purpose follow the command. The linter no longer flags "only if" and "only when".
- Abbreviations: if other security specialties also read a document, an abbreviation that only one specialty uses gets its full term at the first use. A practitioner document that needs definitions for other readers puts them in a glossary at the end.
- Lab guides: a lab that teaches a skill gives full steps the first time and for each dangerous action, and fewer steps in later exercises. Optional alternatives and retries go in sub-steps, not in notes.
- Error messages: the fix is a command only if the cause is known. If the cause is not known, the message says so and gives the check to run.
- Summaries: a long text for learners can end with a short summary.
- Prompts for AI agents: `references/use-cases.md` drops three claims about models that no published test supports in general. The claims were that models read "should" as optional, drop a trailing condition, and read a prompt better with one word for one meaning.
- Rewrite check: `python3 evals/ste_lint.py --compare BEFORE AFTER` lists the code, numbers, URLs, quoted strings, and command flags that a rewrite lost or added. In Claude Code, the file check now also runs on MultiEdit. After an Edit or a MultiEdit, it names each of these items that the edit removed.
- Term table: the term table no longer loads in every session. Claude Code adds it when the skill loads, Antigravity reads the rule only for security text, and the OpenCode instructions load only the rule block.
- `SKILL.md`: the description is shorter and fits the limit of 1024 characters in the Agent Skills specification.
- Documentation: the README is a short start page. New guides cover installation for the seven integrations (docs/agent-integrations.md), writing examples (docs/writing.md), linting (docs/linting.md), troubleshooting (docs/troubleshooting.md), how the rules load (docs/architecture.md), and evaluation (evals/README.md). CONTRIBUTING.md lists the copies to change together and the release steps. The README "Scope" section agrees with the new rules for assessments. The two Strict switches, in docs/agent-integrations.md and docs/linting.md, name the perfect-tense count.

## 1.1.0, 2026-12-04

Refinements to Plain practitioner mode, lab-guide writing rules, cybersecurity terminology, and deterministic linting:

- Plain-mode verification verbs: practitioners choose precise verbs by intent (`verify`, `confirm`, `check`, `determine`, `identify`, `locate`, `inspect`, `observe`). Strict mode keeps `make sure that` (`--strict` in `evals/ste_lint.py` and `CYBER_SIMPLE_ENGLISH_STRICT=1` in `src/hooks/lint_hook.py`). Both modes ban `verify whether`.
- Zero Unicode dashes: Unicode em-dashes (U+2014) and en-dashes (U+2013) are banned across prose, headings, and numeric ranges to prevent CLI flag corruption (`--flag`). Use ASCII `--` in titles or phase headings where a separator is needed. Use ASCII hyphens or "to" for numeric ranges, and write two sentences or name the relation in prose.
- Safe shell placeholders: angle-bracket placeholders (`<user>@<host>`) are replaced with `ALL_CAPS_WITH_UNDERSCORES` plus a one-line substitution note to prevent shell redirection errors. `evals/ste_lint.py` now flags `<placeholder>` tokens inside fenced POSIX shell and PowerShell blocks.
- Lab-guide and technical-invariance rules: `references/use-cases.md` adds a lab-guide section, and `SKILL.md` and `references/rule-catalog.md` add guards for sentence rhythm and logic preservation. New rules cover pipeline execution order, first-use-only safety-flag rationales, host scoping without per-step prefix bloat, and chronology over host grouping. They also cover explicit open and exit steps for interactive tools (`gdb`, `psql`) and distinct inspection flags (`readelf -l` vs `readelf -d`). Concurrent capture rules add second-terminal cues (`tshark`, `tcpdump`) and three-space nested sub-bullet indentation.
- Terminology and formatting updates: `references/cyber-terms.md` and `references/technical-formatting.md` preserve source first-mention expansions (`Portable Executable (PE)`) and MITRE ATT&CK taxonomy nouns. They also keep practitioner compounds (`UDP payload`, `TCP payload`, `timestamp manipulation`, `wordlist`, `SSO/SAML`) and `<port>/<proto>` notation. Plain mode adds `alert on`, `hunt for`, and explicit protocol direction.

## 1.0.0, 2026-11-15

The first version of Cyber Simple English. It started from [SimpleEnglish](https://github.com/AminBlg/SimpleEnglish) 2.1.1 by AminBlg (commit a6fcb4f), and the version number restarts at 1.0.0. The history before this version is in the [SimpleEnglish changelog](https://github.com/AminBlg/SimpleEnglish/blob/main/CHANGELOG.md).

Changes from SimpleEnglish 2.1.1:

- Scope: the skill is for cybersecurity documentation and training material. It is for instructional writing and not for evaluative or persuasive writing.
- Names: each `simple-english` identifier is now `cyber-simple-english`. An install of the SimpleEnglish plugin is a different plugin.
- Term table: `references/cyber-terms.md` is new. It holds the security terms to keep, the standard abbreviations, the rulings for terms with two senses, and the terms, idioms, and marketing words to replace. `SKILL.md` carries a checked copy of its last four tables.
- Readers: the skill names three readers. The practitioner is the default and gets no definitions. The learner gets a definition at the first use of each term. The layperson gets plain words.
- Formatting: `references/technical-formatting.md` is new. It gives the rules for code font, compounds, secrets and placeholders, dates, numbers, and labels on the screen. Bold is permitted in a document for the label of a button, a menu item, or a key.
- Examples: each worked example is now a cybersecurity example.
- Checks: the file check names each term that the term table says to replace. `ste_dict_lint.py` reports these terms as a `cyber` count.
- Agents: OpenCode and Google Antigravity support is new. The project is tested live with Claude Code 2.1.325, Codex 0.169.0, OpenCode 1.19.5, Antigravity `agy` 1.5.9, Gemini CLI 0.68.0, GitHub Copilot CLI 1.0.112, and Goose 1.59.0.
- Removed: the SimpleEnglish benchmark tables and result files. This project has no benchmark run of its own.
- Documentation: one README replaces the SimpleEnglish documents.
