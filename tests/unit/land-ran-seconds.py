#!/opt/homebrew/bin/python3 -u
"""Parse zone-tool job run times and cached zone-test answers for landing records."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("codeteam_ran", ROOT / "share" / "codeteam_ran.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

SUMMARY = "zone-test: PASS (exit 0); record /tmp/record.json"


def test_ran_seconds():
    rows = [
        ("empty", "", None),
        ("one-job", f"zone-tool: queued 612 s, ran 7 s (job a)\n{SUMMARY}\n", 7),
        ("job-with-build", "zone-tool: queued 360 s, ran 449 s (job a, build 175 s)\n"
                           "zone-test: PASS (exit 0); record /t/.test-record.json\n", 449),
        ("multiple-jobs", f"zone-tool: queued 10 s, ran 5 s (job a)\n{SUMMARY}\n"
                          f"zone-tool: queued 7 s, ran 1 s (job b)\n{SUMMARY}\n", 6),
        ("not-immediate", f"zone-tool: queued 99 s, ran 4 s (job x)\nother output\n{SUMMARY}\n", None),
        ("exact-code", "zone-test: PASS at 14:23 already recorded for this exact code; not run again\n", 0),
        ("unchanged", "zone-test: PASS at 14:23 already recorded; nothing these tests touch has changed since; not run again\n", 0),
        ("answered", "zone-test: PASS (exit 0); answered from record /tmp/record.json\n", 0),
        ("job-before-cache", f"zone-tool: queued 20 s, ran 8 s (job a)\n{SUMMARY}\n"
                             "zone-test: PASS at 14:23 already recorded for this exact code; not run again\n", 8),
        ("plain", "all passed\n", None),
    ]
    for case, output, expected in rows:
        assert module.ran_seconds(output) == expected, case


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("all passed")
