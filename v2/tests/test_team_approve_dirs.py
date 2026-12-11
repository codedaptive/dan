import json
from types import SimpleNamespace

import pytest

from conftest import integration_module
from codeteam2.team import Team

pytestmark = integration_module


@pytest.mark.parametrize(
    "initial, has_sessions, expected_count, outcome",
    [
        pytest.param(None, True, 2, "approved", id="missing"),
        pytest.param(b'{"marker": "keep"}', True, 2, "approved", id="valid"),
        pytest.param(b"{not json", True, 0, "unchanged", id="not-json"),
        pytest.param(b"[]", True, 0, "unchanged", id="list"),
        pytest.param(b"null", True, 0, "unchanged", id="null"),
        pytest.param(None, False, 0, "absent", id="no-sessions"),
    ],
)
def test_approve_dirs(tmp_path, monkeypatch, initial, has_sessions, expected_count, outcome):
    config = tmp_path / "claude.json"
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(config))
    if initial is not None:
        config.write_bytes(initial)
    dirs = [tmp_path / "first", tmp_path / "second"] if has_sessions else []
    team = SimpleNamespace(sessions=lambda: [SimpleNamespace(cwd=d) for d in dirs])

    try:
        count = Team.approve_dirs(team)
    except (FileNotFoundError, ValueError, AttributeError) as exc:
        assert False, f"approve_dirs must not raise: {type(exc).__name__}: {exc}"
    assert count == expected_count
    if outcome == "absent":
        assert not config.exists()
    elif outcome == "unchanged":
        assert config.read_bytes() == initial
    else:
        data = json.loads(config.read_text())
        if initial is not None:
            assert data["marker"] == "keep"
        for directory in dirs:
            project = data["projects"][str(directory)]
            assert project["hasTrustDialogAccepted"] is True
            assert project["hasClaudeMdExternalIncludesApproved"] is True
            assert project["hasClaudeMdExternalIncludesWarningShown"] is True
