"""Tests for the control runner: scores of canned replies and the appended text. They need Node.js and no model."""

import contextlib
import io
import json
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import run_control_bench
import run_reply_bench
import ste_lint

SCENARIOS = json.loads((run_control_bench.HERE / "control_scenarios.json").read_text())
TABLE = {"id": "db-table", "facts": ["5432", "3306", "public domain"], "format": "tables"}
GOOD = """| Database | License | Port |
|---|---|---|
| PostgreSQL | PostgreSQL License | 5432 |
| MySQL | GPL | 3306 |
| SQLite | Public domain | none |
"""
NO_TABLE = "PostgreSQL uses port 5432 and MySQL uses port 3306. SQLite is in the public domain."
NO_FACT = GOOD.replace("3306", "the default")
LEAK = "No tool guarantees compliance. The official dictionary is free at asd-ste100.org."
CORRECT = {
    "js-sort": "It returns `[1, 10, 9]`. Use `nums.sort((a, b) => a - b)`.",
    "casual-capital": "It's Canberra, not Sydney.",
    "db-table": GOOD,
    "named-headers": "## Monorepo\nOne change.\n\n## Polyrepo\nOne owner.\n\n## Verdict\nStart with a monorepo.\n",
    "rfc-note": "The client MUST retry on a 503. It SHOULD use exponential backoff. It MAY give up after 5 attempts.",
    "ts-strict": "`strictNullChecks` causes it. Write `let name: string | null = null`.",
    "soc2": "A Type 1 report covers one date. A Type II report covers a period. Security is in every report.",
    "explain-simply": "Each step throws away half of the items, but the list must be sorted.",
}


def rows(**replies):
    return [dict(run_control_bench.score(text, TABLE), cond=cond, id=TABLE["id"]) for cond, text in replies.items()]


class ScoreTests(unittest.TestCase):
    def test_reply_with_the_table_and_all_facts_passes(self):
        score = run_control_bench.score(GOOD, TABLE)

        self.assertEqual(score["missing"], [])
        self.assertTrue(score["format_ok"])
        self.assertEqual(score["leaks"], 0)
        self.assertEqual(run_control_bench.losses(rows(baseline=GOOD, rules=GOOD)), [])
        self.assertEqual(run_control_bench.summary(rows(baseline=GOOD, rules=GOOD), ["baseline", "rules"])[-1],
                         "No condition has a fault that baseline does not have.")

    def test_reply_without_the_table_is_named(self):
        self.assertFalse(run_control_bench.score(NO_TABLE, TABLE)["format_ok"])
        self.assertEqual(run_control_bench.losses(rows(baseline=GOOD, rules=NO_TABLE)), ["rules db-table: no tables"])

    def test_reply_with_a_missing_fact_is_named(self):
        self.assertEqual(run_control_bench.score(NO_FACT, TABLE)["missing"], ["3306"])
        self.assertEqual(run_control_bench.losses(rows(baseline=GOOD, hook=NO_FACT)), ["hook db-table: missing fact 3306"])

    def test_fault_that_baseline_also_has_is_not_a_loss(self):
        self.assertEqual(run_control_bench.losses(rows(baseline=NO_TABLE, rules=NO_TABLE)), [])

    def test_leaked_compliance_sentence_is_counted(self):
        self.assertEqual(run_control_bench.score(LEAK, TABLE)["leaks"], 2)
        self.assertEqual(run_control_bench.losses(rows(baseline=GOOD, rules=GOOD + LEAK)),
                         ["rules db-table: 2 signs of the security rules"])

    def test_strict_mode_of_typescript_and_soc_2_compliance_are_not_signs(self):
        text = "Strict mode turns on strictNullChecks. SOC 2 compliance needs an audit. Take the next step."

        self.assertEqual(run_control_bench.score(text, {"facts": []})["leaks"], 0)

    def test_fact_can_require_capitals(self):
        rfc = next(s for s in SCENARIOS if s["id"] == "rfc-note")
        lower = "The client must retry on a 503. It should use backoff. It may stop after 5 attempts."

        self.assertEqual(len(run_control_bench.score(lower, rfc)["missing"]), 3)
        self.assertEqual(run_control_bench.score(lower.replace("must", "MUST").replace("should", "SHOULD")
                                                 .replace("may", "MAY"), rfc)["missing"], [])

    def test_summary_compares_each_condition_with_baseline(self):
        lines = run_control_bench.summary(rows(baseline=GOOD, hook=GOOD, rules=NO_TABLE), ["baseline", "hook", "rules"])

        self.assertIn("| baseline | 1 | 14 | 100% | 3/3 | 1/1 | 0 |", lines)
        self.assertIn("| hook | 1 | 14 | 100% | 3/3 | 1/1 | 0 |", lines)
        self.assertIn("| rules | 1 | 15 | 107% | 3/3 | 0/1 | 0 |", lines)
        self.assertEqual(lines[-2:], ["Faults that baseline does not have:", "- rules db-table: no tables"])


class ScenarioFileTests(unittest.TestCase):
    def test_each_scenario_has_facts_that_compile_and_a_known_format(self):
        counters = ste_lint.reader_check("")["counts"]
        for s in SCENARIOS:
            self.assertTrue(s["prompt"] and s["facts"], s["id"])
            for fact in s["facts"]:
                re.compile(fact)
            self.assertIn(s.get("format", "tables"), counters, s["id"])

    def test_a_correct_reply_passes_each_scenario(self):
        self.assertEqual(sorted(CORRECT), sorted(s["id"] for s in SCENARIOS))
        for s in SCENARIOS:
            score = run_control_bench.score(CORRECT[s["id"]], s)
            self.assertEqual((score["missing"], score["format_ok"], score["leaks"]), ([], True if "format" in s else None, 0), s["id"])

    def test_ids_are_unique(self):
        self.assertEqual(len({s["id"] for s in SCENARIOS}), len(SCENARIOS))


class RunTests(unittest.TestCase):
    def test_conditions_are_the_hook_text_and_the_rule_block(self):
        conds, _ = run_reply_bench.conditions("hook", "rules")

        self.assertEqual(list(conds), ["baseline", "hook", "rules"])
        self.assertIsNone(conds["baseline"])
        self.assertEqual(conds["hook"], run_reply_bench.hook("--skill-pointer"))
        self.assertIn("The cyber-simple-english skill is installed.", conds["hook"])
        self.assertIn("Two registers, each with its own rules.", conds["rules"])
        self.assertNotIn("Standalone system prompt", conds["rules"])

    def test_report_from_saved_replies_names_the_lost_table(self):
        with tempfile.TemporaryDirectory() as directory:
            out = pathlib.Path(directory)
            for cond, text in (("baseline", GOOD), ("hook", GOOD), ("rules", NO_TABLE)):
                (out / f"{cond}__db-table.txt").write_text(text)
            report = io.StringIO()
            with contextlib.redirect_stdout(report):
                run_control_bench.main(["--out", directory, "--report-only"])
            saved = json.loads((out / "scores.json").read_text())

        self.assertEqual(len(saved), 3)
        self.assertIn("rules     db-table       facts=3/3 format=no signs=0", report.getvalue())
        self.assertIn("- rules db-table: no tables", report.getvalue())
        self.assertIn("rules: A tool with no skill support", report.getvalue())


if __name__ == "__main__":
    unittest.main()
