"""A seat's env carries v1's launch flags and settings, for an orchestrator and for a lane."""
import json
from pathlib import Path

import pytest

from dan.model.team import Session
from codeteam2.team import Team
from conftest import integration_module


@integration_module
@pytest.mark.parametrize("key,kind,display", [("orc", "staff", "Orc-Fixture"), ("alpha", "lane", "Coord-alpha")])
def test_seat_env_shape(tmp_path, monkeypatch, key, kind, display):
    from codeteam2.team import CT_HOME, v1

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fixture"\nrepo = "{tmp_path}/repo"\nworktree_root = "{tmp_path}/team"\n'
        'repo_name = "fixture"\nbase = "main"\nmodel = "test-model"\npermission_mode = "acceptEdits"\n'
        'orc_agent = "test-agent"\nlane_coder = "test-agent"\n'
        '[[lanes]]\nname = "alpha"\npath = "pkg/alpha"\n[v2]\nmcp = false\nstatus_lists = false\n'
    )
    team = Team(manifest)
    t = team.t
    t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "pkg/alpha"}}}))
    result = team.seat_env(Session(key, display, kind, key, tmp_path))
    assert set(result) == {"flags", "exports", "settings"}
    prefix = v1.launch_flags(t, key, "test-agent", "acceptEdits", "test-model")
    assert result["flags"][:len(prefix)] == prefix
    assert result["flags"][len(prefix)] == "--settings"
    assert json.loads(result["flags"][len(prefix) + 1]) == result["settings"]
    assert result["settings"] == v1.launch_settings(t, key, display)
    exports = result["exports"]
    assert isinstance(exports, list) and all(isinstance(row, list) and len(row) == 2 for row in exports)
    assert ["CODETEAM_RUNTIME", "herdr"] in exports
    assert ["HERDR_AGENT", "claude"] in exports
    assert ["MAKEFILES", str(CT_HOME / "zone" / "zone.mk")] in exports
    assert any(name == "PATH" and value.endswith(":/opt/homebrew/bin:$HOME/.local/bin:$PATH")
               for name, value in exports)
    assert ["CLAUDE_CODE_TASK_LIST_ID", None] in exports
    assert (["CODETEAM_ZONE", "pkg/alpha"] in exports) == (kind == "lane")
    if kind == "staff":
        assert not any(name == "CODETEAM_ZONE" for name, _ in exports)


@integration_module
@pytest.mark.parametrize(
    "docs_model,key,agent,expected",
    [
        pytest.param('docs_model = "docs-model"\n', "docs", "docs", "docs-model", id="docs-model-set"),
        pytest.param("", "docs", "docs", None, id="docs-model-unset"),
        pytest.param('docs_model = "docs-model"\n', "Helper", "test-agent", "staff-model", id="other-staff"),
    ],
)
def test_seat_env_model(tmp_path, monkeypatch, docs_model, key, agent, expected):
    from codeteam2.team import v1

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fixture"\nrepo = "{tmp_path}/repo"\nworktree_root = "{tmp_path}/team"\n'
        'repo_name = "fixture"\nbase = "main"\nmodel = "test-model"\npermission_mode = "acceptEdits"\n'
        '[[assistants]]\nname = "docs"\nagent = "docs"\ntier = "design"\n'
        '[[assistants]]\nname = "Helper"\nagent = "test-agent"\ntier = "design"\n'
        '[[lanes]]\nname = "alpha"\npath = "pkg/alpha"\n'
        '[v2]\nstaff_model = "staff-model"\nmcp = false\nstatus_lists = false\n'
        f'[land]\n{docs_model}'
    )
    team = Team(manifest)
    team.t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "pkg/alpha"}}}))
    result = team.seat_env(Session(key, key, "staff", key, tmp_path))
    if expected is None:
        assert "--model" not in result["flags"]
    else:
        prefix = v1.launch_flags(team.t, key, agent, "acceptEdits", expected)
        assert result["flags"][:len(prefix)] == prefix
    swt = [value for name, value in result["exports"] if name == "CODETEAM_SWT"]
    assert swt == ([None] if key == "docs" else [])
