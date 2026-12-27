# codechi:test zut
import json
from types import SimpleNamespace

import pytest

from dan.team.team import Team
from loop_support import INSTALL_YES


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
def test_approve_dirs(tmp_path, team_inputs, monkeypatch, initial, has_sessions, expected_count, outcome):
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
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, config=config, record=INSTALL_YES))
    files = team.ports.files
    if initial is not None:
        files.write_atomic(config, initial)
    team.sessions = lambda: [SimpleNamespace(key=d.name, cwd=d) for d in dirs]
    lines = []
    if unreadable:
        monkeypatch.setattr(files, "read_text", _denied)
    count = Team.approve_dirs(team, warn=lines.append)
    assert count == expected_count
    if outcome in ("unchanged", "missing-parent"):
        assert len(lines) == 1
        assert str(config) in lines[0]
    else:
        assert lines == []
    assert not files.exists(config.with_name(config.name + ".codeteam2.tmp"))
    if outcome == "missing-parent":
        assert not files.exists(config)
        assert not files.exists(config.parent)
    elif outcome == "absent":
        assert not files.exists(config)
    elif outcome == "unchanged":
        assert files.read_bytes(config) == initial
    else:
        data = json.loads(files.read_text(config))
        if initial is not None:
            assert data["marker"] == "keep"
        for directory in dirs:
            project = data["projects"][str(directory)]
            assert project["hasTrustDialogAccepted"] is True
            assert project["hasClaudeMdExternalIncludesApproved"] is True
            assert project["hasClaudeMdExternalIncludesWarningShown"] is True


@pytest.mark.parametrize(
    "manifest, trust_enabled",
    [
        pytest.param({}, True, id="trust-enabled"),
        pytest.param({"trust": False}, False, id="trust-false"),
    ],
)
def test_approve_dirs_director(tmp_path, team_inputs, manifest, trust_enabled):
    config = tmp_path / "claude.json"
    director, kong = tmp_path / "director", tmp_path / "kong"
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, config=config, record=INSTALL_YES, manifest=manifest))
    team.data.assistants.update({"Director-Test": {"agent": "director"}, "Kong": {"agent": "spec-guard"}})
    team.sessions = lambda: [SimpleNamespace(key="Director-Test", cwd=director),
                             SimpleNamespace(key="Kong", cwd=kong)]
    files = team.ports.files
    files.write_atomic(config, json.dumps({"projects": {str(director): {"hasTrustDialogAccepted": False}}}))
    lines = []

    assert Team.approve_dirs(team, warn=lines.append) == 2
    projects = json.loads(files.read_text(config))["projects"]
    if trust_enabled:
        assert projects[str(director)] == {"hasTrustDialogAccepted": True}
        assert projects[str(kong)]["hasTrustDialogAccepted"] is True
        assert lines == []
    else:
        assert projects[str(director)] == {"hasTrustDialogAccepted": False}
        assert "hasTrustDialogAccepted" not in projects[str(kong)]
        assert len(lines) == 1
        assert "trust = false" in lines[0]
    assert projects[str(kong)]["hasClaudeMdExternalIncludesApproved"] is True
    assert projects[str(kong)]["hasClaudeMdExternalIncludesWarningShown"] is True


def _denied(path):
    raise PermissionError(13, "Permission denied", str(path))


def test_approve_dirs_config_is_directory(tmp_path, team_inputs):
    config = tmp_path / "claude.json"
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, config=config, record=INSTALL_YES))
    files = team.ports.files
    files.ensure_folder(config)
    team.sessions = lambda: [SimpleNamespace(key="first", cwd=tmp_path / "first")]
    lines = []
    assert Team.approve_dirs(team, warn=lines.append) == 0
    assert files.info(config).is_dir
    assert files.list_folder(config) == []
    assert not files.exists(config.with_name(config.name + ".codeteam2.tmp"))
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
    ],
)
def test_approve_dirs_needs_installer_yes(tmp_path, team_inputs, record, manifest, token):
    if record == "missing":
        record = FileNotFoundError("codeteam_install_record.py")
    elif record == "raise":
        record = ValueError("/tmp/home/.codeteam/install.toml: bad TOML")
    config = tmp_path / "claude.json"
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, config=config, record=record, manifest=manifest))
    files = team.ports.files
    files.write_atomic(config, b'{"marker": "keep"}')
    team.sessions = lambda: [SimpleNamespace(cwd=tmp_path / name) for name in ("first", "second")]
    lines = []
    assert Team.approve_dirs(team, warn=lines.append) == 0
    assert files.read_bytes(config) == b'{"marker": "keep"}'
    assert not files.exists(config.with_name(config.name + ".codeteam2.tmp"))
    assert len(lines) == 1
    assert token in lines[0]
