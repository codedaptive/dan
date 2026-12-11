#!/usr/bin/env python3
"""The refusal gives enough evidence and commands to repair the landing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_unit_record_refusal import unit_record_refusal


class UnitRecordRefusalTests(unittest.TestCase):
    def test_keys_and_commands_are_actionable(self):
        rows = [
            ("keys-and-commands", ["key one", "key two"], ["make first", "make second"],
             ["work-42", "alpha", "0123456789", "key one", "key two", "CODETEAM_KINDS_BY_NAME=1", "land again"],
             ["make first", "make second"]),
            ("unreadable-keys", None, [], ["could not be read"], []),
        ]
        for case, keys, commands, tokens, lines in rows:
            with self.subTest(case=case):
                text = unit_record_refusal("work-42", "alpha", "0123456789abcdef", keys, commands)
                for token in tokens:
                    self.assertIn(token, text)
                for line in lines:
                    self.assertIn(line, text.splitlines())

if __name__ == "__main__":
    unittest.main(verbosity=2)
