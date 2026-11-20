"""start_resumes (work order start-agent-check): a start resumes the recorded conversation when the team resumes, or
when the missing-agent check asked for one resume. Unit tests: the pure function only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.start_resumes import start_resumes  # noqa: E402


class StartResumesTests(unittest.TestCase):
    def test_every_case(self):
        cases = [
            ({}, {}, False),
            ({}, {"resume": True}, False),                                  # nothing to resume
            ({"agents_resume": True}, {}, False),                           # nothing to resume
            ({"sid": ""}, {"resume": True}, False),
            ({"sid": None, "agents_resume": True}, {"resume": True}, False),
            ({"sid": "s-1"}, {}, False),
            ({"sid": "s-1"}, {"resume": False}, False),
            ({"sid": "s-1", "agents_resume": False}, {"resume": False}, False),
            ({"sid": "s-1"}, {"resume": True}, True),
            ({"sid": "s-1", "agents_resume": True}, {}, True),
            ({"sid": "s-1", "agents_resume": True}, {"resume": False}, True),
            ({"sid": "s-1", "agents_resume": True}, {"resume": True}, True),
        ]
        for rec, cfg, want in cases:
            with self.subTest(rec=rec, cfg=cfg):
                self.assertIs(start_resumes(rec, cfg), want)


if __name__ == "__main__":
    unittest.main()
