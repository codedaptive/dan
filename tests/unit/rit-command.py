#!/opt/homebrew/bin/python3 -u
"""RIT-only command selection and quoting; the selector is exported to the whole command (D525)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_rit_command import rit_command


def test_rit_command():
    rows = [
        ("zone-test-one", ("make zone-test-one DIR={dir} CLASS={cls}", "rit_"),
         "export CODETEAM_RIT_SELECTOR=rit_; make zone-test-one DIR={dir} CLASS={cls} "
         "CARGO_TEST_ARGS=rit_ SWIFT_TEST_ARGS='--filter rit_'"),
        ("quoted", ("make zone-test-one DIR={dir}", "rit a"),
         "export CODETEAM_RIT_SELECTOR='rit a'; make zone-test-one DIR={dir} "
         "CARGO_TEST_ARGS='rit a' SWIFT_TEST_ARGS='--filter rit a'"),
        ("template", ("custom", "rit a", "run {selector} {dir} {zone} {cls}"),
         "export CODETEAM_RIT_SELECTOR='rit a'; run 'rit a' {dir} {zone} {cls}"),
        ("compound", ("custom", "rit_", "cd {dir} && run {selector}; check"),
         "export CODETEAM_RIT_SELECTOR=rit_; cd {dir} && run rit_; check"),
        ("unknown", ("custom {dir}", "rit_"), None),
    ]
    for case, args, expected in rows:
        assert rit_command(*args) == expected, case


if __name__ == "__main__":
    test_rit_command()
    print("all passed")
