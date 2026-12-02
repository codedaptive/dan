"""Whether a green cargo run executed no test while cargo filtered some out (cargo_filtered_none)."""
import re as _re

from lane_ran_no_tests import lane_ran_no_tests
from lane_shows_ran import lane_shows_ran
from lane_strip_colour import lane_strip_colour

FILTERED = _re.compile(r"\b(\d+) filtered out\b")


def cargo_filtered_none(lines: list[str], environ) -> str | None:
    """The reason a run that exited 0 is a FAIL, or None: no line of the run's whole log, colour stripped, shows a
    test ran (lane_shows_ran), and its cargo "test result:" lines that the shared rule reads as running no test
    (lane_ran_no_tests) filtered out more than 0 tests in all. Such a green run proved nothing: a filter selected
    none of the tests cargo had. A RIT run is exempt: a CODETEAM_RIT_SELECTOR set non-empty (after strip) means its
    selector filtered on purpose, so the result is None. So is a run whose group (CODETEAM_TEST_GROUP, else GROUP, else
    unit) is not unit: integration and validation filter by group on purpose, so a crate with nothing in its group is not
    a FAIL; a unit run keeps the check."""
    if environ.get("CODETEAM_RIT_SELECTOR", "").strip():
        return None
    # Bob, 2026-12-01 (creator hotfix, empty group skipped): an integration or validation run filters by group on
    # purpose, so a crate with nothing in that group has nothing to run there; it is skipped, not a FAIL.
    if (environ.get("CODETEAM_TEST_GROUP", "").strip() or environ.get("GROUP", "").strip() or "unit") != "unit":
        return None
    plain = [lane_strip_colour(line) for line in lines]
    if any(lane_shows_ran(line) for line in plain):
        return None
    filtered = sum(int(m.group(1)) for line in plain
                   if "test result:" in line and lane_ran_no_tests([line]) and (m := FILTERED.search(line)))
    return f"cargo ran no test: {filtered} filtered out" if filtered else None
