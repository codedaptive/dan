"""The group a run proves (test_group)."""
from dan.paths.env_name import env_name


def test_group(environ) -> str:
    """The group a run proves: CCDAN_TEST_GROUP, else GROUP (a repo Makefile's
    test-one reads it, and make exports a command-line GROUP=... to zone-tool and to the queued job), else unit.
    Reading CCDAN_TEST_GROUP alone labelled a repo's integration and validation runs "unit"."""
    return environ.get(env_name("CODETEAM_TEST_GROUP"), "").strip() or environ.get("GROUP", "").strip() or "unit"
