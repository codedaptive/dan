"""The D281 group a run proves (test_group)."""
# Named apart from its symbol: a test_*.py or *_test.py file is collected by pytest and read as a test by
# scripts/interface/is_test_file.py.
import os


def test_group() -> str:
    """The D281 group a run proves: CODETEAM_TEST_GROUP (zone.mk's own test-one), else GROUP (a repo Makefile's
    test-one reads it, and make exports a command-line GROUP=... to zone-tool and to the queued job), else unit.
    Reading CODETEAM_TEST_GROUP alone labelled a repo's integration and validation runs "unit" (Orc-Moot #3982)."""
    return os.environ.get("CODETEAM_TEST_GROUP", "").strip() or os.environ.get("GROUP", "").strip() or "unit"
