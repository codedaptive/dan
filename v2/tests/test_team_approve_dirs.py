# codechi:test rit
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.team.team import Team
from loop_support import make_runtime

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
    team = Team(*team_inputs(tmp_path, config=config, record=INSTALL_YES))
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
    team = Team(*team_inputs(tmp_path, config=config, record=INSTALL_YES, manifest=manifest))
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


@pytest.mark.parametrize(
    "manifest, content, expected_start, log_token",
    [
        pytest.param({"land": {"enabled": True}}, b"@../../outside.md\n", True,
                     "../../outside.md", id="outside-import"),
        pytest.param({"land": {"enabled": True}}, b"@\xff\xfe\n", False,
                     "not made", id="unreadable-director-file"),
        pytest.param({"land": {"enabled": True}, "trust": False}, b"@../../outside.md\n", True,
                     "../../outside.md", id="trust-false-outside-import"),
    ],
)
def test_start_director_include_check(
        tmp_path, team_inputs, manifest, content, expected_start, log_token):
    config = tmp_path / "claude.json"
    manifest, settings, ports = team_inputs(
        tmp_path, config=config, record=INSTALL_YES, manifest=manifest,
        assistants={"Director-Test": {"agent": "director", "tier": "integration"}},
    )
    files = LocalFiles()
    ports.seats.files = files
    ports = replace(ports, files=files)
    files.ensure_folder(ports.seats.data.home)
    files.write_text(ports.seats.data.home / "team.json", '{"lanes": {}}')
    team = Team(manifest, settings, ports)
    seat = team.session("Director-Test")
    seat.cwd.mkdir(parents=True)
    (seat.cwd / "CLAUDE.md").write_bytes(content)
    (seat.cwd.parent.parent / "outside.md").write_text("outside rules\n")
    config.write_text(json.dumps({"projects": {str(seat.cwd): {
        "hasTrustDialogAccepted": True, "hasClaudeMdExternalIncludesApproved": True,
    }}}))
    logs = []
    rt = make_runtime(team, log=logs.append)
    rt.files = files
    rt.ports = replace(rt.ports, files=files)

    assert rt.start(seat, team.load_state()) is expected_start
    if expected_start:
        project = json.loads(config.read_text())["projects"][str(seat.cwd)]
        assert project["hasTrustDialogAccepted"] is True
        assert "hasClaudeMdExternalIncludesApproved" not in project
    else:
        assert rt.terminals.list() == []
    assert any(seat.display in line and log_token in line for line in logs)


def _denied(path):
    raise PermissionError(13, "Permission denied", str(path))


def test_approve_dirs_config_is_directory(tmp_path, team_inputs):
    config = tmp_path / "claude.json"
    team = Team(*team_inputs(tmp_path, config=config, record=INSTALL_YES))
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
    team = Team(*team_inputs(tmp_path, config=config, record=record, manifest=manifest))
    files = team.ports.files
    files.write_atomic(config, b'{"marker": "keep"}')
    team.sessions = lambda: [SimpleNamespace(cwd=tmp_path / name) for name in ("first", "second")]
    lines = []
    assert Team.approve_dirs(team, warn=lines.append) == 0
    assert files.read_bytes(config) == b'{"marker": "keep"}'
    assert not files.exists(config.with_name(config.name + ".codeteam2.tmp"))
    assert len(lines) == 1
    assert token in lines[0]
