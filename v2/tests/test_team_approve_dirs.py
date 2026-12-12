import json
import os
from types import SimpleNamespace

import pytest

from conftest import integration_module
from codeteam2.team import Team, team_approve_dirs

pytestmark = integration_module

INSTALL_YES = {
    "exists": True,
    "harness": {"claude_code": True},
    "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
    "mirror_remote": "origin",
}


@pytest.mark.parametrize(
    "initial, has_sessions, expected_count, outcome",
    [
        pytest.param(None, True, 2, "approved", id="missing"),
        pytest.param(b'{"marker": "keep"}', True, 2, "approved", id="valid"),
        pytest.param(b"{not json", True, 0, "unchanged", id="not-json"),
        pytest.param(b"[]", True, 0, "unchanged", id="list"),
        pytest.param(b"null", True, 0, "unchanged", id="null"),
        pytest.param(b'{"projects": []}', True, 0, "unchanged", id="projects-list"),
        pytest.param("project-entry", True, 0, "unchanged", id="project-entry-not-object"),
        pytest.param("unreadable", True, 0, "unchanged", id="unreadable"),
        pytest.param("missing-parent", True, 0, "missing-parent", id="missing-parent"),
        pytest.param(None, False, 0, "absent", id="no-sessions"),
    ],
)
def test_approve_dirs(tmp_path, monkeypatch, initial, has_sessions, expected_count, outcome):
    monkeypatch.setattr(team_approve_dirs, "_install_record", lambda: INSTALL_YES)
    if initial == "unreadable" and os.geteuid() == 0:
        pytest.skip("root can read a chmod 000 file")
    unreadable = initial == "unreadable"
    config = tmp_path / "claude.json"
    dirs = [tmp_path / "first", tmp_path / "second"] if has_sessions else []
    if initial == "missing-parent":
        config = tmp_path / "absent" / "claude.json"
        initial = None
    elif initial == "project-entry":
        initial = json.dumps({"projects": {str(dirs[0]): 1}}).encode()
    elif initial == "unreadable":
        initial = b'{}'
        config.write_bytes(initial)
        original_mode = config.stat().st_mode & 0o777
        config.chmod(0)
    if initial is not None and not config.exists():
        config.write_bytes(initial)
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(config))
    team = SimpleNamespace(t=SimpleNamespace(m={}), sessions=lambda: [SimpleNamespace(cwd=d) for d in dirs])
    lines = []
    try:
        count = Team.approve_dirs(team, warn=lines.append)
    finally:
        if unreadable:
            config.chmod(original_mode)
    assert count == expected_count
    if outcome in ("unchanged", "missing-parent"):
        assert len(lines) == 1
        assert str(config) in lines[0]
    else:
        assert lines == []
    assert not config.with_name(config.name + ".codeteam2.tmp").exists()
    if outcome == "missing-parent":
        assert not config.exists()
        assert not config.parent.exists()
    elif outcome == "absent":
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


def test_approve_dirs_config_is_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(team_approve_dirs, "_install_record", lambda: INSTALL_YES)
    config = tmp_path / "claude.json"
    config.mkdir()
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(config))
    team = SimpleNamespace(t=SimpleNamespace(m={}), sessions=lambda: [SimpleNamespace(cwd=tmp_path / "first")])
    lines = []
    assert Team.approve_dirs(team, warn=lines.append) == 0
    assert config.is_dir()
    assert list(config.iterdir()) == []
    assert not config.with_name(config.name + ".codeteam2.tmp").exists()
    assert len(lines) == 1
    assert str(config) in lines[0]


@pytest.mark.parametrize(
    "record, manifest, token",
    [
        pytest.param({**INSTALL_YES, "exists": False, "harness": {"claude_code": False}}, {},
                     "codeteam install", id="not-run"),
        pytest.param({**INSTALL_YES, "exists": False}, {}, "codeteam install", id="not-run-claude-code-true"),
        pytest.param({**INSTALL_YES, "exists": False}, {"trust": False}, "codeteam install",
                     id="not-run-manifest-trust-false"),
        pytest.param({**INSTALL_YES, "harness": {"claude_code": False}}, {}, "claude_code", id="claude-code-false"),
        pytest.param({**INSTALL_YES, "harness": {}}, {}, "claude_code", id="key-missing"),
        pytest.param("raise", {}, "/tmp/home/.codeteam/install.toml", id="reader-value-error"),
        pytest.param("missing", {}, "codeteam_install_record.py", id="reader-file-missing"),
        pytest.param(INSTALL_YES, {"trust": False}, "trust = false", id="manifest-trust-false"),
    ],
)
def test_approve_dirs_needs_installer_yes(tmp_path, monkeypatch, record, manifest, token):
    if record == "missing":
        monkeypatch.setattr(team_approve_dirs, "CT_HOME", tmp_path / "empty")
    elif record == "raise":
        def broken_record():
            raise ValueError("/tmp/home/.codeteam/install.toml: bad TOML")
        monkeypatch.setattr(team_approve_dirs, "_install_record", broken_record)
    else:
        monkeypatch.setattr(team_approve_dirs, "_install_record", lambda: record)
    config = tmp_path / "claude.json"
    config.write_bytes(b'{"marker": "keep"}')
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(config))
    team = SimpleNamespace(t=SimpleNamespace(m=manifest),
                           sessions=lambda: [SimpleNamespace(cwd=tmp_path / "first"),
                                             SimpleNamespace(cwd=tmp_path / "second")])
    lines = []
    assert Team.approve_dirs(team, warn=lines.append) == 0
    assert config.read_bytes() == b'{"marker": "keep"}'
    assert not config.with_name(config.name + ".codeteam2.tmp").exists()
    assert len(lines) == 1
    assert token in lines[0]
