# codechi:test zut
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.shared.records import team_type
from landing_cases import memory


@pytest.mark.parametrize("land,line,expected_land", [
    ("enabled = true\nv55 = false", "v5.4 landing no longer exists; remove v55 = false",
     {"enabled": True, "v55": False}),
    ("enabled = true", None, {"enabled": True}),
], ids=["refused", "accepted"])
def test_team_manifest_v54_refusal(land, line, expected_land, monkeypatch, capsys):
    refusal = Mock(return_value=line)
    monkeypatch.setitem(sys.modules, "dan.manifest.v54_refusal", SimpleNamespace(v54_refusal=refusal))
    ports = memory()
    home = ports.files.home
    ports.files.ensure_folder(home)
    ports.files.write_text(home / "m.toml", 'repo = "~/repo"\nworktree_root = "~/worktrees"\n[land]\n' + land)
    if line is not None:
        with pytest.raises(SystemExit) as exc:
            team_type(ports)("~/m.toml", create=True)
        assert exc.value.code == 5
        assert capsys.readouterr().err == line + "\n"
        assert all(not ports.files.exists(home / "worktrees" / "land" / name)
                   for name in ("queue", "reviews", "wo"))
    else:
        team = team_type(ports)("~/m.toml", create=True)
        assert team.v55 is True
        assert capsys.readouterr().err == ""
    refusal.assert_called_once_with({"repo": "~/repo", "worktree_root": "~/worktrees", "land": expected_land})
