# codechi:test zut
"""The refusal gives enough evidence and commands to repair the landing."""
import unittest

from dan.testsel.records import unit_record_refusal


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
                self.assertIn("the combined integration tests of a team with", text)
                self.assertIn("run no unit tests; they take the lead's clean unit record instead.", text)
                self.assertNotIn("Stage 2", text)
                for token in tokens:
                    self.assertIn(token, text)
                for line in lines:
                    self.assertIn(line, text.splitlines())
