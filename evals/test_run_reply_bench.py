"""Tests for the text that the reply runner appends. They need Node.js and no model."""

import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import run_reply_bench

ROOT = run_reply_bench.ROOT
TERMS = ROOT / "skills" / "cyber-simple-english" / "references" / "cyber-terms.md"


class ArmTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conds, cls.what = run_reply_bench.conditions("skill", "rules")

    def test_baseline_appends_no_text(self):
        self.assertIsNone(self.conds["baseline"])

    def test_session_start_text_is_the_text_in_the_hook_script(self):
        about = re.search(r"const ABOUT = '([^']+)'", run_reply_bench.HOOK.read_text()).group(1)

        self.assertTrue(run_reply_bench.hook("--skill-pointer").startswith(about))

    def test_skill_arm_holds_the_session_text_the_skill_and_the_whole_term_table(self):
        text = self.conds["skill"]

        self.assertTrue(text.startswith(run_reply_bench.hook("--skill-pointer")))
        self.assertIn(run_reply_bench.SKILL.read_text(), text)
        self.assertIn("CYBERSECURITY TERM TABLE, part 1 of", text)
        missing = [line for line in TERMS.read_text().splitlines() if line not in text]
        self.assertEqual(missing, [])

    def test_rules_arm_is_the_rule_block_of_the_prompt_file(self):
        text = self.conds["rules"]

        self.assertIn(f"\n---\n\n{text}\n\n---\n", (ROOT / "prompts" / "system-prompt.md").read_text())
        self.assertTrue(text.startswith("These rules are for cybersecurity documentation"))
        self.assertIn("THE REPLY", text)

    def test_no_arm_holds_the_title_or_the_short_variant_of_the_prompt_file(self):
        for text in (self.conds["skill"], self.conds["rules"]):
            self.assertNotIn("Standalone system prompt", text)
            self.assertNotIn("Word-budget version", text)

    def test_each_arm_has_a_description(self):
        self.assertEqual(list(self.what), ["baseline", "skill", "rules"])
        self.assertIn("Claude Code", self.what["skill"])
        self.assertIn("prompts/system-prompt.md", self.what["rules"])


if __name__ == "__main__":
    unittest.main()
