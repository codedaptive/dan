from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from landing_cases import ReachedEffect, assert_refusal, layout_case as layout_case

from dan.landing.approval import squash
from dan.landing.checks import command
from dan.landing.landing import assemble, merge

CASES = [
    pytest.param("inside", "app/new.py", None, id="inside"),
    pytest.param("root", "app/notes.txt", ("rule root", "*.py"), id="outside-root"),
    pytest.param("top", "other/new.py", ("rule top", "app"), id="outside-top"),
    pytest.param("output", "scratch/result.txt", ("is under an output glob",), id="output"),
    pytest.param("uncovered", "docs/notes.md", ("no root covers docs", "roots: app"), id="no-root"),
    pytest.param("no-layout", "other/new.py", None, id="no-layout"),
    pytest.param("edit", "app/old.txt", None, id="edited-outside"),
    pytest.param("move", "app/moved.txt", ("rule root", "*.py"), id="moved-outside"),
]


@pytest.mark.parametrize("kind,path,tokens", CASES + [
    pytest.param("invalid", "app/new.py", ("layout.toml at", "is not valid"), id="invalid-layout"),
])
def test_tool_check(layout_case, monkeypatch, capsys, kind, path, tokens):
    ports, team, make = layout_case
    base, _ = make(kind, path)
    ports.files.write_text(team.repo / "tao.toml", "")
    monkeypatch.setattr(command, "missing_root_files", lambda *args: [])
    monkeypatch.setattr(command, "tool_check_base", lambda *args: base)
    monkeypatch.setattr(command, "record_tool_check", Mock())
    check = Mock(side_effect=ReachedEffect)
    monkeypatch.setattr(command, "cctao_check_run", check)
    try:
        code = command.tool_check(ports, team, team.repo, "w", [])
    except ReachedEffect:
        code = None
    output = capsys.readouterr().out
    if tokens:
        assert code == 1
        assert_refusal(output, "layout.toml" if kind == "invalid" else path, tokens)
        assert output.splitlines()[-1] == "tool-check: REFUSED: the layout check failed"
        check.assert_not_called()
    else:
        assert code is None
        check.assert_called_once()


@pytest.mark.parametrize("kind,path,tokens", CASES + [
    pytest.param("advanced", "app/zone.txt", ("rule root", "*.py"), id="advanced-origin"),
])
def test_cmd_squash(layout_case, monkeypatch, capsys, kind, path, tokens):
    ports, team, make = layout_case
    make(kind, path)
    flow = ports.history
    flow.zit_lock = Mock(return_value=nullcontext())
    flow.squash_out = Mock(return_value=None)
    flow.squash = Mock(side_effect=ReachedEffect)
    flow.rework = Mock(side_effect=ReachedEffect)
    monkeypatch.setattr(squash, "existing_zone_folder", lambda *args: team.repo)
    monkeypatch.setattr(squash, "member_descriptions", lambda *args: "")
    monkeypatch.setattr(squash.landing_membership, "squash_member_subjects", lambda *args: [])
    try:
        squash.cmd_squash(ports, team, SimpleNamespace(zone="app", message=None))
        code = 0
    except SystemExit as exc:
        code = exc.code
    except ReachedEffect:
        code = None
    output = capsys.readouterr().out
    if tokens:
        assert code == 1
        assert_refusal(output, path, tokens)
        assert output.splitlines()[-1] == "squash app: REFUSED: the layout check failed"
        if kind == "advanced":
            assert "origin/only.txt" not in output
        flow.squash.assert_not_called()
        flow.rework.assert_not_called()
    else:
        assert code is None
        flow.squash.assert_called_once()


@pytest.mark.parametrize("kind,path,tokens", CASES + [
    pytest.param("own-layout", "app/new.py", ("rule top", "scratch"), id="squash-changes-layout"),
])
def test_land_under_zit_lock(layout_case, monkeypatch, capsys, kind, path, tokens):
    ports, team, make = layout_case
    _, head = make(kind, path)
    monkeypatch.setattr(merge.landing_integration, "zone_squash_commit", lambda *args: head)
    monkeypatch.setattr(merge.landing_integration, "zone_squash", lambda *args: "A")
    monkeypatch.setattr(merge.approval_verify, "check_landing_approval", Mock())
    evidence = Mock(side_effect=ReachedEffect)
    monkeypatch.setattr(merge, "add_evidence", evidence)
    ports.history.land = Mock()
    try:
        merge.land_under_zit_lock(ports, team, "A", "A", "app")
        code = 0
    except SystemExit as exc:
        code = exc.code
    except ReachedEffect:
        code = None
    output = capsys.readouterr().out
    if tokens:
        assert code == 2
        assert_refusal(output, path, tokens)
        assert "refused A: back to zone/app" in output
        assert any(kind == "REQUEST" and "A" in text and path in text for _, kind, text in team.notifications)
        evidence.assert_not_called()
        ports.history.land.assert_not_called()
    else:
        assert code is None
        evidence.assert_called_once()


def test_land_batch(layout_case, monkeypatch, capsys):
    ports, team, make = layout_case
    base, bad = make("root", "app/notes.txt")
    git = ports.git_history
    repo = str(team.repo)
    git.reset(repo, base)
    git.working(repo).files["app/good.py"] = b"good"
    git.stage(repo)
    good = git.commit(repo, "good")
    commits = {"app": bad, "web": good}
    monkeypatch.setattr(merge.landing_integration, "zone_squash_commit", lambda p, t, z: commits[z])
    monkeypatch.setattr(merge.landing_integration, "zone_squash", lambda p, t, z: {"app": "A", "web": "B"}[z])
    monkeypatch.setattr(merge.approval_verify, "check_landing_approval", Mock())
    monkeypatch.setattr(merge, "add_evidence", Mock())
    monkeypatch.setattr(merge.landing_integration, "integration_folder", lambda *args: team.repo)
    monkeypatch.setattr(merge.landing_prepare, "clean_integration_folder", Mock())
    monkeypatch.setattr(merge.landing_prepare, "integration_onto_base", Mock())
    monkeypatch.setattr(merge.moves_locks, "landing_hold_lock", lambda *args: nullcontext())
    monkeypatch.setattr(merge, "_integration", lambda *args: base)
    ports.history.land = Mock(return_value=SimpleNamespace(landed=True, position=good, resolved=[]))
    monkeypatch.setattr(assemble.folders_membership, "landing_set", lambda *args: None)
    monkeypatch.setattr(assemble, "record_positions", Mock())
    monkeypatch.setattr(assemble, "out", lambda *args: "app/good.py\n")
    monkeypatch.setattr(assemble, "recorded_positions", lambda *args: {"refs/heads/base": base})
    monkeypatch.setattr(assemble, "_save", lambda *args: {"time": "now"})
    monkeypatch.setattr(assemble.landing_membership, "landing_list", lambda *args: ["app/good.py"])
    conflicted = []
    _, record = assemble.land_batch(ports, team, ["A", "B"], conflicted, {"A": "app", "B": "web"})
    output = capsys.readouterr().out
    assert conflicted == ["A"]
    assert "waits for the next batch" not in output
    assert record["change_id"] == "B"
    assert ports.history.land.call_count == 1
