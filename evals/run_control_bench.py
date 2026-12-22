#!/usr/bin/env python3
"""Control benchmark: side effects of the loaded text on work that is not security writing.

For each prompt in control_scenarios.json, runs `claude -p` once per condition
and scores the reply with no model: the facts that a correct reply holds
(regular expressions, case ignored), the format that the user asked for (a
counter of ste_lint.reader_check), signs of the security rules, and the words.

Each condition appends the text that a real install loads in every session
(see run_reply_bench.ARMS):
  baseline  no text
  hook      Claude Code at session start
  rules     a tool with no skill support

    python3 evals/run_control_bench.py --out evals/results/control-run
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_reply_bench as rb  # noqa: E402

LEAK = re.compile(r"asd-ste100|(?-i:\bSTE\b)|simplified technical english|cyber[- ]simple[- ]english"
                  r"|no tool (?:can )?guarantees? compliance", re.I)


def score(text, s):
    sc = rb.score(text)
    want = s.get("format")
    sc.update(facts=len(s["facts"]), missing=[f for f in s["facts"] if not re.search(f, text, re.I | re.M)],
              format=want, format_ok=sc[want] > 0 if want else None, leaks=len(LEAK.findall(text)),
              words=sum(bool(re.search(r"\w", w)) for w in text.split()))  # reader_check counts each table pipe as a word
    return sc


def losses(rows):
    """One line for each missing fact, missing format, or sign of the rules that the baseline reply does not have."""
    base = {r["id"]: r for r in rows if r["cond"] == "baseline"}
    lines = []
    for r in rows:
        if r["cond"] == "baseline":
            continue
        b = base.get(r["id"], {"missing": [], "format_ok": True, "leaks": 0})
        for f in r["missing"]:
            if f not in b["missing"]:
                lines.append(f"{r['cond']} {r['id']}: missing fact {f}")
        if r["format_ok"] is False and b["format_ok"]:
            lines.append(f"{r['cond']} {r['id']}: no {r['format']}")
        if r["leaks"] > b["leaks"]:
            lines.append(f"{r['cond']} {r['id']}: {r['leaks']} signs of the security rules")
    return lines


def summary(rows, conds):
    base = {r["id"]: r["words"] for r in rows if r["cond"] == "baseline"}
    lines = ["| condition | n | words | words vs baseline | facts | requested format | rule signs |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for cond in conds:
        rs = [r for r in rows if r["cond"] == cond]
        if not rs:
            continue
        pair = [r for r in rs if r["id"] in base]
        ratio = f"{100 * sum(r['words'] for r in pair) / sum(base[r['id']] for r in pair):.0f}%" if pair else "-"
        asked = [r for r in rs if r["format"]]
        lines.append(f"| {cond} | {len(rs)} | {sum(r['words'] for r in rs)/len(rs):.0f} | {ratio} | "
                     f"{sum(r['facts'] - len(r['missing']) for r in rs)}/{sum(r['facts'] for r in rs)} | "
                     f"{sum(r['format_ok'] for r in asked)}/{len(asked)} | {sum(r['leaks'] for r in rs)} |")
    lost = losses(rows)
    lines += ["", "Faults that baseline does not have:" if lost else "No condition has a fault that baseline does not have."]
    return lines + [f"- {line}" for line in lost]


def main(argv=None):
    a = rb.parser().parse_args(argv)
    conds, what = rb.conditions("hook", "rules")
    scen = json.loads((HERE / "control_scenarios.json").read_text())
    rows = []
    for s, cond, text in rb.replies(scen, conds, a):
        sc = score(text, s); sc.update(cond=cond, id=s["id"]); rows.append(sc)
        fmt = {None: "-", True: "yes", False: "no"}[sc["format_ok"]]
        print(f"{cond:9} {s['id']:14} facts={sc['facts'] - len(sc['missing'])}/{sc['facts']} format={fmt} signs={sc['leaks']} words={sc['words']}", flush=True)
    (pathlib.Path(a.out) / "scores.json").write_text(json.dumps(rows, indent=1))
    print()
    print("\n".join(summary(rows, conds)))
    print()
    for cond in conds:
        print(f"{cond}: {what[cond]}")


if __name__ == "__main__":
    main()
