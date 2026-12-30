# codechi:test zit
"""A manual integration back-out must not leave stale members in a waiting batch."""
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import dan.landing.landing.batch as batch
import dan.landing.landing.documentation as documentation
import dan.landing.landing.merge as merge
import dan.landing.landing.waiting as waiting
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.land_files import LANDING_FILE, POSITIONS_FILE, RETIRED_SETS_DIR, SETS_FILE
from dan.landing.landing.assemble import add_to_landed
from dan.landing.landing.require_intact import require_intact
from dan.landing.landing.verdict import cmd_land_verdict
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing


def _git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


def _batch(tmp_path, monkeypatch, keep, jin=True):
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
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.invalid")
    (repo / ".git/info/exclude").write_text(".ccting/\n")
    for change in "ABCDEFGH":
        (repo / change).write_text("base")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "checkout", "-q", "-b", "integration")
    changes = "ABCDEFGH"
    members = []
    for change in changes:
        (repo / change).write_text(change)
        _git(repo, "add", change)
        _git(repo, "commit", "-q", "-m", change)
        position = _git(repo, "rev-parse", "HEAD")
        members.append({"change_id": change, "commit": position, "zone": change, "position": position, "changed": [change]})
    _git(repo, "checkout", "-q", "main")
    _git(repo, "update-ref", "refs/heads/integration", members[keep - 1]["position"] if keep else base)
    folder = tmp_path / "integration"
    _git(repo, "worktree", "add", "-q", str(folder), "integration")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\nseed_index = false\n'
                        + ('jin = 2\n' if jin else '')
                        + ''.join(f'[[lanes]]\nname = "{c}"\npath = "{c}"\n' for c in changes))
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    find_tool = ports.find_tool
    monkeypatch.setattr(ports, "find_tool", lambda name: (None, []) if name == "ccting" else find_tool(name))
    team = ports.team(manifest)
    record = {"base": base, "position": members[-1]["position"], "batch": members, "changed": list(changes), "time": "then"}
    record_file = team.dir / LANDING_FILE
    record_file.write_text(json.dumps(record))
    return ports, team, repo, folder, record_file, record


@pytest.mark.parametrize("case", ["back-out-six", "live-g7-all-gone", "all-gone"])
def test_land_change_relands_backed_out_batch(tmp_path, monkeypatch, capsys, case):
    ports, team, repo, folder, record_file, record = _batch(tmp_path, monkeypatch, 2 if case == "back-out-six" else 0)
    if case == "live-g7-all-gone":
        record.update(g7_started="then", g7_pid=os.getpid())
        record_file.write_text(json.dumps(record))
    if case == "back-out-six":
        monkeypatch.setattr(batch, "batch_queue", lambda ports, team: {c: c for c in "ABCDEFGH"})

        def land(ports, team, change, revision, zone):
            (folder / change).write_text(change)
            _git(folder, "add", change)
            _git(folder, "commit", "-q", "-m", f"reland {change}")
            position = _git(folder, "rev-parse", "HEAD")
            return folder, position, SimpleNamespace(landed=True, position=position, resolved=[])

        monkeypatch.setattr(merge, "land_under_zit_lock", land)
        monkeypatch.setattr(waiting, "stamp_in_landing", lambda *args: None)
        monkeypatch.setattr(documentation, "comment_only_squash", lambda *args: False)
    exit_code = 0
    result = None
    try:
        result = add_to_landed(ports, team, "land-change", None, json.loads(record_file.read_text()))
    except SystemExit as error:
        exit_code = error.code
    if case == "live-g7-all-gone":
        assert exit_code == 5
        assert f"land-change: G7 started at then (g7-run pid {os.getpid()})" in capsys.readouterr().err
        assert json.loads(record_file.read_text()) == record
    elif case == "all-gone":
        assert exit_code == 0
        assert result is False
        assert not record_file.exists()
    else:
        assert exit_code == 0
        landed = json.loads(record_file.read_text())["batch"]
        assert [member["change_id"] for member in landed] == list("ABCDEFGH")
        assert [_git(folder, "log", "-1", "--format=%s", member["position"]) for member in landed[2:]] == [
            "reland C", "reland D", "reland E", "reland F", "reland G", "reland H"
        ]
        for member in landed:
            assert subprocess.run(["git", "merge-base", "--is-ancestor", member["position"], "refs/heads/integration"],
                                  cwd=repo, check=False).returncode == 0
        assert "batch: 8 squashes wait for one verdict: A B C D E F G H" in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("case", ["back-out-six", "pass-twice-no-jin", "live-g7"])
def test_land_verdict_refuses_backed_out_batch(tmp_path, monkeypatch, capsys, case):
    ports, team, repo, _, record_file, record = _batch(tmp_path, monkeypatch, 2, jin=case != "pass-twice-no-jin")
    if case == "pass-twice-no-jin":
        _git(repo, "config", "codeteam.publishPush", "false")
        ensure_ccwuji_repo(ports, team)
        (team.dir / POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": record["base"]}}))
        record.update(g7=[{"name": "zit", "cmd": "true"}], g7_failed=[], g7_tested=record["position"])
    elif case == "live-g7":
        record.update(g7_started="then", g7_pid=os.getpid())
    record_file.write_text(json.dumps(record))
    exit_codes = []
    for _ in range(2 if case == "pass-twice-no-jin" else 1):
        try:
            cmd_land_verdict(ports, team, SimpleNamespace(change=None, verdict="pass", failure=None))
        except SystemExit as error:
            exit_codes.append(error.code)
        else:
            exit_codes.append(0)
    assert exit_codes == ([5, 5] if case == "pass-twice-no-jin" else [5])
    assert "C D E F G H" in capsys.readouterr().err
    assert _git(repo, "rev-parse", "refs/heads/main") == record["base"]
    if case == "live-g7":
        assert json.loads(record_file.read_text()) == record
    else:
        assert [m["change_id"] for m in json.loads(record_file.read_text())["batch"]] == ["A", "B"]


@pytest.mark.parametrize("caller", ["verdict", "add"])
@pytest.mark.parametrize("check", ["restored", "ended-sets", "kept"])
def test_backout_restores_ended_sets(tmp_path, monkeypatch, caller, check):
    ports, team, _, _, record_file, record = _batch(tmp_path, monkeypatch, 2)
    record["batch"][0]["v55_set"] = "kept"
    record["batch"][2]["v55_set"] = "dropped"
    record["ended_sets"] = ["kept", "dropped"]
    record_file.write_text(json.dumps(record))
    retired = team.dir / RETIRED_SETS_DIR
    retired.mkdir(parents=True, exist_ok=True)
    kept = {"named": "then", "members": [{"zone": "A", "wo": "wo-A"}]}
    dropped = {"named": "then", "members": [{"zone": "C", "wo": "wo-C"}]}
    (retired / "kept.retired.json").write_text(json.dumps(kept))
    (retired / "dropped.retired.json").write_text(json.dumps(dropped))
    (team.dir / SETS_FILE).write_text("{}")

    with pytest.raises(SystemExit) as failure:
        if caller == "verdict":
            require_intact(ports, team, "land-verdict", record)
        else:
            add_to_landed(ports, team, "land-change", "named", record)
    assert failure.value.code == 5
    if check == "restored":
        assert json.loads((team.dir / SETS_FILE).read_text()) == {"dropped": dropped}
        assert not (retired / "dropped.retired.json").exists()
    elif check == "ended-sets":
        assert json.loads(record_file.read_text())["ended_sets"] == ["kept"]
    else:
        assert json.loads((retired / "kept.retired.json").read_text()) == kept
        assert "kept" not in json.loads((team.dir / SETS_FILE).read_text())
