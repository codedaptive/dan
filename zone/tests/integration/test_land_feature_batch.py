import json
import os
import subprocess
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import dan.landing.landing.merge as merge
from dan.landing.approval.storage import save_approval
from dan.landing.checks.g7 import cmd_g7_run
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE, RETIRED_SETS_DIR, SETS_FILE
from dan.landing.landing.change import cmd_land_change
from dan.landing.landing.drain import cmd_drain_check
from dan.landing.landing.returning_partners import returning_partners
from dan.landing.landing.verdict import cmd_land_verdict
from dan.landing.shared.records import save_record
from dan.paths.env_prefix import env_prefix
from dan.paths.landing import PUBLISHED_FILE
from dan.program.landing import open_landing
from test_landing_backout_record import _batch, _git
from tests.unit.landing_cases import landing_case  # noqa: F401

IDS = {name: letter * 32 for name, letter in zip("abcd", "nmlk")}
NAMED_B = ("ready", "unready", "withdrawn", "unapproved-producer", "published-producer", "withdrawn-child")
FeatureView = namedtuple("FeatureView", "ok parent children parent_ready")


def _children(scenario=None):
    return tuple(
        SimpleNamespace(
            id=f"wo-{name}", group=name.upper(), dependencies=deps, cleanup_pending=False,
            state="withdrawn" if (scenario, name) in (("withdrawn", "a"), ("withdrawn-child", "c")) else "closed",
            unmet_dependencies=("wo-a",) if (scenario, name) == ("withdrawn", "b") else (),
        )
        for name, deps in (("a", ()), ("b", ("wo-a",)), ("c", ()), ("d", ("wo-b",)))
        if name != "c" or scenario in (None, "withdrawn-child")
    )


@pytest.mark.parametrize(
    "scenario, expected",
    [
        pytest.param("unready", [], id="approved-feature-not-ready"),
        pytest.param("ready", ["a", "b", "d"], id="ready-feature-producer-first"),
        pytest.param("standalone", ["a", "b", "c"], id="three-independent-squashes"),
        pytest.param("mixed", ["c"], id="standalone-bypasses-unready-feature"),
        pytest.param("withdrawn", [], id="withdrawn-producer-blocks-consumer"),
        pytest.param("unapproved-producer", [], id="producer-commits-in-consumer-are-not-its-squash"),
        pytest.param("published-producer", ["b", "d"], id="published-producer-is-not-awaited"),
        pytest.param("withdrawn-child", ["a", "b", "d"], id="withdrawn-child-is-not-awaited"),
        pytest.param("conflicted-child", ["c", "a"], id="conflict-takes-its-consumers"),
        pytest.param("skipped-child", ["c"], id="skipped-child-holds-whole-feature"),
    ],
)
def test_land_change_feature_batch(tmp_path, monkeypatch, capsys, scenario, expected):
    ports, team, repo, folder, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    _git(repo, "worktree", "remove", str(folder))
    base = _git(repo, "rev-parse", "main")
    team.notify = Mock()
    ports.features = SimpleNamespace(feature=lambda parent: FeatureView(
        True, parent, _children(scenario), scenario not in ("unready", "mixed", "withdrawn")))
    names = {"standalone": "abc", "mixed": "abcd", "conflicted-child": "abcd", "skipped-child": "abcd"}.get(
        scenario, "abd")
    unapproved = "a" if scenario in ("unapproved-producer", "published-producer") else ""
    written = {name: [name.upper()] for name in names}
    if scenario == "conflicted-child":
        written["c"].append("B")
    for name in reversed(names):
        _git(repo, "checkout", "-q", "-b", f"source-{name}", "main")
        for file in written[name]:
            (repo / file).write_text(f"change {name}\n")
            _git(repo, "add", file)
        message = f"request {name}\n\nWuji-Request: rwt-wo-{name}"
        if (scenario, name) == ("unapproved-producer", "b"):
            message += "\nWuji-Request: rwt-wo-a"
        _git(repo, "commit", "-q", "-m", message)
        source = _git(repo, "rev-parse", "HEAD")
        tree = _git(repo, "rev-parse", "HEAD^{tree}")
        commit = _git(repo, "commit-tree", tree, "-p", base, "-m",
                      f"squash {name}\n\nWuji-Change-Id: {IDS[name]}\n"
                      f"Wuji-Zone: {name.upper()}\nWuji-Squash-Of: {source}")
        rec = {"wo": f"wo-{name}", "zone": name.upper()}
        if scenario != "standalone" and name != "c":
            rec["parent"] = "feature-p"
        team.save_wo(rec)
        if (scenario, name) != ("published-producer", "a"):
            _git(repo, "update-ref", f"refs/wuji/squash/{name.upper()}", commit)
        if name != unapproved:
            save_approval(ports, team, name.upper(), commit, "review", None)
    _git(repo, "checkout", "-q", "main")
    if scenario == "published-producer":
        row = {"time": "2026-12-29T00:00:00+00:00", "commit": base, "landed": base, "change_id": "p" * 32,
               "zone": "A", "wos": ["wo-a"]}
        (team.dir / PUBLISHED_FILE).write_text(json.dumps(row) + "\n")
    if scenario == "skipped-child":
        land = merge.land_under_zit_lock

        def skip(ports, team, change, change_id, zone):
            if change_id == IDS["b"]:
                raise SystemExit(5)
            return land(ports, team, change, change_id, zone)

        monkeypatch.setattr(merge, "land_under_zit_lock", skip)
    ensure_ccwuji_repo(ports, team)

    try:
        cmd_land_change(ports, team, SimpleNamespace(change=IDS["b"] if scenario in NAMED_B else None))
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
        assert set(landed) == {IDS[name] for name in expected} and len(landed) == 3
    else:
        assert landed == [IDS[name] for name in expected]
    if len(expected) > 1:
        assert f"batch: {len(expected)} squashes wait for one verdict" in capsys.readouterr().out
    content = {file: f"change {name}" for name in expected for file in written[name]}
    for name in names:
        assert _git(repo, "show", f"refs/heads/integration:{name.upper()}") == content.get(name.upper(), "base")
    if len(expected) > 1:
        runs = []

        def prove(root, *, level, base, env):
            command = " && ".join(f'test "$(cat {file})" = "{text}"' for file, text in content.items())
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
        assert runs == [(team.root / INTEGRATION_FOLDER, "rit", base, 0)]
        proven = json.loads(record_file.read_text())
        assert proven["g7_tested"] == _git(repo, "rev-parse", "refs/heads/integration")
        assert proven["result_ids"] == ["combined-result"]


@pytest.mark.parametrize("members", [pytest.param(("a", "b"), id="joined-named-set-published")])
def test_land_change_joined_set_drains_after_publication(tmp_path, monkeypatch, capsys, members):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)

    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / ".git/info/exclude").write_text(".ccting/\n")
    remote = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", "-q", str(remote))
    _git(repo, "remote", "add", "origin", str(remote))
    for name in members:
        (repo / name.upper()).write_text("base\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "push", "-q", "origin", "main")
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "branch", "integration")
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
        '[land]\nenabled = true\nv55 = true\nseed_index = false\njin = 0\ncheck = ""\nnotify = "true"\n'
        + ''.join(f'[[lanes]]\nname = "{name.upper()}"\npath = "{name.upper()}"\n' for name in members)
    )
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    find_tool = ports.find_tool
    monkeypatch.setattr(ports, "find_tool", lambda name: (None, []) if name == "ccting" else find_tool(name))
    team = ports.team(manifest)
    record = {"named": "2026-12-29T00:00:00+00:00", "members": [
        {"zone": name.upper(), "wo": f"wo-{name}"} for name in members
    ]}
    save_record(ports, team.dir / SETS_FILE, {"pair": record})
    for name in members:
        zone = name.upper()
        _git(repo, "checkout", "-q", "-b", f"zone/{zone}", "main")
        (repo / zone).write_text(f"change {name}\n")
        _git(repo, "add", zone)
        _git(repo, "commit", "-q", "-m", f"recut\n\nWuji-Request: rwt-recut-{name}")
        source = _git(repo, "rev-parse", "HEAD")
        tree = _git(repo, "rev-parse", "HEAD^{tree}")
        team.save_wo({"wo": f"wo-{name}", "zone": zone, "workspace": f"rwt-wo-{name}",
                      "joined": "2026-12-29T00:00:00+00:00", "joined_tip": source})
        commit = _git(repo, "commit-tree", tree, "-p", base, "-m",
                      f"squash {name}\n\nWuji-Change-Id: {IDS[name]}\n"
                      f"Wuji-Zone: {zone}\nWuji-Squash-Of: {source}")
        _git(repo, "update-ref", f"refs/wuji/squash/{zone}", commit)
        save_approval(ports, team, zone, commit, "review", None)
    _git(repo, "checkout", "-q", "main")
    ensure_ccwuji_repo(ports, team)
    save_record(ports, team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base, "refs/heads/integration": base}})
    capsys.readouterr()
    with pytest.raises(SystemExit) as open_drain:
        cmd_drain_check(ports, team, SimpleNamespace(json=True))
    assert open_drain.value.code == 3
    assert {"kind": "set", "name": "pair", "zone": None} in json.loads(capsys.readouterr().out.splitlines()[-1])["open"]

    cmd_land_change(ports, team, SimpleNamespace(change=None))
    landing = json.loads((team.dir / LANDING_FILE).read_text())
    assert landing["ended_sets"] == ["pair"]
    assert [member["v55_set"] for member in landing["batch"]] == ["pair", "pair"]
    assert json.loads((team.dir / SETS_FILE).read_text()) == {}
    assert json.loads((team.dir / RETIRED_SETS_DIR / "pair.retired.json").read_text()) == record
    _git(repo, "checkout", "--detach", "main")
    cmd_land_verdict(ports, team, SimpleNamespace(change=None, verdict="pass", failure=None))
    assert _git(repo, "rev-parse", "main") == _git(repo, "rev-parse", "integration")
    rows = [json.loads(line) for line in (team.dir / PUBLISHED_FILE).read_text().splitlines()]
    assert {row["change_id"] for row in rows} == {IDS[name] for name in members}
    capsys.readouterr()
    cmd_drain_check(ports, team, SimpleNamespace(json=True))
    assert json.loads(capsys.readouterr().out.splitlines()[-1]) == {"open": []}


@pytest.mark.parametrize(
    "failed,expected",
    [("a", {"b": ["a"], "d": ["b"]}), ("b", {"d": ["b"]}), ("c", {})],
    ids=["producer", "middle", "independent"],
)
def test_returning_partners_takes_feature_consumers(landing_case, failed, expected):
    ports, team = landing_case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.update_ref(repo, "refs/heads/main", git.commit(repo, "base", allow_empty=True))
    ports.features = SimpleNamespace(feature=lambda parent: FeatureView(True, parent, _children(), True))
    members = [{"change_id": name, "zone": name.upper(), "commit": name} for name in "abcd"]
    carried = {name: {f"wo-{name}": "feature-p"} for name in "abcd"}

    assert returning_partners(ports, team, members, {failed}, carried) == expected
