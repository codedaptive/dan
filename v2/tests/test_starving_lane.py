"""starving_lane (DECISIONS 550, Orc-Tessera #4616): a lane that waits long for a slot behind lanes whose /exit was
cancelled for background work is named once per wait. Unit tests: the pure function only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.starving_lane import starving_lane  # noqa: E402

NOW = 1_000_000.0
HELD = {"a": {"bg_until": NOW + 300}, "b": {"bg_until": NOW - 1}}


@pytest.mark.parametrize(
    "waiting, acts, awake, state, options, expected, oldest_only",
    [
        pytest.param([(NOW - 61 * 60, "c")], [], ["a", "b"], HELD, {},
                     [("starve", "c", 61, ("a",))], False, id="long_wait"),
        pytest.param([(NOW - 90 * 60, "c")], [], ["b", "a"],
                     {"b": {"bg_until": NOW + 60}, "a": {"bg_until": NOW + 300}}, {},
                     [("starve", "c", 90, ("a", "b"))], False, id="holders_sorted"),
        pytest.param([(NOW - 120 * 60, "c"), (NOW - 70 * 60, "d")], [], ["a"], HELD, {},
                     "c", True, id="oldest_wait"),
        pytest.param([(NOW - 59 * 60, "c")], [], ["a"], HELD, {}, [], False, id="short_wait"),
        pytest.param([(NOW - 5 * 3600, "c")], [], ["b", "d"], HELD, {}, [], False, id="no_holders"),
        pytest.param([(NOW - 5 * 3600, "c")], [], ["a"], {**HELD, "c": {"starve_alerted": True}}, {},
                     [], False, id="already_alerted"),
        pytest.param([(NOW - 5 * 3600, "c")], [("start", "c")], ["a"], HELD, {},
                     [], False, id="started"),
        pytest.param([(NOW - 5 * 3600, "c")], [], ["a"], HELD, {"swapping": True},
                     [], False, id="swapping"),
        pytest.param([], [], ["a"], HELD, {}, [], False, id="nothing_waiting"),
        pytest.param([(NOW - 10 * 60, "c")], [], ["a"], HELD, {"alert_min": 10},
                     [("starve", "c", 10, ("a",))], False, id="threshold"),
    ],
)
def test_starving_lane(waiting, acts, awake, state, options, expected, oldest_only):
    result = starving_lane(waiting, acts, awake, state, NOW, **options)
    assert (result[0][1] if oldest_only else result) == expected
