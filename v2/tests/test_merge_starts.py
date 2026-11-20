"""ZUTs for codeteam2.team.merge_starts on plain dicts: no files, no store."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class MergeStartsTests(unittest.TestCase):
    def test_a_newer_disk_start_carries_its_agent_check_state(self):
        # work order start-agent-check: the missing-agent check's fields belong to the start they were made for.
        from codeteam2.team import merge_starts
        st = {"a": {"starting_at": 100, "agents_checked": 100, "agents_resumed": 100, "agents_resume": True,
                    "agents_missing": ["x"]}}
        disk = {"a": {"starting_at": 200, "agents_checked": 200, "agents_resumed": None, "agents_resume": False,
                      "agents_missing": None}}
        self.assertEqual(merge_starts(st, disk), ["a"])
        self.assertEqual(st["a"], {"starting_at": 200, "agents_checked": 200, "agents_resumed": None,
                                   "agents_resume": False, "agents_missing": None})

    def test_an_older_disk_start_leaves_the_agent_check_state(self):
        from codeteam2.team import merge_starts
        st = {"a": {"starting_at": 200, "agents_checked": 200, "agents_resume": False}}
        merge_starts(st, {"a": {"starting_at": 100, "agents_checked": 100, "agents_resume": True}})
        self.assertEqual(st["a"], {"starting_at": 200, "agents_checked": 200, "agents_resume": False})


if __name__ == "__main__":
    unittest.main()
