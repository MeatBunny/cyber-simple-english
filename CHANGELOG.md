# Changelog

## Unreleased

- OpenCode: `src/hooks/opencode-plugin.mjs` now has one default export, `{ id, server, setup }`, in place of the named export `CyberSimpleEnglish`. The `server` entry is the file check for the current runtime. The `setup` entry is for the v2 plugin API (`@opencode-ai/plugin/v2`) and registers the skill from the clone. The v2 plugin API has no hook on a tool call, so the file check does not run there. The `plugin` and `instructions` entries of `opencode.json` do not change. Tested live with OpenCode 1.19.6 on the two runtimes.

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
