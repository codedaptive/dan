import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_json_paths import json_paths


@pytest.mark.parametrize("value,expected", [
    pytest.param({"path": "a", "nested": [{"file": "b"}, {"filePath": "c", "ignored": "d"}], "file": "e"},
                 ["a", "b", "c", "e"], id="document-order"),
    pytest.param({"path": {"file": "nested"}, "filePath": [{"path": "deeper"}]},
                 ["nested", "deeper"], id="non-string-path"),
    *[pytest.param(value, [], id=f"scalar-{value!r}") for value in (None, True, 5, 1.5, "path")],
])
def test_json_paths(value, expected):
    assert list(json_paths(value)) == expected
