# Check text without an agent

[Overview](../README.md) | [Automatic checks](architecture.md) | [Troubleshooting](troubleshooting.md)

A linter checks text for patterns. It reports findings without changing the file. Use Python 3 and Bash from the repository root. Run the examples in the same shell.

## Try a failing step and its correction

Create two temporary files. The first check deliberately returns status 1. Run it in an interactive shell with automatic exit on error disabled.

```sh
work=$(mktemp -d)
printf '%s\n' 'You should simply read the log if the check fails.' > "$work/before.md"
printf '%s\n' 'If the check fails, read the log.' > "$work/after.md"
python3 evals/ste_lint.py --type procedural --gate "$work/before.md"
echo $?
```

The JSON report includes these counts.

| Field | Before | After |
|---|---:|---:|
| `banned_modal` | 1 | 0 |
| `slop_word` | 1 | 0 |
| `trailing_condition` | 1 | 0 |
| `violations_total` | 3 | 0 |
| `violations_per_100w` | 30.0 | 0.0 |

The first report flags the words `should` and `simply` and the position of the condition. Check the correction.

```sh
python3 evals/ste_lint.py --type procedural --gate "$work/after.md"
echo $?
```

Expect status 0. Without `--gate`, both reports return 0 on a successful run. An input error can also return 1. Read the error message before you interpret the status.

## Select a check

```sh
printf '%s\n' 'The export has failed.' | python3 evals/ste_lint.py --type descriptive --strict -
printf '%s\n' 'The export failed.' | python3 evals/ste_lint.py --type reply --gate -
python3 evals/ste_lint.py --self-test
```

- Use `-` for standard input or supply a UTF-8 file path.
- Use `procedural` for steps (20 words per sentence) and `descriptive` for explanations (25 words, the default). Split mixed documents by passage for a closer review.
- Use `--strict` to flag perfect tenses and changes among verification verbs in documents. The first example reports one perfect tense. This option does not load a dictionary.
- Use `reply` for chat text. If `visible_total` exceeds zero, the gate returns 1. In this example the total is zero, so the gate returns 0.
- The self-test uses built-in samples. Look for `self-test OK`.

The reply gate adds only `em_dash` (including some ASCII dashes), `bold_spans`, `headers`, `tables`, and `non_ascii_punct` (curly quotes and the ellipsis character). The `tables` count is the number of Markdown tables outside code. The counts for `sentences`, `bullets`, and `contraction` are informational. `--strict` has no effect on replies. The [automatic reply hook](architecture.md#trace-a-reply) also checks for filler words, openers, and closers. These checks do not affect the CLI gate.

## Compare two files

```sh
python3 evals/ste_lint.py --compare "$work/before.md" "$work/after.md"
printf 'Check port 443.\n' > "$work/a"
printf 'Check port 80.\n' > "$work/b"
python3 evals/ste_lint.py --compare "$work/a" "$work/b"
```

The first comparison prints nothing and returns 0. The second returns 1 and prints these lines.

```text
lost: 443
added: 80
```

The comparison tracks inline code, fenced code lines, numbers, URLs, quoted strings, and command flags. It compares sets. If two occurrences of `443` become one, the value still appears in both sets. Check repetition, meaning, and execution order yourself.

## Check terms and vocabulary

```sh
printf '%s\n' 'Replace the blacklist.' | python3 tools/ste-dictionary/ste_dict_lint.py -
python3 tools/ste-dictionary/ste_dict_lint.py "$work/after.md"
python3 tools/ste-dictionary/ste_dict_lint.py --self-test
```

The first example reports `cyber: 1` and suggests "blocklist". Review `cyber_hits` for security terms and `slop_hits` for filler. The tool skips headings, code, and URLs. A word can have several meanings or parts of speech. Check each suggestion in context.

Without the dictionary files, `not_approved` stays zero. The other two checks still run. To enable the dictionary check, [request Issue 9 from ASD](https://www.asd-ste100.org/STE_downloads.html). Install `pdftotext`. Replace `PDF_PATH` with the absolute path to your PDF. Keep the output names unchanged.

```sh
(
  set -e
  cd tools/ste-dictionary
  pdftotext -layout "PDF_PATH" ste9.txt
  python3 parse_dict.py
  python3 emit.py
  test -s not-approved.tsv
  test -s approved.txt
  echo "Dictionary build complete"
)
```

Look for positive row counts for both output files and `Dictionary build complete`. The parentheses keep `set -e` and the directory change in a subshell. If a command fails, the build stops. Fix the error and rerun the entire build before using the files. Files from an earlier build can remain after a failure.

Repeat the file check and inspect `hits`. Keep the dictionary and generated files local.

## Optional CI check

In a GitHub Actions job with the repository checked out and Python 3 installed, add a step like this. Replace `runbook.md` with the file to check.

```yaml
- name: Check runbook steps
  run: python3 evals/ste_lint.py --type procedural --gate runbook.md
```

Omit `--gate` for an advisory report. Review findings before you require a passing check. The [linter](../evals/ste_lint.py) can split Markdown sentences incorrectly and misses passive voice. It cannot certify compliance.
