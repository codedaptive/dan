#!/usr/bin/env python3
"""Runner checks recognize the current and old launchd labels."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("land_check_team_tests", Path(__file__).with_name("land-check-team.py"))
checker_tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker_tests)
from dan.model.jobs import PREFIX as LABEL_PREFIX, OLD_PREFIX as OLD_LABEL_PREFIX


class RunnerLabelTests(unittest.TestCase):
    def test_runner_checks_both_prefixes_in_order(self):
        module, _, _ = checker_tests.load_checker()
        runners = (("land", "queue-run"), ("recheck", "recheck-run"), ("validate", "validate-run"))
        cases = (("old", (OLD_LABEL_PREFIX,), True), ("new", (LABEL_PREFIX,), True),
                 ("both", (LABEL_PREFIX, OLD_LABEL_PREFIX), True), ("neither", (), False))
        for runner, _ in runners:
            for name, prefixes, ok in cases:
                with self.subTest(runner=runner, loaded=name):
                    loaded = {f"{prefix}.codeteam-{runner}.x" for prefix in prefixes}
                    asked = []
                    rows = module.runner_checks("x", lambda label: asked.append(label) or label in loaded)
                    expected = [(ok if r == runner else False, f"v5: {cmd} runs (launchd)",
                                 "codeteam-land <m> service install") for r, cmd in runners]
                    labels = [f"{prefix}.codeteam-{r}.x" for r, _ in runners
                              for prefix in ((LABEL_PREFIX,) if r == runner and LABEL_PREFIX in prefixes
                                             else (LABEL_PREFIX, OLD_LABEL_PREFIX))]
                    self.assertEqual(rows, expected)
                    self.assertEqual(asked, labels)


if __name__ == "__main__":
    unittest.main()
