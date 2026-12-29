import json
import subprocess
from types import SimpleNamespace

import pytest

from dan.landing.approval.storage import save_approval
from dan.landing.checks.g7 import cmd_g7_run
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.landing.change import cmd_land_change
from test_landing_backout_record import _batch, _git


@pytest.mark.parametrize(
    "scenario, expected",
    [
        pytest.param("unready", [], id="approved-feature-not-ready"),
        pytest.param("ready", ["a", "b", "d"], id="ready-feature-producer-first"),
        pytest.param("standalone", ["a", "b", "c"], id="three-independent-squashes"),
        pytest.param("mixed", ["c"], id="standalone-bypasses-unready-feature"),
        pytest.param("withdrawn", [], id="withdrawn-producer-blocks-consumer"),
    ],
)
def test_land_change_feature_batch(tmp_path, monkeypatch, capsys, scenario, expected):
    ports, team, repo, folder, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    _git(repo, "worktree", "remove", str(folder))
    base = _git(repo, "rev-parse", "main")
    children = tuple(
        SimpleNamespace(id=f"wo-{name}", group=name.upper(), state="joined", dependencies=deps,
                        unmet_dependencies=(), cleanup_pending=False)
        for name, deps in (("a", ()), ("b", ("wo-a",)), ("d", ("wo-b",)))
    )
    ports.features = SimpleNamespace(feature=lambda parent: SimpleNamespace(
        children=children, parent_ready=scenario in ("ready", "withdrawn")))
    names = "abc" if scenario == "standalone" else "abcd" if scenario == "mixed" else "abd"
    ids = {name: letter * 32 for name, letter in zip("abcd", "klmn")}
    for name in reversed(names):
        _git(repo, "checkout", "-q", "-b", f"source-{name}", "main")
        (repo / name.upper()).write_text(f"change {name}\n")
        _git(repo, "add", name.upper())
        _git(repo, "commit", "-q", "-m", f"request {name}\n\nWuji-Request: rwt-wo-{name}")
        source = _git(repo, "rev-parse", "HEAD")
        tree = _git(repo, "rev-parse", "HEAD^{tree}")
        commit = _git(repo, "commit-tree", tree, "-p", base, "-m",
                      f"squash {name}\n\nWuji-Change-Id: {ids[name]}\n"
                      f"Wuji-Zone: {name.upper()}\nWuji-Squash-Of: {source}")
        _git(repo, "update-ref", f"refs/wuji/squash/{name.upper()}", commit)
        rec = {"wo": f"wo-{name}", "zone": name.upper()}
        if scenario != "standalone" and name != "c":
            rec["parent"] = "feature-p"
        team.save_wo(rec)
        save_approval(ports, team, name.upper(), commit, "review", None)
    _git(repo, "checkout", "-q", "main")
    if scenario == "withdrawn":
        _git(repo, "update-ref", "-d", "refs/wuji/squash/A")
    ensure_ccwuji_repo(ports, team)

    try:
        cmd_land_change(ports, team, SimpleNamespace(
            change=ids["b"] if scenario in ("ready", "unready", "withdrawn") else None))
    except SystemExit as error:
        if expected:
            raise
        assert error.code == 5

    if not expected:
        assert not record_file.exists()
        assert _git(repo, "rev-parse", "refs/heads/integration") == base
        return
    record = json.loads(record_file.read_text())
    members = record.get("batch", [record])
    landed = [member["change_id"] for member in members]
    if scenario == "standalone":
        assert set(landed) == {ids[name] for name in expected} and len(landed) == 3
    else:
        assert landed == [ids[name] for name in expected]
    if len(expected) > 1:
        assert f"batch: {len(expected)} squashes wait for one verdict" in capsys.readouterr().out
    for name in names:
        assert _git(repo, "show", f"refs/heads/integration:{name.upper()}") == (
            f"change {name}" if name in expected else "base"
        )
    if len(expected) > 1:
        runs = []

        def prove(root, *, level, base, env):
            command = " && ".join(f'test "$(cat {name.upper()})" = "change {name}"' for name in expected)
            result = subprocess.run(["/bin/sh", "-c", command], cwd=root, capture_output=True)
            runs.append((root, level, base, result.returncode))
            return {"exit": result.returncode, "inventory": 1, "answered": 1, "ran": 1, "remaining": 0,
                    "tests": [{"test": "combined", "result_id": "combined-result", "outcome":
                               "pass" if result.returncode == 0 else "fail", "seconds": 0,
                               "answered": True, "disputed": False}],
                    "refusal": None, "findings": [], "feedback": []}

        ports.jin = SimpleNamespace(prove=prove)
        with pytest.raises(SystemExit) as done:
            cmd_g7_run(ports, team, None)
        assert done.value.code == 0
        assert runs == [(team.root / "integration", "rit", base, 0)]
        proven = json.loads(record_file.read_text())
        assert proven["g7_tested"] == _git(repo, "rev-parse", "refs/heads/integration")
        assert proven["result_ids"] == ["combined-result"]
