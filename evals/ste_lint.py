#!/usr/bin/env python3
"""Deterministic ASD-STE100 violation counter for benchmark runs.

Counts mechanical violations that a regex can catch: sentence length,
contractions, banned modals, "-ing" clauses, semicolons,
Unicode em/en-dashes (including in headings and numeric ranges), spaced
prose dashes and a spaced ASCII -- in a heading, curly quotes and the
ellipsis character, Latin abbreviations, slop words, trailing conditions,
"verify whether", angle-bracket placeholders in fenced shell code blocks,
and synonym rotation. --strict adds the Strict STE checks: rotation of the
verification verbs and the perfect tenses, which Plain mode permits for a
result that still holds.

Known ceiling: this is a regex pass, not a grammar parser. It undercounts
(no passive-voice detection, no part-of-speech checks) and it can miscount
sentence bounds in unusual markdown. Numbers from this tool are comparable
between two texts run through the same version; they are not a compliance
verdict. No tool can guarantee STE compliance.

--compare lists the protected items that a rewrite lost or added: inline
code, lines of fenced code, numbers (with versions, IP addresses and ports),
URLs, quoted strings, and command flags in prose. It compares sets, so it
does not see a change in how often an item occurs. It exits 1 on a difference.

--type reply runs the reply check. --gate exits 1 when the count is not zero.

Usage:
  python3 ste_lint.py --type procedural file.md
  python3 ste_lint.py --type descriptive --strict file.md
  cat text.md | python3 ste_lint.py --type descriptive -
  python3 ste_lint.py --type reply --gate reply.md
  python3 ste_lint.py --compare before.md after.md
  python3 ste_lint.py --self-test
"""
import json
import pathlib
import re
import sys
from collections import Counter

BANNED_MODALS = re.compile(r"\b(should|would|may|might|could)\b", re.I)
PERFECT = re.compile(r"\b(has|have|had)\s+been\b|\b(has|have)\s+\w+ed\b", re.I)
CONTRACTION = re.compile(r"\b\w+(n't|'ll|'re|'ve|'d)\b|\bit's\b|\byou're\b", re.I)
ING_CLAUSE = re.compile(r",\s*(mak|allow|enabl|ensur|highlight|creat|provid|offer|help|reduc|improv|lead|caus|result)ing\b", re.I)
LATIN = re.compile(r"\b(e\.g\.|i\.e\.|etc\.?)(?=[\s,)]|$)", re.I)
SLOP_CORE = re.compile(
    r"\b(simply|seamlessly|effortlessly|robust|leverag\w*|utiliz\w*|"
    r"comprehensive|powerful|blazingly|streamlin\w*|facilitat\w*|"
    r"performant|plethora|myriad|delve|crucial|pivotal)\b", re.I)
SLOP_TSV = pathlib.Path(__file__).resolve().parent / "slop.tsv"


def slop_pattern():
    """Union of the measured core list and evals/slop.tsv (term, count, swap).

    The TSV is a 69-term LLM-tell lexicon from the SimpleEnglish project. Column 2
    is the number of published ban lists that name the term, as SimpleEnglish
    counted them. Falls back to the core list when the file is absent.
    """
    terms = []
    if SLOP_TSV.exists():
        for line in SLOP_TSV.read_text(encoding="utf-8").splitlines():
            term = line.split("\t")[0].strip().lower()
            if term:
                terms.append(re.escape(term).replace(r"\ ", r"\s+") + r"\w*")
    if not terms:
        return SLOP_CORE
    return re.compile(SLOP_CORE.pattern[:-len(r")\b")] + "|" + "|".join(terms) + r")\b", re.I)


SLOP = slop_pattern()
# Linear scan; trailing_condition() checks ">= 4 chars before the match"
# instead of the old prefix pattern, whose backtracking was quadratic on long
# sentences (a punctuation-free 8,000-word input took ~7s; now sub-millisecond).
# "Only if" and "only when" follow the command by design, so they do not match.
TRAILING_COND = re.compile(r"(?<!\bonly)\s(if|when)\s", re.I)
UNICODE_DASH = re.compile(r"\u2014|\u2013")
NON_ASCII_PUNCT = re.compile(r"[\u2018\u2019\u201c\u201d\u2026]")
HEADING_DASH = re.compile(r"(?<= )--(?= )")
HEADING_LINE = re.compile(r"#+[ \t]")
ASCII_PROSE_DASH = re.compile(r"(?<= )--(?= )|(?<=[^\s\d]{2}) - (?=[^\s\d]{2})")
DASH = re.compile(r"\u2014|\u2013|(?<= )--(?= )|(?<=[^\s\d]{2}) - (?=[^\s\d]{2})")
BAD_VERIFY = re.compile(r"\bverif(?:y|ies|ied|ying)\s+whether\b", re.I)
ROTATION_SETS = [
    ("config-settings", re.compile(r"\b(config|configuration|settings)\b", re.I)),
]
STRICT_ROTATION_SETS = ROTATION_SETS + [
    ("check-verify", re.compile(r"\b(check|verify|confirm|validate|ensure)\w*\b", re.I)),
]
SHELL_LANGS = {"bash", "sh", "shell", "zsh", "console", "powershell", "pwsh", "ps1"}
FENCE_BACKTICK = re.compile(r"^[ \t]*(`{3,})([^`\n]*)$")
FENCE_TILDE = re.compile(r"^[ \t]*(~{3,})([^\n]*)$")
SHELL_PLACEHOLDER = re.compile(r"(?<![<\\A-Za-z0-9_])<([A-Za-z][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_.-]+)*)>")
SHELL_HEX_ADDR_PREFIX = re.compile(r"(?:^|\s)(?:0x)?[0-9a-fA-F]{4,}\s+$")
SHELL_LITERAL_TOKENS = {"none", "defunct", "unknown", "stdin", "stdout", "stderr", "br", "hr"}
LIMITS = {"procedural": 20, "descriptive": 25}


def _parse_fences(text):
    """Split lines into prose lines (code fences blanked) and shell-fence blocks.

    Every input line maps to one output line so 1-based line numbers stay exact.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    out = []
    shell_blocks = []
    in_fence = None  # (char, length, lang, block_lines)
    for idx, line in enumerate(lines, start=1):
        if in_fence is None:
            m = FENCE_BACKTICK.match(line) or FENCE_TILDE.match(line)
            if m:
                marker, info = m.group(1), m.group(2).strip()
                lang = info.split()[0].lower() if info else ""
                in_fence = (marker[0], len(marker), lang, [])
                out.append(" ")
            else:
                out.append(line)
        else:
            ch, length, lang, block_lines = in_fence
            if re.match(rf"^[ \t]*{re.escape(ch)}{{{length},}}[ \t]*$", line):
                if lang in SHELL_LANGS:
                    shell_blocks.append(block_lines)
                in_fence = None
            elif lang in SHELL_LANGS:
                block_lines.append((idx, line))
            out.append(" ")
    if in_fence is not None and in_fence[2] in SHELL_LANGS:
        shell_blocks.append(in_fence[3])
    return "\n".join(out), shell_blocks


def strip_code_spans(text):
    """Remove fenced code blocks and inline code spans while keeping headings and newlines."""
    prose, _ = _parse_fences(text)
    prose = re.sub(r"(?<!`)(``+)(?!`)[^\n]+?(?<!`)\1(?!`)", " CODESPAN ", prose)  # multi-backtick spans
    return re.sub(r"`[^`\n]+`", " CODESPAN ", prose)  # one word per Rule 8.6


def shell_placeholders(text):
    """Yield (placeholder_text, line_number) for <placeholder> tokens in shell fences."""
    _, shell_blocks = _parse_fences(text)
    for block_lines in shell_blocks:
        block_lower = "\n".join(line for _, line in block_lines).lower()
        for lineno, line in block_lines:
            if line.lstrip().startswith("#"):
                continue
            for m in SHELL_PLACEHOLDER.finditer(line):
                name = m.group(1)
                if name.lower() in SHELL_LITERAL_TOKENS or f"</{name.lower()}>" in block_lower:
                    continue
                if SHELL_HEX_ADDR_PREFIX.search(line[:m.start()]):
                    continue
                yield m.group(0), lineno


def strip_code(text):
    text = strip_code_spans(text)
    text = re.sub(r"^#+[ \t].*$", " ", text, flags=re.M)  # headings exempt (titles, 8.6)
    text = re.sub(r"https?://\S+", " URL ", text)
    text = re.sub(r"^[ \t]*\|[ \t:|-]+\|[ \t]*$", " ", text, flags=re.M)  # table separator rows
    text = re.sub(r"^[ \t]*\|(.*)\|[ \t]*$", lambda m: ". ".join(c.strip() for c in m.group(1).split("|") if c.strip()) + ". ", text, flags=re.M)  # each cell is its own unit, still linted
    return text


def sentences(text):
    # Append ". " to each item so items become their own sentence units instead of merging.
    text = re.sub(r"^\s*([-*]|\d+\.)\s+(.*?)([.!?:])?\s*$", lambda m: m.group(2) + (m.group(3) or ".") + " ", text, flags=re.M)
    parts = re.split(r"(?<=[.!?:])\s+", text)
    return [p.strip() for p in parts if len(p.strip().split()) >= 2]


def trailing_condition(s):
    m = TRAILING_COND.search(s)
    if not m:
        return False
    # The whitespace before "if" may be a newline (a wrapped sentence), but
    # the 4-char prefix must sit on the same line as that whitespace. A
    # heading, a blank line, then "If ..." is condition-first, not trailing.
    line_start = s.rfind("\n", 0, m.start()) + 1
    return m.start() - line_start >= 4 and not re.match(r"^(if|when)\b", s, re.I)


def heading_dashes(prose):
    """Each spaced ASCII -- on a heading line. Publishing tools turn it into a Unicode dash."""
    return [m for m in HEADING_DASH.finditer(prose) if HEADING_LINE.match(prose, prose.rfind("\n", 0, m.start()) + 1)]


def lint_detail(text, text_type, strict=False):
    """Every hit lint() counts, with its matched text and line number.

    strip_code() keeps every original newline (it blanks or rewrites text in
    place, never deletes a line), so a line number counted in the stripped
    body is the same line number in the caller's original text. Locating a
    whole sentence uses its start offset in body, found once per sentence
    with str.find(), which is safe here because sentences() never returns
    the same sentence text twice for two different source positions in a
    single lint pass (each split fragment keeps its surrounding words).

    A hit on a sentence also has "lines": each line of the sentence. A rotation
    hit has "lines" too: the line of the first word of the set and its own line.
    A caller that selects hits by line reads "lines" where a hit has it.
    """
    prose_with_headings = strip_code_spans(text)
    body = strip_code(text)
    limit = LIMITS[text_type]
    hits = []

    def add(category, m, snippet=None, source=body):
        line = source.count("\n", 0, m.start()) + 1
        hits.append({"category": category, "text": (snippet or m.group(0)).strip(), "line": line})

    def locate(sentence, search_from):
        """The sentence's start offset in body, at or after search_from."""
        start = body.find(sentence, search_from)
        return start if start != -1 else search_from

    def add_sentence(category, sentence, start):
        line = body.count("\n", 0, start) + 1
        text_out = sentence if len(sentence) <= 80 else sentence[:80] + "..."
        hits.append({"category": category, "text": text_out, "line": line,
                     "lines": list(range(line, line + sentence.count("\n") + 1))})

    pos = 0
    for s in sentences(body):
        pos = locate(s, pos)
        n = len(s.split())
        if n > limit:
            add_sentence("sentence_over_limit", s, pos)
        if trailing_condition(s):
            add_sentence("trailing_condition", s, pos)
        pos += max(len(s), 1)

    for m in CONTRACTION.finditer(body):
        add("contraction", m)
    for m in BANNED_MODALS.finditer(body):
        add("banned_modal", m)
    for m in PERFECT.finditer(body) if strict else ():
        add("perfect_tense", m)
    for m in ING_CLAUSE.finditer(body):
        add("ing_clause", m)
    for m in re.finditer(";", body):
        add("semicolon", m)
    for m in UNICODE_DASH.finditer(prose_with_headings):
        add("em_dash", m, source=prose_with_headings)
    for m in heading_dashes(prose_with_headings):
        add("em_dash", m, source=prose_with_headings)
    for m in ASCII_PROSE_DASH.finditer(body):
        add("em_dash", m)
    for m in NON_ASCII_PUNCT.finditer(prose_with_headings):
        add("non_ascii_punct", m, source=prose_with_headings)
    for m in LATIN.finditer(body):
        add("latin_abbrev", m)
    for m in SLOP.finditer(body):
        add("slop_word", m)
    for m in BAD_VERIFY.finditer(body):
        add("bad_verify_phrase", m)
    for token, lineno in shell_placeholders(text):
        hits.append({"category": "shell_placeholder", "text": token, "line": lineno})
    rotation_sets = STRICT_ROTATION_SETS if strict else ROTATION_SETS
    for name, rx in rotation_sets:
        seen = {}
        for m in rx.finditer(body):
            stem = m.group(1).lower().rstrip("s")
            seen.setdefault(stem, m)
        stems = list(seen.values())
        for m in stems[1:]:
            add("synonym_rotation", m, f"{m.group(0)} ({name})")
            hits[-1]["lines"] = [body.count("\n", 0, stems[0].start()) + 1, hits[-1]["line"]]

    return sorted(hits, key=lambda h: h["line"])


def lint(text, text_type, strict=False):
    prose_with_headings = strip_code_spans(text)
    body = strip_code(text)
    sents = sentences(body)
    limit = LIMITS[text_type]
    counts = {}
    lengths = [len(s.split()) for s in sents]
    counts["sentence_over_limit"] = sum(1 for n in lengths if n > limit)
    counts["contraction"] = len(CONTRACTION.findall(body))
    counts["banned_modal"] = len(BANNED_MODALS.findall(body))
    counts["perfect_tense"] = len(PERFECT.findall(body)) if strict else 0
    counts["ing_clause"] = len(ING_CLAUSE.findall(body))
    counts["semicolon"] = body.count(";")
    counts["em_dash"] = (len(UNICODE_DASH.findall(prose_with_headings)) + len(heading_dashes(prose_with_headings))
                         + len(ASCII_PROSE_DASH.findall(body)))
    counts["non_ascii_punct"] = len(NON_ASCII_PUNCT.findall(prose_with_headings))
    counts["latin_abbrev"] = len(LATIN.findall(body))
    counts["slop_word"] = len(SLOP.findall(body))
    counts["bad_verify_phrase"] = len(BAD_VERIFY.findall(body))
    counts["shell_placeholder"] = sum(1 for _ in shell_placeholders(text))
    counts["trailing_condition"] = sum(1 for s in sents if trailing_condition(s))
    rotation = 0
    rotation_sets = STRICT_ROTATION_SETS if strict else ROTATION_SETS
    for _, rx in rotation_sets:
        stems = {m.group(1).lower().rstrip("s") for m in rx.finditer(body)}
        if len(stems) > 1:
            rotation += len(stems) - 1
    counts["synonym_rotation"] = rotation
    words = max(1, len(body.split()))
    total = sum(counts.values())
    return {
        "type": text_type,
        "words": words,
        "sentences": len(sents),
        "mean_sentence_words": round(sum(lengths) / max(1, len(lengths)), 1),
        "longest_sentence_words": max(lengths, default=0),
        "violations": counts,
        "violations_total": total,
        "violations_per_100w": round(100.0 * total / words, 2),
    }


SLOP_FIXTURE = """Leveraging our robust retry mechanism, failed uploads are automatically
reattempted, ensuring data integrity is maintained throughout the entire process which has
been designed from the ground up to gracefully handle even the most challenging network
interruptions. You should verify your credentials; it's also worth checking the settings,
e.g. the timeout config. Contact support if the problem persists."""

CLEAN_FIXTURE = """The system retries a failed upload automatically. This process keeps the data correct.

If failures continue, make sure that your credentials are correct. If the problem continues, contact support."""

TABLE_FIXTURE = """\
| Column A | Column B | Column C |
|----------|----------|----------|
| Cell one that is very long and has many words | Cell two that is also quite long | Cell three |
| More data here in this cell | And more data here too | And even more here |
"""

LIST_FIXTURE = """\
The following items are available:

- First item without a period at the end of the line
- Second item without a period at the end of the line
- Third item without a period at the end of the line

Following prose sentence.
"""

LABEL_LIST_FIXTURE = """\
**Helix owns:**

- Learner authentication and session management
- Identity verification and multi-factor authentication
- Privacy controls and consent management
"""

# Unicode em/en-dashes everywhere (including headings and numeric ranges),
# spaced ASCII prose dashes, and a spaced ASCII -- in a heading must flag. A
# colon in a heading, ASCII ranges, CLI flags, math, and list markers must pass.
DASH_FIXTURE = """## Phase 1 -- Setup
## Phase 2 \u2014 Recon
## Phase 3 \u2013 Containment
The deploy failed \u2014 the disk was full.
The upload failed -- the token expired.
The retry failed - the port was closed.
Do not use --force against production.
The window is 5 - 10 minutes.
The range is 5-10 minutes, over the 2024-2025 season.
The bad range is 5\u201310 minutes.
Write x - y = z on the board.
Use the `--config iocscan.yaml` flag.
Remove the panel:
   -   Loosen the four bolts.
## Phase 4: Eradication
"""

SHELL_PLACEHOLDER_FIXTURE = """Run the command:

```bash
ssh <user>@<host>
cat <config.yaml> </dev/null
cat <<EOF | grep -v "ok"
hello
EOF
echo "<div>keep</div>"
ssh USERNAME@TARGET_HOST
```

```powershell
Get-Content <config.yaml>
<# comment #>
```

```xml
<config><host>dc01</host></config>
```
"""


BOLD = re.compile(r"\*\*[^*\n]+\*\*")
HEADER = re.compile(r"^#{1,6}\s", re.M)
BULLET = re.compile(r"^\s*([-*+]|\d+[.)])\s", re.M)
# A header row, then the separator row: a leading pipe or two dash cells, also in a block quote. One match for each table.
TABLE = re.compile(r"^[^|\n]*\|.*\n[ \t>]*(?:\|[ \t]*:?-+:?[ \t]*\||:?-+:?[ \t]*\|[ \t]*:?-)[ \t:|-]*$", re.M)


def reader_check(text):
    """What a reader sees in a chat reply.

    `sentences` counts list items and table rows as sentences, but it is a report, not a
    limit: the reply register sets no sentence cap, so it is not part of `visible_total`.
    `bullets` is a report too: a reply can use a list for steps or parallel items.
    """
    prose = strip_code_spans(text)
    prose_no_md = re.sub(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|\|)", "", prose, flags=re.M)
    prose_no_md = re.sub(r"^\s*[\s:|-]+$", "", prose_no_md, flags=re.M)  # table separator rows
    sents = [p for p in re.split(r"(?<=[.!?])[\"')\]]*\s+|\n+", prose_no_md) if len(p.strip().split()) >= 2]
    counts = {
        "sentences": len(sents),
        "em_dash": len(DASH.findall(prose)),
        "bold_spans": len(BOLD.findall(prose)),
        "headers": len(HEADER.findall(prose)),
        "bullets": len(BULLET.findall(prose)),
        "tables": len(TABLE.findall(prose)),
        "contraction": len(CONTRACTION.findall(prose)),
        "non_ascii_punct": len(NON_ASCII_PUNCT.findall(prose)),
    }
    words = max(1, len(prose_no_md.split()))
    visible = counts["em_dash"] + counts["bold_spans"] + counts["headers"] + counts["tables"] + counts["non_ascii_punct"]
    return {"type": "reply", "words": words, "counts": counts, "visible_total": visible}


REPLY_FIXTURE = """**Yes** — it is bad.

## Why
- Lag grows.
- Users wait.

Check it now. Then scale."""


def self_test():
    slop = lint(SLOP_FIXTURE, "procedural")
    clean = lint(CLEAN_FIXTURE, "procedural")
    dashes = lint(DASH_FIXTURE, "procedural")
    assert slop["violations"]["sentence_over_limit"] >= 1, slop
    assert slop["violations"]["banned_modal"] >= 1, slop
    assert slop["violations"]["contraction"] >= 1, slop
    assert slop["violations"]["perfect_tense"] == 0, slop
    assert lint(SLOP_FIXTURE, "procedural", strict=True)["violations"]["perfect_tense"] >= 1
    assert slop["violations"]["ing_clause"] >= 1, slop
    assert slop["violations"]["semicolon"] == 1, slop
    assert slop["violations"]["latin_abbrev"] >= 1, slop
    assert slop["violations"]["slop_word"] >= 2, slop
    assert slop["violations"]["trailing_condition"] >= 1, slop
    for s, n in (("Run the scan only if the host is isolated.", 0), ("Run the scan only when the window opens.", 0),
                 ("Restart the agent when the update finishes.", 1)):
        assert lint(s, "procedural")["violations"]["trailing_condition"] == n, s
        assert len(lint_detail(s, "procedural")) == n, s
    assert slop["violations"]["synonym_rotation"] >= 1, slop
    assert clean["violations_total"] == 0, clean
    # The permitted forms for doubt, assessment, and recommendation get no hit.
    hedge = ("The stop is possibly a sign of tampering. Assessed, likely: the attacker read the mailbox. "
             "We recommend a reset, because the token is old.")
    assert lint(hedge, "descriptive")["violations_total"] == 0
    assert lint("We delve into the landscape.", "descriptive")["violations"]["slop_word"] == 2
    assert dashes["violations"]["em_dash"] == 7, dashes
    dash_detail = lint_detail(DASH_FIXTURE, "procedural")
    assert [h["line"] for h in dash_detail if h["category"] == "em_dash"] == [1, 2, 3, 4, 5, 6, 10], dash_detail
    # Curly quotes and the ellipsis character flag in prose, not in code spans or fences.
    quotes = "Run the scan.\nThe log says \u201cdone\u201d\u2026\nUse `it\u2019s`.\n\n```\n\u2018x\u2019\n```\n"
    assert lint(quotes, "procedural")["violations"]["non_ascii_punct"] == 3
    assert [h["line"] for h in lint_detail(quotes, "procedural") if h["category"] == "non_ascii_punct"] == [2, 2, 2]
    rq = reader_check(quotes)
    assert rq["counts"]["non_ascii_punct"] == 3 and rq["visible_total"] == 3, rq
    # Plain mode allows natural verification verb variety; Strict mode enforces check-verify rotation.
    plain_verbs = "Confirm that the service starts. Check the log for errors. Verify the listening port."
    assert lint(plain_verbs, "procedural")["violations"]["synonym_rotation"] == 0
    assert lint(plain_verbs, "procedural", strict=True)["violations"]["synonym_rotation"] == 2
    assert lint(SLOP_FIXTURE, "procedural", strict=True)["violations"]["synonym_rotation"] == 2
    # "verify whether" is always flagged in both Plain and Strict modes.
    bv = lint("Verify whether the host responds.", "procedural")
    assert bv["violations"]["bad_verify_phrase"] == 1, bv
    assert lint("Check whether the host responds.", "procedural")["violations"]["bad_verify_phrase"] == 0
    # Shell angle-bracket placeholders flag inside shell and PowerShell fences only.
    sp = lint(SHELL_PLACEHOLDER_FIXTURE, "procedural")
    assert sp["violations"]["shell_placeholder"] == 4, sp
    sp_detail = lint_detail(SHELL_PLACEHOLDER_FIXTURE, "procedural")
    assert [(h["text"], h["line"]) for h in sp_detail if h["category"] == "shell_placeholder"] == [
        ("<user>", 4), ("<host>", 4), ("<config.yaml>", 5), ("<config.yaml>", 14)
    ], sp_detail
    # Multi-backtick inline code spans strip cleanly without leaking inner prose.
    assert lint("Use ``#### On `web01` `` for the heading.", "descriptive")["violations_total"] == 0
    # Line numbers stay exact after multi-line fenced code blocks and Markdown tables.
    after_fence = "```bash\necho 1\necho 2\necho 3\n```\n\nYou should stop.\n"
    af_detail = lint_detail(after_fence, "procedural")
    assert [(h["category"], h["line"]) for h in af_detail] == [("banned_modal", 7)], af_detail
    after_table = "| A | B |\n|---|---|\n| one | two |\n\nVerify whether it takes 5\u201310 seconds.\n"
    at_detail = lint_detail(after_table, "descriptive")
    assert sorted((h["category"], h["line"]) for h in at_detail) == [
        ("bad_verify_phrase", 5), ("em_dash", 5)
    ], at_detail
    # A sentence hit names each line of the sentence. A rotation hit names the lines of its two words.
    wrapped = lint_detail("Go.\n" + "a " * 13 + "\n" + "a " * 13 + "\n", "procedural")
    assert [(h["line"], h["lines"]) for h in wrapped] == [(2, [2, 3])], wrapped
    rotated = lint_detail("Check the log.\n\nVerify the port.\n", "procedural", strict=True)
    assert [(h["line"], h["lines"]) for h in rotated] == [(3, [1, 3])], rotated
    # Tilde fences are ignored in reader_check(), and comments, C includes,
    # disassembly symbols, and common console output tokens are not placeholders.
    assert reader_check("Done.\n\n~~~bash\n# comment\n- item\n~~~\n")["visible_total"] == 0
    benign_console = (
        "```console\n"
        "<none> <defunct>\n"
        "# Format: <port>/<proto>\n"
        "#include <stdio.h>\n"
        "0000000000401136 <main>:\n"
        "  401140: call 401030 <helper>\n"
        "```\n"
    )
    assert lint(benign_console, "descriptive")["violations"]["shell_placeholder"] == 0
    # A bare '#' line does not swallow the following line or shift line numbers.
    bare_hash = "#\nYou should stop.\n"
    assert [(h["category"], h["line"]) for h in lint_detail(bare_hash, "procedural")] == [("banned_modal", 2)]
    r = reader_check(REPLY_FIXTURE)["counts"]
    assert (r["sentences"], r["em_dash"], r["bold_spans"], r["headers"], r["bullets"]) == (5, 1, 1, 1, 2), r
    assert reader_check("Yes. It is bad because lag grows. Scale now.")["visible_total"] == 0
    # List items are a report, not a problem: a reply can use a list.
    rl = reader_check("Do these steps:\n\n1. Stop the agent.\n2. Start it again.\n")
    assert rl["counts"]["bullets"] == 2 and rl["visible_total"] == 0, rl
    tricky = "He said \"stop now.\" Then (it broke.) All done.\n\n```\n# not a header\n**not bold**\n- not a bullet\n```\n"
    t = reader_check(tricky)["counts"]
    assert (t["sentences"], t["headers"], t["bold_spans"], t["bullets"]) == (3, 0, 0, 0), t
    # A table counts once, by its separator row. A table in a code block, a rule line, and a list do not count.
    for table in ("| A | B |\n|---|---|\n| 1 | 2 |\n", "A | B\n:-- | --:\n1 | 2\n", "| A |\n| - |\n| 1 |\n", "A|B\n-|-\n1|2\n",
                  "| A | B |\r\n|---|---|\r\n| 1 | 2 |\r\n", "> | A | B |\n> |---|---|\n> | 1 | 2 |\n",
                  "- The ports:\n\n  | A | B |\n  |:--|--:|\n  | 1 | 2 |\n"):
        rt = reader_check("The ports:\n\n" + table)
        assert rt["counts"]["tables"] == 1 and rt["visible_total"] == 1, (table, rt)
    assert reader_check("| A | B |\n|---|---|\n| 1 | 2 |\n\nThen:\n\n| C |\n|---|\n| 3 |\n")["counts"]["tables"] == 2
    # A YAML block scalar is not a separator row: "- |" has one cell and no leading pipe, and no header row is above "- |-".
    for plain in ("Done.\n\n```\n| A | B |\n|---|---|\n```\n", "First part.\n\n---\n\nSecond part.\n", "- one\n- two\n",
                  "Run `a | b` now.\n", REPLY_FIXTURE, "Done.\n\n~~~\n| A | B |\n|---|---|\n~~~\n", "First part.\n\n- - -\n\nSecond part.\n",
                  "Title\n-----\n\nText.\n", "Use a | b in the shell.\n", "The row is `|---|---|`.\n", "steps:\n  - |\n    echo hi\n",
                  "steps:\n  - run: a | b\n  - |\n    echo hi\n", "steps:\n  - |-\n    echo hi\n"):
        assert reader_check(plain)["counts"]["tables"] == 0, plain
    cell = lint("| Column | Value |\n|---|---|\n| You should restart it | ok |\n", "descriptive")["violations"]
    assert cell["banned_modal"] == 1 and cell["sentence_over_limit"] == 0, cell
    assert sentences("- Loosen the bolts.\n- Then go on") == ["Loosen the bolts.", "Then go on."]
    assert "visible_total" in reader_check("Yes.") and "violations_total" in lint("Yes.", "descriptive")
    # Table rows and list items must not produce false sentence_over_limit hits.
    assert lint(TABLE_FIXTURE, "descriptive")["violations"]["sentence_over_limit"] == 0, \
        "table rows produced false sentence_over_limit"
    assert lint(LIST_FIXTURE, "descriptive")["violations"]["sentence_over_limit"] == 0, \
        "bullet list produced false sentence_over_limit"
    assert lint(LABEL_LIST_FIXTURE, "descriptive")["violations"]["sentence_over_limit"] == 0, \
        "bold label + list produced false sentence_over_limit"
    # A genuine long prose sentence must still flag.
    long_prose = "a " * 30  # 30 repetitions of the same word, one space each
    assert lint(long_prose, "descriptive")["violations"]["sentence_over_limit"] >= 1, \
        "genuine long sentence was not flagged"
    detail = lint_detail(SLOP_FIXTURE, "procedural")
    assert len(detail) == slop["violations_total"], (len(detail), slop["violations_total"])
    assert all(h["line"] >= 1 and h["text"] for h in detail), detail
    detail_counts = Counter(h["category"] for h in detail)
    assert detail_counts == {k: v for k, v in slop["violations"].items() if v}, (detail_counts, slop["violations"])
    # Protected items: list markers, apostrophes, and hyphenated words are not items.
    p = protected_items("1. Do not use `rm -rf` or -n.\n2. It's the user's 'admin' role in a well-known tool.\n")
    assert p == {"rm -rf", "-n", "admin"}, p
    before = ("Restart `sshd` on 10.0.0.5:22 with --force. Read https://example.com/docs.\n"
              "The error is \"Permission denied\". Install v1.2.3.\n\n```bash\nssh -p 2222 admin@host\n```\n")
    p = protected_items(before)
    assert p == {"sshd", "10.0.0.5:22", "--force", "https://example.com/docs", "Permission denied", "1.2.3",
                 "ssh -p 2222 admin@host"}, p
    # Order, indentation, and curly quotes do not count as a change.
    same = ("Read https://example.com/docs. Then install v1.2.3.\n\n```bash\n  ssh -p 2222 admin@host\n```\n\n"
            "Use --force to restart `sshd` on 10.0.0.5:22. The error is \u201cPermission denied\u201d.\n")
    assert compare_protected(before, same) == {"lost": [], "added": []}
    changed = before.replace("v1.2.3", "v1.2").replace(" with --force", "")
    assert compare_protected(before, changed) == {"lost": ["--force", "1.2.3"], "added": ["1.2"]}
    print("self-test OK:", slop["violations_total"], "violations in slop fixture, 0 in clean")


PROTECTED_SPAN = re.compile(r"(?<!`)(`+)(?!`)([^\n]+?)(?<!`)\1(?!`)")
PROTECTED_QUOTE = re.compile(r"\"([^\"\n]+)\"|\u201c([^\u201d\n]+)\u201d|(?<!\w)'([^'\n]+)'(?!\w)")
PROTECTED_URL = re.compile(r"https?://[^\s<>()\[\]\"'`]+")
PROTECTED_FLAG = re.compile(r"(?<![\w-])--?[A-Za-z][\w-]*")
PROTECTED_NUMBER = re.compile(r"\d+(?:[.:/]\d+)*")
ORDERED_MARKER = re.compile(r"^[ \t]*\d+[.)][ \t]", re.M)


def protected_items(text):
    """The set of code, numbers, URLs, quoted strings, and flags that a rewrite must keep."""
    lines = text.replace("\r\n", "\n").split("\n")
    prose, _ = _parse_fences(text)
    # _parse_fences blanks each fence marker and code line to " ".
    items = [l for l, p in zip(lines, prose.split("\n"))
             if p == " " and l != p and not (FENCE_BACKTICK.match(l) or FENCE_TILDE.match(l))]
    items += [m.group(2) for m in PROTECTED_SPAN.finditer(prose)]
    prose = PROTECTED_SPAN.sub(" ", prose)
    items += [next(g for g in m.groups() if g) for m in PROTECTED_QUOTE.finditer(prose)]
    items += [m.group(0).rstrip(".,;:!?") for m in PROTECTED_URL.finditer(prose)]
    prose = ORDERED_MARKER.sub(" ", PROTECTED_URL.sub(" ", prose))
    items += PROTECTED_FLAG.findall(prose) + PROTECTED_NUMBER.findall(prose)
    return {" ".join(i.split()) for i in items} - {""}


def compare_protected(before, after):
    """Protected items that BEFORE has and AFTER lacks (lost), and the reverse (added)."""
    b, a = protected_items(before), protected_items(after)
    return {"lost": sorted(b - a), "added": sorted(a - b)}


def compare_files(before, after):
    try:
        texts = [pathlib.Path(p).read_text(encoding="utf-8") for p in (before, after)]
    except OSError as err:
        sys.exit(str(err))
    result = compare_protected(*texts)
    for key in ("lost", "added"):
        for item in result[key]:
            print(f"{key}: {item}")
    return 1 if result["lost"] or result["added"] else 0


USAGE = ("usage: ste_lint.py [--type procedural|descriptive|reply] [--strict] [--gate] (FILE|-)"
         " | --compare BEFORE AFTER | --self-test")


def main():
    args = sys.argv[1:]
    if "--self-test" in args:
        self_test()
        return 0
    if "--compare" in args:
        args.remove("--compare")
        if len(args) != 2:
            sys.exit(USAGE)
        return compare_files(*args)
    gate = "--gate" in args
    if gate:
        args.remove("--gate")
    strict = "--strict" in args
    if strict:
        args.remove("--strict")
    text_type = "descriptive"
    if "--type" in args:
        i = args.index("--type")
        if i + 1 >= len(args):
            sys.exit("missing value after --type\n" + USAGE)
        text_type = args[i + 1]
        del args[i:i + 2]
    if text_type != "reply" and text_type not in LIMITS:
        sys.exit("unknown --type %r (expected procedural, descriptive, or reply)\n%s" % (text_type, USAGE))
    if len(args) != 1:
        sys.exit(USAGE)
    src = args[0]
    if src == "-":
        text = sys.stdin.read()
    else:
        try:
            with open(src, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as err:
            sys.exit(str(err))
    report = reader_check(text) if text_type == "reply" else lint(text, text_type, strict=strict)
    print(json.dumps(report, indent=2))
    total = report["visible_total"] if text_type == "reply" else report["violations_total"]
    return 1 if gate and total else 0


if __name__ == "__main__":
    sys.exit(main())
