# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.settings_files import settings_files


@pytest.mark.parametrize(
    "seat_folder,config_folder,isolate,ignore_text,expected",
    [
        pytest.param(Path("/w"), Path("/cfg"), False, "*",
                     [Path("/w/.claude/settings.json"), Path("/cfg/settings.json")], id="ignore-star"),
        pytest.param(Path("/w"), Path("/cfg"), False, "*\n",
                     [Path("/w/.claude/settings.json"), Path("/cfg/settings.json")], id="ignore-star-whitespace"),
        pytest.param(Path("/w"), Path("/cfg"), False, "foo",
                     [Path("/w/.claude/settings.json"), Path("/w/.claude/settings.local.json"),
                      Path("/cfg/settings.json")], id="ignore-other"),
        pytest.param(Path("/w"), Path("/cfg"), True, None,
                     [Path("/w/.claude/settings.json"), Path("/w/.claude/settings.local.json")], id="isolate"),
        pytest.param(Path("/w"), Path("/cfg"), False, None,
                     [Path("/w/.claude/settings.json"), Path("/w/.claude/settings.local.json"),
                      Path("/cfg/settings.json")], id="config-dir-settings-listed"),
        pytest.param(Path("/h/work"), Path("/cfg"), False, None,
                     [Path("/h/work/.claude/settings.json"), Path("/h/work/.claude/settings.local.json"),
                      Path("/cfg/settings.json")], id="config-dir-home-ignored"),
    ],
)
def test_settings_files(seat_folder, config_folder, isolate, ignore_text, expected):
    assert settings_files(seat_folder, config_folder, isolate, ignore_text) == expected
