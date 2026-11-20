"""Batch landing and failure isolation through the real jj repository."""

import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import Mock

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
LANE_TESTS = {"app": "echo app", "web": "echo web", "api": "echo api", "lib": "echo lib"}
_spec = importlib.util.spec_from_file_location(
    "batch_real_jj_helpers", ROOT / "zone/tests/validation/test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)


def invoke(cl, manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.fixture
def batch(tmp_path, monkeypatch, request):
    request.addfinalizer(lambda: shutil.rmtree(tmp_path))
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    loader = importlib.machinery.SourceFileLoader("batch_codeteam_land", str(ROOT / "bin/codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    cl = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, loader.name, cl)
    loader.exec_module(cl)

    box = _real.Sandbox(tmp_path)
    box.git("init", "--bare", "-b", "main", str(box.remote), cwd=tmp_path)
    box.git("init", "-b", "main", str(box.repo), cwd=tmp_path)
    for zone in ("app", "web", "api", "lib"):
        path = box.repo / zone / "seed.py"
        path.parent.mkdir()
        path.write_text("VALUE = 'seed'\n")
    (box.repo / "lib" / "test_lib.py").write_text("def test_lib():\n    assert True\n")
    box.git("add", ".")
    box.git("commit", "-m", "seed")
    box.git("remote", "add", "origin", str(box.remote))
    box.git("push", "-u", "origin", "main")

    manifest = tmp_path / "team.toml"
    lanes = "".join(f'[[lanes]]\nname = "{z}"\npath = "{z}"\ndeps = []\ntest = "{command}"\n'
                    for z, command in LANE_TESTS.items())
    manifest.write_text(f'repo = "{box.repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[[assistants]]\nname = "Nagatha"\n[land]\nv55 = true\nseed_index = false\n' + lanes)
    team = cl.Team(manifest)
    team.notify = Mock()
    monkeypatch.setattr(cl, "Team", lambda *args, **kwargs: team)
    box.config = cl.jj_config(team)
    monkeypatch.setenv("JJ_CONFIG", str(box.config))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(box.config.parent / cl.codeteam_jj.CONFIG_HOME))
    cl.ensure_jj_repo(team, box.config)
    box.jj("bookmark", "create", "integration", "-r", "main")
    (team.root / "zwt").mkdir(parents=True)
    changes = []
    for index, zone in enumerate(("app", "web", "api"), 1):
        folder = team.root / "zwt" / zone
        box.jj("bookmark", "create", f"zone/{zone}", "-r", "main")
        cl.codeteam_jj.add_zone_folder(box.repo, folder, f"zwt-{zone}", f"zone/{zone}", [zone], config=box.config)
        (folder / zone / "value.py").write_text(f"VALUE = '{zone} landed'\n")
        _real._record(box, folder, f"zone/{zone}", f"{zone} work")
        made = cl.codeteam_jj.squash(box.repo, folder, "main", f"zone/{zone}", f"squash {zone}", config=box.config)
        with monkeypatch.context() as clock:
            clock.setattr(cl, "now", lambda: f"2026-01-0{index}T00:00:00+00:00")
            assert invoke(cl, manifest, "approve", made.change_id, made.commit_id) == 0
        changes.append(made)
    cl.record_positions(team, {"refs/heads/main": box.commit_id("main"),
                               "refs/heads/integration": box.commit_id("integration")}, "fixture")
    return cl, team, box, manifest, changes


@pytest.mark.parametrize("option", [(), ("--all",)], ids=["implicit", "all"])
def test_batch_failure_publishes_only_unaffected_members(batch, capsys, option):
    cl, team, box, manifest, changes = batch
    ids = [change.change_id for change in changes]
    capsys.readouterr()
    assert invoke(cl, manifest, "land-change", *option) == 0
    output = capsys.readouterr().out
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert [member["change_id"] for member in record["batch"]] == ids
    assert [member["zone"] for member in record["batch"]] == ["app", "web", "api"]
    assert [member["changed"] for member in record["batch"]] == [["app/value.py"], ["web/value.py"], ["api/value.py"]]
    assert set(record["changed"]) == {"app/value.py", "web/value.py", "api/value.py"}
    expected_g7 = [
        {"step": f"tests {zone} (its lane's test)",
         "command": f"( export GROUP=integration CODETEAM_TEST_GROUP=integration; {ROOT / 'bin/zone-tool'} "
                    f"job submit --class land --wait 0 --key 'lane {zone} test-group=integration' -- "
                    f"sh -c '{LANE_TESTS[zone]}'\n)"}
        for zone in ("app", "web", "api")
    ]
    assert len(record["g7"]) == 3
    assert {tuple(sorted(step.items())) for step in record["g7"]} == {
        tuple(sorted(step.items())) for step in expected_g7
    }
    assert sum(line.startswith("G7:") for line in output.splitlines()) == 1
    assert box.commit_id("integration") == record["position"]
    old_positions = [member["position"] for member in record["batch"]]
    team.notify.reset_mock()
    capsys.readouterr()

    assert invoke(cl, manifest, "land-verdict", "fail", "--failure", "web/value.py:1 boom") == 0
    output = capsys.readouterr().out
    requests = [call.args for call in team.notify.call_args_list if call.args[1] == "REQUEST" and call.args[0].startswith("Coord-")]
    assert len(requests) == 1
    assert requests[0][0] == "Coord-web"
    assert ids[1] in requests[0][2] and "web/value.py:1 boom" in requests[0][2]
    assert not any(line.startswith("G7:") for line in output.splitlines())
    assert not any(line.startswith("batch:") for line in output.splitlines())
    rows = [json.loads(line) for line in (team.dir / "v55-published.jsonl").read_text().splitlines()]
    assert [row["change_id"] for row in rows] == [ids[0], ids[2]]
    target = box.commit_id("main")
    assert [row["commit"] for row in rows] == [target, target]
    assert target == box.commit_id("integration")
    assert box.git("show", "main:app/value.py") == "VALUE = 'app landed'"
    assert box.git("ls-tree", "--name-only", "main", "web/value.py") == ""
    assert box.git("show", "main:api/value.py") == "VALUE = 'api landed'"
    outside = box.jj("log", "--no-graph", "-r", "merges() ~ ::integration", "-T", 'description ++ "\\n"')
    assert not any(f"land {change_id}" in outside for change_id in ids)
    visible = box.jj("log", "--no-graph", "-r", "all() ~ ::integration", "-T", 'commit_id ++ "\\n"').splitlines()
    assert not set(old_positions).intersection(visible)
    assert not (team.dir / "v55-landing.json").exists()


def test_batch_review_requests_read_each_members_squash(batch, capsys):
    cl, team, box, manifest, changes = batch
    assert cl.owners(team) == ["Nagatha"]
    capsys.readouterr()
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    last_position = record["batch"][2]["position"]
    team.notify.reset_mock()
    assert invoke(cl, manifest, "land-verdict", "pass") == 0
    requests = [call.args[2] for call in team.notify.call_args_list
                if call.args[0] == "Nagatha" and call.args[1] == "REQUEST"]
    assert len(requests) == 3
    for request, change, zone in zip(requests, changes, ("app", "web", "api")):
        assert change.change_id in request
        assert f"diff {change.commit_id}^ {change.commit_id}" in request
        assert set(box.git("diff", "--name-only", f"{change.commit_id}^", change.commit_id).splitlines()) == {
            f"{zone}/value.py"
        }
    assert all(f"diff {last_position}^" not in request for request in requests[:2])


def test_one_waiting_squash_keeps_single_record_shape(batch, capsys):
    cl, team, box, manifest, changes = batch
    for change in changes[1:]:
        (team.dir / "approvals" / f"{change.change_id}.json").unlink()
    capsys.readouterr()
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert set(record) == {"change_id", "commit", "zone", "position", "base", "changed", "time", "g7"}
    assert record["change_id"] == changes[0].change_id
    assert record["commit"] == changes[0].commit_id
    assert record["zone"] == "app"
    assert record["changed"] == ["app/value.py"]
    assert record["position"] == box.commit_id("integration")
    assert record["base"] == box.commit_id("main")


def test_unowned_failure_sends_back_the_squash_on_its_stack(batch, capsys):
    cl, team, box, manifest, changes = batch
    ids = [change.change_id for change in changes]
    old_base = box.commit_id("main")
    capsys.readouterr()
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert [member["change_id"] for member in record["batch"]] == ids
    old_positions = [member["position"] for member in record["batch"]]
    folder = team.root / cl.INTEGRATION_FOLDER
    assert not (folder / ".codegraph").exists()
    team.notify.reset_mock()
    capsys.readouterr()

    assert invoke(cl, manifest, "land-verdict", "fail", "--failure",
                  "lib/test_lib.py:2 boom web/value.py:1") == 0
    output = capsys.readouterr().out
    assert f"no CodeGraph index in {folder}: matched on the failure's stack frames alone" in output
    assert not any(line.startswith("G7:") for line in output.splitlines())
    assert not any(line.startswith("batch:") for line in output.splitlines())
    requests = [call.args for call in team.notify.call_args_list
                if call.args[1] == "REQUEST" and call.args[0].startswith("Coord-")]
    assert len(requests) == 1
    assert requests[0][0] == "Coord-web"
    assert ids[1] in requests[0][2] and "lib/test_lib.py:2 boom web/value.py:1" in requests[0][2]
    rows = [json.loads(line) for line in (team.dir / "v55-published.jsonl").read_text().splitlines()]
    assert [row["change_id"] for row in rows] == [ids[0], ids[2]]
    target = box.commit_id("main")
    assert target != old_base
    assert [row["commit"] for row in rows] == [target, target]
    assert target == box.commit_id("integration")
    assert box.git("show", "main:app/value.py") == "VALUE = 'app landed'"
    assert box.git("ls-tree", "--name-only", "main", "web/value.py") == ""
    assert box.git("show", "main:api/value.py") == "VALUE = 'api landed'"
    outside = box.jj("log", "--no-graph", "-r", "merges() ~ ::integration", "-T", 'description ++ "\\n"')
    assert not any(f"land {change_id}" in outside for change_id in ids)
    visible = box.jj("log", "--no-graph", "-r", "all() ~ ::integration", "-T", 'commit_id ++ "\\n"').splitlines()
    assert not set(old_positions).intersection(visible)
    assert not (team.dir / "v55-landing.json").exists()


def test_unowned_failure_on_no_squash_path_lands_all(batch, capsys):
    cl, team, box, manifest, changes = batch
    ids = [change.change_id for change in changes]
    old_base = box.commit_id("main")
    capsys.readouterr()
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert [member["change_id"] for member in record["batch"]] == ids
    old_positions = [member["position"] for member in record["batch"]]
    folder = team.root / cl.INTEGRATION_FOLDER
    assert not (folder / ".codegraph").exists()
    team.notify.reset_mock()
    capsys.readouterr()

    assert invoke(cl, manifest, "land-verdict", "fail", "--failure", "lib/test_lib.py:2 boom") == 0
    output = capsys.readouterr().out
    assert f"no CodeGraph index in {folder}: matched on the failure's stack frames alone" in output
    assert "no squash in the batch lies on lib/test_lib.py:2's path: back to zone/lib" in output
    assert not any(line.startswith("G7:") for line in output.splitlines())
    assert not any(line.startswith("batch:") for line in output.splitlines())
    requests = [call.args for call in team.notify.call_args_list
                if call.args[1] == "REQUEST" and call.args[0].startswith("Coord-")]
    assert len(requests) == 1
    assert requests[0][0] == "Coord-lib"
    assert "lib/test_lib.py:2" in requests[0][2] and "fixed forward" in requests[0][2]
    rows = [json.loads(line) for line in (team.dir / "v55-published.jsonl").read_text().splitlines()]
    assert [row["change_id"] for row in rows] == ids
    target = box.commit_id("main")
    assert target != old_base
    assert [row["commit"] for row in rows] == [target, target, target]
    assert target == box.commit_id("integration")
    assert box.git("show", "main:app/value.py") == "VALUE = 'app landed'"
    assert box.git("show", "main:web/value.py") == "VALUE = 'web landed'"
    assert box.git("show", "main:api/value.py") == "VALUE = 'api landed'"
    outside = box.jj("log", "--no-graph", "-r", "merges() ~ ::integration", "-T", 'description ++ "\\n"')
    assert not any(f"land {change_id}" in outside for change_id in ids)
    visible = box.jj("log", "--no-graph", "-r", "all() ~ ::integration", "-T", 'commit_id ++ "\\n"').splitlines()
    assert not set(old_positions).intersection(visible)
    assert not (team.dir / "v55-landing.json").exists()


def test_unowned_failure_on_two_squash_paths_sends_both_back(batch, capsys):
    cl, team, box, manifest, changes = batch
    ids = [change.change_id for change in changes]
    old_base = box.commit_id("main")
    capsys.readouterr()
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert [member["change_id"] for member in record["batch"]] == ids
    old_positions = [member["position"] for member in record["batch"]]
    folder = team.root / cl.INTEGRATION_FOLDER
    assert not (folder / ".codegraph").exists()
    team.notify.reset_mock()
    capsys.readouterr()

    assert invoke(cl, manifest, "land-verdict", "fail", "--failure",
                  "lib/test_lib.py:2 boom app/value.py:1 api/value.py:1") == 0
    output = capsys.readouterr().out
    assert f"no CodeGraph index in {folder}: matched on the failure's stack frames alone" in output
    assert not any(line.startswith("G7:") for line in output.splitlines())
    assert not any(line.startswith("batch:") for line in output.splitlines())
    requests = [call.args for call in team.notify.call_args_list
                if call.args[1] == "REQUEST" and call.args[0].startswith("Coord-")]
    assert [request[0] for request in requests] == ["Coord-app", "Coord-api"]
    assert ids[0] in requests[0][2] and "lib/test_lib.py:2 boom app/value.py:1 api/value.py:1" in requests[0][2]
    assert ids[2] in requests[1][2] and "lib/test_lib.py:2 boom app/value.py:1 api/value.py:1" in requests[1][2]
    rows = [json.loads(line) for line in (team.dir / "v55-published.jsonl").read_text().splitlines()]
    assert [row["change_id"] for row in rows] == [ids[1]]
    target = box.commit_id("main")
    assert target != old_base
    assert [row["commit"] for row in rows] == [target]
    assert target == box.commit_id("integration")
    assert box.git("ls-tree", "--name-only", "main", "app/value.py") == ""
    assert box.git("show", "main:web/value.py") == "VALUE = 'web landed'"
    assert box.git("ls-tree", "--name-only", "main", "api/value.py") == ""
    outside = box.jj("log", "--no-graph", "-r", "merges() ~ ::integration", "-T", 'description ++ "\\n"')
    assert not any(f"land {change_id}" in outside for change_id in ids)
    visible = box.jj("log", "--no-graph", "-r", "all() ~ ::integration", "-T", 'commit_id ++ "\\n"').splitlines()
    assert not set(old_positions).intersection(visible)
    assert not (team.dir / "v55-landing.json").exists()
