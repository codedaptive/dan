"""Batch landing and failure isolation through the real jj repository."""

import importlib
import importlib.util
import json
import os
import shlex
from pathlib import Path
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
_prepared = importlib.import_module("land-v55-module-prepared")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
LANE_TESTS = {"app": "echo app", "web": "echo web", "api": "echo api", "lib": "echo lib"}
_spec = importlib.util.spec_from_file_location(
    "batch_real_jj_helpers", ROOT / "zone/tests/integration/test_codeteam_jj_real.py",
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
def batch(request, monkeypatch, tmp_path_factory):
    """Three approved zone squashes (app, web, api) over a seeded repo, built once per requesting module and restored
    at the same root for each later test (land-v55-module-prepared.py); each test gets a new land module, Team and
    notify Mock bound through its own monkeypatch."""
    def bind(patch, cl, manifest, box):
        team = cl.Team(manifest)
        team.notify = Mock()
        patch.setattr(cl, "Team", lambda *args, **kwargs: team)
        box.config = cl.jj_config(team)
        patch.setenv("JJ_CONFIG", str(box.config))
        patch.setenv("XDG_CONFIG_HOME", str(box.config.parent / cl.codeteam_jj.CONFIG_HOME))
        return team

    def build(live):
        # land_module first: the seed's git commands then run without the caller's GIT_*/JJ_* names or global config.
        with pytest.MonkeyPatch.context() as patch:
            cl = setup.land_module(patch, live, "batch_codeteam_land")
            box = _real.Sandbox(live)
            box.git("init", "--bare", "-b", "main", str(box.remote), cwd=live)
            box.git("init", "-b", "main", str(box.repo), cwd=live)
            for zone in ("app", "web", "api", "lib"):
                path = box.repo / zone / "seed.py"
                path.parent.mkdir()
                path.write_text("VALUE = 'seed'\n")
            (box.repo / "lib" / "test_lib.py").write_text("def test_lib():\n    assert True\n")
            box.git("add", ".")
            box.git("commit", "-m", "seed")
            box.git("remote", "add", "origin", str(box.remote))
            box.git("push", "-u", "origin", "main")

            manifest = live / "team.toml"
            lanes = "".join(f'[[lanes]]\nname = "{z}"\npath = "{z}"\ndeps = []\ntest = "{command}"\n'
                            for z, command in LANE_TESTS.items())
            manifest.write_text(f'repo = "{box.repo}"\nworktree_root = "{live / "team"}"\n'
                                '[[assistants]]\nname = "Nagatha"\n[land]\nv55 = true\nseed_index = false\n'
                                'orchestrator = "Orc-Codeteam-jj"\n' + lanes)
            team = bind(patch, cl, manifest, box)
            cl.ensure_jj_repo(team, box.config)
            box.jj("bookmark", "create", "integration", "-r", "main")
            (team.root / "zwt").mkdir(parents=True)
            changes = []
            for index, zone in enumerate(("app", "web", "api"), 1):
                folder = team.root / "zwt" / zone
                box.jj("bookmark", "create", f"zone/{zone}", "-r", "main")
                cl.codeteam_jj.add_zone_folder(box.repo, folder, f"zwt-{zone}", f"zone/{zone}", [zone],
                                               config=box.config)
                (folder / zone / "value.py").write_text(f"VALUE = '{zone} landed'\n")
                _real._record(box, folder, f"zone/{zone}", f"{zone} work")
                made = cl.codeteam_jj.squash(box.repo, folder, "main", f"zone/{zone}", f"squash {zone}",
                                             config=box.config)
                with patch.context() as clock:
                    clock.setattr(cl, "now", lambda: f"2026-01-0{index}T00:00:00+00:00")
                    assert invoke(cl, manifest, "approve", made.change_id, made.commit_id) == 0
                changes.append(made)
            cl.record_positions(team, {"refs/heads/main": box.commit_id("main"),
                                       "refs/heads/integration": box.commit_id("integration")}, "fixture")
        return box, manifest, changes

    for box, manifest, changes in _prepared.module_prepared(request, tmp_path_factory, build):
        cl = setup.land_module(monkeypatch, box.root, "batch_codeteam_land")
        yield cl, bind(monkeypatch, cl, manifest, box), box, manifest, changes


@pytest.mark.parametrize("option,check_again", [((), False), (("--all",), False), ((), True)],
                         ids=["implicit", "all", "failed-check-rechecked"])
def test_batch_failure_publishes_only_unaffected_members(batch, capsys, option, check_again):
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
    assert sum(line.startswith("G7: run these commands in ") for line in output.splitlines()) == 1
    assert box.commit_id("integration") == record["position"]
    old_positions = [member["position"] for member in record["batch"]]
    old_base = box.commit_id("main")
    old_zones = [box.commit_id(f"zone/{zone}") for zone in ("app", "web", "api")]
    if check_again:
        marker = shlex.quote(str(team.dir / "compile-web-ran"))
        compile_command = f"test -f {marker} || {{ touch {marker}; exit 1; }}"
        record["g7"] = [{"step": "compile web", "command": compile_command},
                        {"step": "tests web", "command": "false"}]
        (team.dir / cl.LANDING_FILE).write_text(json.dumps(record))
        assert invoke(cl, manifest, "g7-run") == 3
    team.notify.reset_mock()
    capsys.readouterr()

    assert invoke(cl, manifest, "land-verdict", "fail", "--failure", "web/value.py:1 boom") == 0
    output = capsys.readouterr().out
    requests = [call.args for call in team.notify.call_args_list if call.args[1] == "REQUEST" and call.args[0].startswith("Coord-")]
    assert len(requests) == 1
    assert requests[0][0] == "Coord-web"
    assert ids[1] in requests[0][2] and "web/value.py:1 boom" in requests[0][2]
    if check_again:
        waiting = json.loads((team.dir / cl.LANDING_FILE).read_text())
        assert [member["change_id"] for member in waiting["batch"]] == [ids[0], ids[2]]
        assert waiting["g7"] == [{"step": "compile web", "command": compile_command}]
        assert waiting["g7_check_again"] is True
        assert "--- G7 step 1 of 1: compile web ---" in output
        assert box.commit_id("main") == old_base
        assert [box.commit_id(f"zone/{zone}") for zone in ("app", "web", "api")] == old_zones
        assert not (team.dir / "v55-published.jsonl").exists()
        assert invoke(cl, manifest, "g7-run") == 0
        assert json.loads((team.dir / cl.LANDING_FILE).read_text())["g7_failed"] == []
        assert invoke(cl, manifest, "land-verdict", "pass") == 0
    else:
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
        (team.dir / "approvals" / f"{change.commit_id}.json").unlink()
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


@pytest.mark.parametrize(
    "failure, returned, published, fix_owner, tied",
    [
        ("lib/test_lib.py:2 boom web/value.py:1", [("web", 1)], [0, 2], None, False),
        ("lib/test_lib.py:2 boom", [], [0, 1, 2], "lib", False),
        ("outside/test.py:7 boom", [], [0, 1, 2], "orc", False),
        ("lib/test_lib.py:2 boom", [], [0, 1, 2], "orc", True),
        ("lib/test_lib.py:2 boom app/value.py:1 api/value.py:1", [("app", 0), ("api", 2)], [1], None, False),
    ],
    ids=["one-squash-path", "no-squash-path", "no-owner", "tied-owner", "two-squash-paths"],
)
def test_unowned_failure_batch_routing(batch, capsys, failure, returned, published, fix_owner, tied):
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
    if tied:
        team.zones["shadow"] = ["lib"]
    team.notify.reset_mock()
    capsys.readouterr()

    assert invoke(cl, manifest, "land-verdict", "fail", "--failure", failure) == 0
    output = capsys.readouterr().out
    assert f"no CodeGraph index in {folder}: matched on the failure's stack frames alone" in output.splitlines()
    assert not any(line.startswith("G7:") for line in output.splitlines())
    assert not any(line.startswith("batch:") for line in output.splitlines())
    requests = [call.args for call in team.notify.call_args_list
                if call.args[1] == "REQUEST" and (call.args[0].startswith("Coord-") or call.args[0] == "Orc-Codeteam-jj")]
    if fix_owner:
        fid = f"{ids[0]}#1"
        recipient = "Orc-Codeteam-jj" if fix_owner == "orc" else "Coord-lib"
        assert len(requests) == 1
        assert requests[0][0] == recipient
        assert requests[0][2].startswith(f"FIX-FORWARD {fid} |")
        assert f"finding-drop {fid}" in requests[0][2]
        assert f"--fixes {fid}" in requests[0][2]
        findings = json.loads((team.dir / "findings" / f"{ids[0]}.json").read_text())
        assert len(findings) == 1
        assert {key: findings[0][key] for key in ("id", "state", "zone", "where", "by")} == {
            "id": fid, "state": "open", "zone": fix_owner, "where": failure.split()[0], "by": "G7"}
    else:
        assert [request[0] for request in requests] == [f"Coord-{zone}" for zone, _ in returned]
        for request, (_, index) in zip(requests, returned):
            assert ids[index] in request[2] and failure in request[2]
    rows = [json.loads(line) for line in (team.dir / "v55-published.jsonl").read_text().splitlines()]
    assert [row["change_id"] for row in rows] == [ids[index] for index in published]
    target = box.commit_id("main")
    assert target != old_base
    assert [row["commit"] for row in rows] == [target] * len(published)
    assert target == box.commit_id("integration")
    for index, zone in enumerate(("app", "web", "api")):
        if index in published:
            assert box.git("show", f"main:{zone}/value.py") == f"VALUE = '{zone} landed'"
        else:
            assert box.git("ls-tree", "--name-only", "main", f"{zone}/value.py") == ""
    outside = box.jj("log", "--no-graph", "-r", "merges() ~ ::integration", "-T", 'description ++ "\\n"')
    assert not any(f"land {change_id}" in outside for change_id in ids)
    visible = box.jj("log", "--no-graph", "-r", "all() ~ ::integration", "-T", 'commit_id ++ "\\n"').splitlines()
    assert not set(old_positions).intersection(visible)
    assert not (team.dir / "v55-landing.json").exists()

