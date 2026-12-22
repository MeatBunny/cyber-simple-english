# Evaluate writing quality

[Overview](../README.md) | [Linter options](../docs/linting.md) | [Project checks](../CONTRIBUTING.md)

## Score two samples offline

Run this example with Bash and Python 3 from the repository root. It uses two hand-written samples. It makes no model calls.

```sh
samples=$(mktemp -d)
printf '%s\n' 'You should simply read the log if the check fails.' > "$samples/baseline__getting-started.txt"
printf '%s\n' 'If the check fails, read the log.' > "$samples/revised__getting-started.txt"
python3 evals/score_text_dir.py "$samples"
```

| Model | Condition | n | viol/100w | Reduction vs baseline | em-dash | bold spans | words |
|---|---|---:|---:|---:|---:|---:|---:|
| (single) | baseline | 1 | 30.00 | 0.0% | 0 | 0 | 10 |
| (single) | revised | 1 | 0.00 | 100.0% | 0 | 0 | 7 |

Three findings in ten words give a `viol/100w` of 30. The 100% in `Reduction vs baseline` applies to this pair alone. The project publishes no model benchmark results.

The [scorer](score_text_dir.py) reads `condition__scenario.txt` or `model__condition__scenario.txt`. Use an ID from [scenarios.json](scenarios.json). The ID selects the writing type. If `baseline` exists, the scorer uses it as the reference. Otherwise, it uses the first condition in alphabetical order. It skips empty responses and recognized login or session errors. Compare sample counts before you interpret the rates.

## Choose a live run

Live runs send prompts to the configured provider and can incur charges. Authenticate the relevant CLI first. Keep the inputs, model, effort, and script revision together with each report. If any of these change, use a new results directory. Existing output can cause a runner to reuse old answers.

Run the following setup once in the same shell.

```sh
results=$(mktemp -d)
```

### Documents with Claude Code

```sh
python3 evals/run_bench.py --smoke --results-dir "$results/docs"
python3 evals/run_bench.py --report-only --results-dir "$results/docs"
```

The [runner](run_bench.py) compares the scenario alone with the same task plus the skill text. The smoke run selects one model and two scenarios. The second command rebuilds the report from cached responses. Inspect `raw/`, `results.json`, and `RESULTS.md`.

Omit `--smoke` for the full model list. Use `--effort` to change the default of `low`. The optional `--judge` pass makes additional calls to compare response pairs in both orders.

### Documents with Pi

Replace `MODEL` with an available Pi model identifier. Repeat `--model` for additional models.

```sh
python3 evals/run_pi_bench.py --model MODEL --smoke --results-dir "$results/pi"
python3 evals/run_pi_bench.py --model MODEL --smoke --report-only --results-dir "$results/pi"
```

The [Pi runner](run_pi_bench.py) needs a complete set of responses for the selected scenarios. Repeat the original generation command to fill missing responses. To rebuild the report, keep the same model and scenario selection.

### Chat replies with Claude Code

```sh
python3 evals/run_reply_bench.py --out "$results/replies"
python3 evals/run_reply_bench.py --out "$results/replies" --report-only
```

The [reply runner](run_reply_bench.py) uses [chat scenarios](reply_scenarios.json). It compares three conditions, and each condition adds the text that an installation loads.

- `baseline` adds no text.
- `skill` is Claude Code after the skill loads. It adds the session-start text of the hook, `SKILL.md`, and the term table in the parts that the hook sends.
- `rules` is a tool with no skill support. It adds the rule block of `prompts/system-prompt.md`, without the title and the word-budget version of that file.

The runner needs Node.js, because it gets the hook text from the hook script. It appends each text to the system prompt of `claude -p`. A real session gets the same text from a hook or from the Skill tool. To compare another text, such as an older rule file, add `--skill label=path`. The runner appends that whole file.

Check the saved text, `scores.json`, and the summary table. The lines after the table name the text of each condition. Bullet counts describe formatting. A list alone does not violate the reply rules. The summary uses descriptive text for the rate per 100 words. For the [reply gate](../docs/linting.md#select-a-check), read `visible_total` in each saved score.

### Work that is not security writing

```sh
python3 evals/run_control_bench.py --out "$results/control"
python3 evals/run_control_bench.py --out "$results/control" --report-only
```

The [control runner](run_control_bench.py) measures side effects. The [control scenarios](control_scenarios.json) are not security writing. They include a short code question, a casual question, and a simple explanation. They also include a table that the user asks for, headers that the user names, and a design note with RFC 2119 key words. Two prompts hold the words "strict mode" and "compliance", for TypeScript and for SOC 2. The runner compares three conditions.

- `baseline` adds no text.
- `hook` is Claude Code at session start. It adds the text that the session hook prints. The session text of Codex, Antigravity, and OpenCode starts with the same sentences, and no condition adds it.
- `rules` is a tool with no skill support. It adds the rule block of `prompts/system-prompt.md`, which such a tool loads in every session.

Each scenario lists the facts of a correct reply as regular expressions, and the format that the user asked for. The scores need no model. For each reply, the runner counts the facts, looks for the requested table or headers, and counts the words. It also counts signs of the security rules, such as "ASD-STE100" or "No tool guarantees compliance".

The summary compares each condition with `baseline`. It names each scenario where a condition lost a fact or a requested format, or added a sign of the rules. A fault that `baseline` also has is not in that list. A regular expression can miss a correct answer in other words, so read the saved reply before you accept a finding. The project publishes no results of this benchmark.

## Interpret the evidence

The document runners average rates across scenarios. The offline scorer divides total findings by total words. Longer responses carry more weight in the offline score. Compare results from the same method and inspect individual answers for factual errors. Use the [pressure tests](pressure-tests.md) for additional manual review.
