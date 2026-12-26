# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.model.errors import ManifestDepthError, ManifestError, TextError


@pytest.mark.parametrize("lane,manifest,swt,expected", [
    pytest.param("Director-Dan", {"assistants": [{"name": "Director-Dan", "agent": "director"}]}, "", True, id="director"),
    pytest.param("Nagatha", {"assistants": [{"name": "Nagatha", "agent": "integration-builder"}]}, "", False, id="integrator"),
    pytest.param("", {"assistants": [{"name": "Director-Dan", "agent": "director"}]}, "", False, id="empty-lane"),
    pytest.param("Director-Dan", FileNotFoundError("missing"), "", None, id="missing"),
    pytest.param("Director-Dan", PermissionError("permission"), "", None, id="permission"),
    pytest.param("Director-Dan", ManifestError("invalid TOML"), "", None, id="invalid-toml"),
    pytest.param("Director-Dan", TextError("non-UTF-8"), "", None, id="non-utf8"),
    pytest.param("Director-Dan", ManifestDepthError("too deep"), "", None, id="too-deep"),
    pytest.param("Widget", FileNotFoundError("missing"), "/t/repo", False, id="lane-missing"),
    pytest.param("Director-Dan", {"assistants": "x"}, "", False, id="assistants-not-list"),
    pytest.param("Director-Dan", {"assistants": [{"name": "Nagatha", "agent": "integration-builder"}]}, "", False, id="no-match"),
    pytest.param("Director-Dan", {"assistants": ["Director-Dan"]}, "", False, id="entry-not-table"),
])
def test_director_seat(lane, manifest, swt, expected):
    from dan.hooks.zone_guard.director_seat import director_seat

    def read_manifest(path):
        if isinstance(manifest, Exception):
            raise manifest
        return manifest

    ctx = SimpleNamespace(LANE=lane, SWT=swt, env={"CODETEAM_MANIFEST": "/t/team.toml"},
                          manifest="/t/team.toml",
                          ports=SimpleNamespace(files=SimpleNamespace(read_manifest=read_manifest)))
    result = director_seat(ctx)
    if expected is None:
        assert not isinstance(result, bool)
        from dan.hooks.zone_guard.manifest_fault import ManifestFault
        assert isinstance(result, ManifestFault)
        assert "/t/team.toml" in result.refusal
        assert "creator" in result.refusal
        assert "\n" not in result.refusal
    else:
        assert result is expected


@pytest.mark.parametrize("words,expected", [
    pytest.param(["/abs/v2/bin/codeteam2", "status"], True, id="absolute-status"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "orc-dan", "text"], True, id="say-orc-case"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan,Bob", "text"], True, id="say-orc-bob"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "codeteam", "text"], True, id="say-codeteam"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan,Coord-hooks", "text"], False, id="say-mixed"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "all", "text"], False, id="say-all"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "link:other", "Director-Dan", "STATUS", "Orc-Dan", "text"], False, id="say-link"),
    pytest.param(["codeteam2", "say", "/t/other.toml", "general", "Director-Dan", "STATUS", "Orc-Dan", "text"], False, id="say-other-manifest"),
    pytest.param(["codeteam2", "say", "team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan", "text"], True, id="say-relative-manifest"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Coord-hooks", "STATUS", "Orc-Dan", "text"], False, id="say-other-from"),
    pytest.param(["codeteam2", "--no-wake", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan", "text", "--no-wake"], True, id="say-no-wake"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS"], False, id="say-too-short"),
    pytest.param(["codeteam2", "up"], False, id="up"),
    pytest.param(["rm", "x"], False, id="rm"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "reports", "Director-Dan", "REPORT", "sub/dir.md", "text"], False, id="report-subdirectory"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "reports", "Director-Dan", "REPORT", "today.txt", "text"], False, id="report-not-markdown"),
])
def test_director_command(words, expected):
    from dan.hooks.zone_guard.director_command import director_command
    from dan.program.hooks import LocalPorts

    manifest = {"seats": {"orchestrator": "Orc-Dan", "designer": "Designer-Dan"},
                "assistants": [{"name": "Director-Dan", "agent": "director"},
                               {"name": "Peer", "agent": "repo-designer", "external": True}]}
    ctx = SimpleNamespace(LANE="Director-Dan", manifest="/t/team.toml",
                          ports=SimpleNamespace(is_user=LocalPorts({}).is_user,
                                                files=SimpleNamespace(read_manifest=lambda path: manifest)))
    assert director_command(ctx, words, "/t") is expected


@pytest.mark.parametrize("name,expected", [
    pytest.param("TaskCreate", None, id="taskcreate"),
    pytest.param("TaskUpdate", None, id="taskupdate"),
    pytest.param("TaskGet", None, id="taskget"),
    pytest.param("mcp__other__thing", "mcp__other__thing", id="other-mcp"),
    pytest.param("WebSearch", "WebSearch", id="websearch"),
])
def test_director_refusal(name, expected):
    from dan.hooks.zone_guard.director_refusal import director_refusal

    result = director_refusal(SimpleNamespace(), name, {}, "/t")
    if expected is None:
        assert result is None
    else:
        assert isinstance(result, str)
        assert expected in result
