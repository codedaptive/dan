# codechi:test zut
from collections.abc import Mapping
from pathlib import PurePath

import pytest

from dan.model.manifest_team_name import manifest_team_name


@pytest.mark.parametrize(
    ("manifest", "path", "expected"),
    [
        pytest.param({"product": "chosen"}, "teams/other.toml", "chosen", id="product"),
        pytest.param({}, "teams/absent.toml", "absent", id="absent"),
        pytest.param({"product": ""}, PurePath("teams/empty.toml"), "empty", id="empty"),
        pytest.param({"product": 42}, "teams/number.toml", "number", id="non-string"),
        pytest.param({}, PurePath("configs/group/night.shift.toml"), "night.shift", id="directories"),
    ],
)
def test_manifest_team_name(manifest: Mapping[str, object], path: str | PurePath, expected: str) -> None:
    assert manifest_team_name(manifest, path) == expected
