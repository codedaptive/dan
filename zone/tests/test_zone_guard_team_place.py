# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.hooks.team_place import TeamPlace


@pytest.mark.parametrize("contents, expected", [
    pytest.param('product = "named-team"\n',
                 ({"product": "named-team"}, "/config/example.toml", Path("/team-x/team"),
                  "named-team", Path("/home/test")), id="product"),
    pytest.param("", ({}, "/config/example.toml", Path("/team-x/team"),
                      "example", Path("/home/test")), id="empty"),
    pytest.param(None, ({}, "/config/example.toml", Path("/team-x/team"),
                        "example", Path("/home/test")), id="absent"),
])
def test_team_place_pick_args(contents, expected):
    env = {
        "HOME": "/home/test", "CODETEAM_HOME": "/tools",
        "CODETEAM_MANIFEST": "/config/example.toml", "CODETEAM_SESSION": "widget",
        "CODETEAM_ZONE": "packages/widget", "CODETEAM_SWT": "/team-x/workcrews/widget/repo",
    }
    files = FakeFiles(clock=FakeClock())
    if contents is not None:
        files.ensure_folder("/config")
        files.write_text("/config/example.toml", contents)
    assert TeamPlace.of(env, files).pick_args() == expected
