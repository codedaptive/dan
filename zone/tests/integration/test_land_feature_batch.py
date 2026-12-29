import json
from types import SimpleNamespace

import pytest

from dan.landing.approval.storage import save_approval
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
        children=children, parent_ready=scenario == "ready"))
    names = "abc" if scenario == "standalone" else "abcd" if scenario == "mixed" else "abd"
    ids = {name: name * 32 for name in names}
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
    ensure_ccwuji_repo(ports, team)

    try:
        cmd_land_change(ports, team, SimpleNamespace(change=ids["b"] if scenario in ("ready", "unready") else None))
    except SystemExit as error:
        if scenario != "unready":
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
