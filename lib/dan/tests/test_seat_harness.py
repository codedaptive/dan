# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.seat_harness import seat_harness
from dan.model.errors import ManifestError
from dan.model.team import LaunchTarget


@pytest.mark.parametrize("manifest,key,expected", [
    pytest.param({}, "orc", "claude_code", id="orc-default"),
    pytest.param({"orc_harness": "claude_code"}, "orc", "claude_code", id="orc-claude-code"),
    pytest.param({"orc_harness": "codex"}, "orc", "codex", id="orc-codex"),
    pytest.param({"orc_harness": "agy"}, "orc", "agy", id="orc-agy"),
    pytest.param({"orc_harness": "grok"}, "orc", "grok", id="orc-grok"),
    pytest.param({"orc_harness": "claude"}, "orc", ManifestError, id="no-claude-alias"),
    pytest.param({"orc_harness": "unknown"}, "orc", ManifestError, id="unsupported"),
    pytest.param({"assistants": [{"name": "docs", "harness": "codex"}]},
                 "docs", "codex", id="assistant-codex"),
    pytest.param({"assistants": [{"name": "docs"}]}, "docs", "claude_code", id="assistant-default"),
    pytest.param({"lanes": [{"name": "alpha", "harness": "codex"}]},
                 "alpha", "codex", id="lane-codex"),
    pytest.param({"lanes": [{"name": "alpha"}],
                  "lane_class": {"big": {"lanes": ["alpha"], "harness": "codex"}}},
                 "alpha", "codex", id="lane-class-codex"),
    pytest.param({"lanes": [{"name": "alpha", "harness": "claude_code"}],
                  "lane_class": {"big": {"lanes": ["alpha"], "harness": "codex"}}},
                 "alpha", "claude_code", id="lane-overrides-class"),
    pytest.param({}, "unknown", "claude_code", id="unknown-default"),
    pytest.param({"orc_harness": 5}, "orc", ManifestError, id="non-string"),
    pytest.param({"orc_harness": "  "}, "orc", ManifestError, id="blank"),
])
def test_seat_harness(manifest, key, expected):
    if expected is ManifestError:
        with pytest.raises(ManifestError):
            seat_harness(manifest, key)
    else:
        assert seat_harness(manifest, key) == expected


def test_launch_target_harness_default():
    target = LaunchTarget(Path("/c"), "d", "a", Path("/r"), "m", None, Path("/s"), "claude")
    assert target.harness == "claude_code"
