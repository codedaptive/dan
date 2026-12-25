# codechi:test zit
"""Effects that must survive retries and interrupted folder removal."""
import json
import os
import subprocess
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import changes, cut, guards, reviews
from dan.model.process import Result
from dan.program.landing import open_landing
from dan.testing.g7_marker import g7_marker
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate
from dan.zone.guard_file import GUARD_FILE


def test_review_rollback_keeps_earlier_and_concurrent_rows():
    ports = folder_case(FindingsLock=lambda team: nullcontext(), now=lambda: "now")
    team = RequestTeam(ports)
    rec = {"zone": "api", "wo": "w"}
    path = team.dir / "reviews/api.jsonl"
    ports.files.ensure_folder(path.parent)
    ports.files.write(path, "previous\n")
    with pytest.raises(SystemExit):
        with reviews.carry_review_fails(ports, team, rec, [{"review": "r", "unit": "a"}]):
            assert json.loads(ports.files.read_text(path).splitlines()[1]) == {
                **rec, "review": "r", "unit": "a", "time": "now", "findings": None}
            ports.files.append(path, "other\n")
            raise SystemExit(1)
    assert ports.files.read_text(path) == "previous\nother\n"


@pytest.mark.parametrize("name", [GUARD_FILE, "codeteam-test-guards.json"], ids=["guard-file", "old-guard-file"])
def test_guard_filters_security_and_passing_rows(name):
    tree = Path("/request")
    ports = folder_case(tree, "/git", run=Mock(return_value=SimpleNamespace(stdout="/git\n", returncode=0)))
    ports.files.write(f"/git/{name}", json.dumps({"reviews": [
        {"verdict": "PASS"}, {"verdict": "FAIL", "security": True},
        {"verdict": "FAIL", "unit": "u", "findings": [{"kind": "security"}, {"kind": "logic"}]}]}))
    assert reviews.review_fails(ports, tree) == [{"unit": "u", "review": None, "time": None,
                                                "findings": [{"kind": "logic", "where": None, "reason": None}]}]


def test_clone_only_build_outputs_once():
    ports = folder_case("/zone", "/request", source_mtimes=Mock())
    for name in ("DerivedData", "cargo-target", "target"):
        ports.files.ensure_folder("/zone/" + name)
        ports.files.write(f"/zone/{name}/binary", b"\xff")
    zone, request = Path("/zone"), Path("/request")
    cut.clone_build_output(ports, zone, request)
    ports.files.write("/request/DerivedData/binary", b"work")
    cut.clone_build_output(ports, zone, request)
    ports.source_mtimes.assert_called_once_with(zone, request)
    assert ports.files.read_bytes("/zone/DerivedData/binary") == b"\xff"
    assert ports.files.read_bytes("/request/DerivedData/binary") == b"work"
    assert ports.files.read_bytes("/request/cargo-target/binary") == b"\xff"
    assert not ports.files.exists("/request/target")


def test_binary_diff_tracks_sparse_untracked_files():
    ports = folder_case()
    team = RequestTeam(ports)

    history = ports.git_history
    history.init("/work")
    files = history.working("/work").files
    files.update({"app/tracked": b"base", "other/tracked": b"base"})
    history.stage("/work")
    history.commit("/work", "base")
    files.update({"app/tracked": b"\0binary", "other/tracked": b"omitted", "app/staged": b"staged"})
    history.stage("/work")
    files.update({"app/new file": b"new", "other/untracked": b"omitted"})
    path = changes.save_unsaved_diff(ports, team, {"wo": "w", "tree": "/work", "paths": ["app"]})
    assert path == team.dir / "discarded/w-19700101T000140Z.diff"
    patch = ports.files.read_bytes(path)
    assert b"GIT binary patch" in patch and b"app/tracked" in patch
    assert b"app/staged" in patch and b"+staged" in patch
    assert b"app/new file" in patch and b"+new" in patch
    assert b"other/" not in patch and b"omitted" not in patch


@pytest.mark.parametrize("literal_env", [None, "1"], ids=["env-absent", "env-on"])
@pytest.mark.parametrize("target,siblings", [
    pytest.param(":req", ("req", ":reqx"), id="colon"),
    pytest.param("[slug]", ("s", "[slug]x"), id="brackets"),
])
def test_save_unsaved_diff_literal_paths(tmp_path, monkeypatch, target, siblings, literal_env):
    for key in tuple(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    for name in (target, *siblings):
        (repo / name).mkdir()
        (repo / name / "tracked").write_text("base\n")
    subprocess.run(["git", "add", "--all"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "base"], cwd=repo, check=True)
    for name in (target, *siblings):
        (repo / name / "tracked").write_text(f"edited {name}\n")
        (repo / name / "new").write_text(f"new {name}\n")
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    if literal_env is None:
        ports.git_history.env.pop("GIT_LITERAL_PATHSPECS", None)
    else:
        ports.git_history.env["GIT_LITERAL_PATHSPECS"] = literal_env
    saved = changes.save_unsaved_diff(ports, SimpleNamespace(dir=tmp_path / "land"),
                                      {"wo": "w", "tree": str(repo), "paths": [target]})
    for name in siblings:
        assert (repo / name / "tracked").read_text() == f"edited {name}\n"
        assert (repo / name / "new").read_text() == f"new {name}\n"
    patch = saved.read_text()
    assert {line for line in patch.splitlines() if line.startswith("diff --git ")} == {
        f"diff --git a/{target}/tracked b/{target}/tracked",
        f"diff --git a/{target}/new b/{target}/new",
    }
    assert f"+edited {target}\n" in patch
    assert f"+new {target}\n" in patch


def test_cwd_ignores_self_and_sibling_prefix():
    ports = folder_case("/work", pid=11)
    ports.proc.programs["lsof"] = lambda call: (0, Result(0, b"p11\nn/work\np12\nn/work-2\np13\nn/work/a\n"))
    assert changes.live_cwd_pid(ports, Path("/work")) == 13


@pytest.mark.parametrize("state,exit_code", [("none", None), ("live", 5), ("dead", None)])
def test_orchestrator_batch_requires_pending_g7(state, exit_code):
    ports = folder_case(zone_coordinator=lambda team, zone: "orc")
    team = RequestTeam(ports)
    ports.env["CODETEAM_SESSION"] = "orc"
    marker = {} if state == "none" else g7_marker(ports, state)
    ports.files.write(team.dir / guards.LANDING_FILE, json.dumps(marker))
    code = None
    try:
        guards.require_seat(ports, team, "land-change", batch=True)
    except SystemExit as exc:
        code = exc.code
    assert code == exit_code


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, changes, 'git')
    isolate(monkeypatch, cut, 'now')
    isolate(monkeypatch, reviews, 'FindingsLock', 'now', 'run')


@pytest.mark.parametrize("who", [None, "", "Builder-X", "Orc-Custom", "orc", "Coord-land", "Kong"])
@pytest.mark.parametrize("command,batch", [("land-change", True), ("land-change", False), ("land-verdict", False)])
def test_session_grants_apply_only_to_the_named_integrator_or_pending_batch(who, command, batch, capsys):
    ports = folder_case(zone_coordinator=lambda team, zone: "Orc-Custom")
    team = RequestTeam(ports)
    team.m["assistants"] = [{"agent": "integration-builder", "name": "Builder-X"}]
    if who is not None:
        ports.env["CODETEAM_SESSION"] = who
    path = team.dir / guards.LANDING_FILE
    ports.files.write_text(path, "{}")
    if not who or who == "Builder-X" or (who == "Orc-Custom" and batch):
        guards.require_seat(ports, team, command, batch=batch)
        assert not capsys.readouterr().err
    else:
        with pytest.raises(SystemExit) as refusal:
            guards.require_seat(ports, team, command, batch=batch)
        assert refusal.value.code == 5 and "Builder-X" in capsys.readouterr().err
    assert ports.files.read_text(path) == "{}"
