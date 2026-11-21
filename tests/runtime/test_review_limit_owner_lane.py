import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))


@pytest.mark.parametrize(("lanes", "zone", "owns", "expected"), [
    pytest.param({"tooling": {"path": "tools/"}, "cli": {"path": "."}}, "tools", (), "tooling", id="single-path-match"),
    pytest.param({"cli": {"path": ".", "owns": ["bin/codeteam", "roles"]}, "zone": {"path": ".", "owns": ["zone", "docs"]}}, ".", ("bin/codeteam/", " roles"), "cli", id="owns-normalizes-cli"),
    pytest.param({"cli": {"path": ".", "owns": ["bin/codeteam", "roles"]}, "zone": {"path": ".", "owns": ["zone", "docs"]}}, ".", ("zone", "docs"), "zone", id="owns-matches-zone"),
    pytest.param({"cli": {"path": ".", "owns": ["bin/codeteam", "roles"]}, "zone": {"path": ".", "owns": ["zone", "docs"]}}, ".", ("other",), None, id="no-owns-match"),
    pytest.param({"cli": {"path": ".", "owns": ["bin/codeteam", "roles"]}, "zone": {"path": ".", "owns": ["zone", "docs"]}}, ".", (), None, id="empty-owns-no-match"),
    pytest.param({"cli": {"path": "."}}, "", (), "cli", id="empty-zone-is-root"),
    pytest.param({"a": {"path": "x"}}, "y", (), None, id="no-path-match"),
    pytest.param([], "x", (), None, id="lanes-not-dict"),
    pytest.param({"a": "x"}, "x", (), None, id="lane-not-dict"),
    pytest.param({"a": {"path": " /tools/ "}}, " /tools/ ", (), "a", id="path-whitespace-and-slashes"),
    pytest.param({"a": {"path": "."}, "b": {"path": ".", "owns": ["x"]}}, ".", (" / ", ""), "a", id="missing-owns-and-empty-entries"),
    pytest.param({"a": {"path": "."}, "b": {"path": "."}}, ".", (), None, id="multiple-owns-matches"),
    pytest.param({"a": {"path": ".", "owns": [" /zone/ ", "", " docs/ "]}, "b": {"path": ".", "owns": ["other"]}}, ".", ("zone", "docs"), "a", id="lane-owns-normalized"),
    # CODETEAM_OWNS is the copy taken at launch; a promote can add to the lane's owns in team.json since
    # (seen live: cli gained share/codeteam_cli_*.py), so no lane's owns equals it exactly.
    pytest.param({"cli": {"path": ".", "owns": ["bin/codeteam", "roles", "share/codeteam_cli_*.py"]}, "zone": {"path": ".", "owns": ["zone", "docs"]}}, ".", ("bin/codeteam", "roles"), "cli", id="stale-owns-most-overlap"),
    pytest.param({"cli": {"path": ".", "owns": ["bin/codeteam", "roles"]}, "zone": {"path": ".", "owns": ["zone", "roles"]}}, ".", ("roles", "x"), None, id="overlap-tie-no-owner"),
])
def test_owner_lane(lanes, zone, owns, expected):
    from review_limit_owner_lane import owner_lane

    assert owner_lane(lanes, zone, owns) == expected
