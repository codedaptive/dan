import importlib
import json
import os
import shlex
import sys
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_g1_ccjin", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.fixture
def jin_team(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/a.py").write_text("value = 1\n")
    (repo / "app/pyproject.toml").write_text("[project]\nname = 'app'\nversion = '1'\n")
    (repo / "jin.toml").write_text(''.join(
        f'[[check]]\nid = "{check}"\nkind = "command"\nlevel = "{level}"\n'
        'run = ["true"]\ncovers = ["app/"]\n'
        for check, level in (("unit-a", "unit"), ("unit-b", "unit"),
                             ("zone-a", "zone"), ("zone-b", "zone"))))
    for args in (("init", "-q", "-b", "main"), ("add", "."), ("commit", "-qm", "base")):
        setup.git_out(repo, *args)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "work"))}\n'
                        '[land]\nroot_files = ["jin.toml"]\ncheck = ""\ngates = ""\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        'jin_checks = { unit = ["unit-a", "unit-b"], zone = ["zone-a", "zone-b"] }\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    fake = tmp_path / "ccjin"
    fake.write_text('#!/bin/sh\ncase "$1" in\n'
                    '  --version) echo "ccjin 0.5.7" ;;\n'
                    '  checks) echo \'{"checks": []}\' ;;\n'
                    '  status) cat status.json; grep -q "failed" status.json && exit 1 ;;\n'
                    'esac\nexit 0\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', os.defpath)}")
    return cl.Team(manifest), repo


@pytest.mark.parametrize("kinds_by_name", [False, True], ids=["kinds-off", "kinds-on"])
def test_zone_zit_steps_ccjin_with_lane_test(jin_team, kinds_by_name):
    team, repo = jin_team
    team.m["lanes"][0]["test"] = "echo lane-test"
    if kinds_by_name:
        team.m.setdefault("env", {})["CODETEAM_KINDS_BY_NAME"] = "1"
    steps = cl.zone_zit_steps(team, repo, "app")
    assert len(steps) == 1
    words = shlex.split(steps[0][1])
    assert [os.path.basename(words[0]), *words[1:]] == ["ccjin", "run", "zone-a", "zone-b"]


@pytest.mark.parametrize("files", [["app/a.py"]], ids=["changed-file"])
def test_unit_step_keys_ccjin_with_lane_test(jin_team, files):
    team, repo = jin_team
    team.m["lanes"][0]["test"] = "echo lane-test"
    assert cl.unit_step_keys(team, repo, "app", files) == ["unit-a", "unit-b"]


@pytest.mark.parametrize("files", [["app/a.py"]], ids=["changed-file"])
def test_unit_record_steps_ccjin_with_lane_test(jin_team, files):
    team, repo = jin_team
    team.m["lanes"][0]["test"] = "echo lane-test"
    steps = cl.unit_record_steps(team, repo, "app", files, "land")
    assert len(steps) == 1
    words = shlex.split(steps[0][1])
    assert [os.path.basename(words[0]), *words[1:]] == ["ccjin", "run", "unit-a", "unit-b"]


@pytest.mark.parametrize("files", [["app/a.py"]], ids=["changed-file"])
def test_recheck_steps_ccjin_with_lane_test(jin_team, files):
    team, repo = jin_team
    team.m["lanes"][0]["test"] = "echo lane-test"
    (repo / "status.json").write_text(json.dumps({"checks": [{"id": "integration"}], "problems": []}))
    _, steps = cl.recheck_steps(team, repo, ["app"], files)
    assert len(steps) == 1
    words = shlex.split(steps[0][1])
    assert [os.path.basename(words[0]), *words[1:]] == ["ccjin", "run", "--level", "integration", "app/a.py"]


@pytest.mark.parametrize("group,lane_test,checks,expected", [
    pytest.param("unit", None, {"unit": ["unit-a", "unit-b"], "zone": ["zone-a"]}, ["unit-a", "unit-b"], id="unit"),
    pytest.param("integration", None, {"unit": ["unit-a"], "zone": ["zone-a", "zone-b"]}, ["zone-a", "zone-b"], id="integration"),
    pytest.param("unit", "echo lane-test", {"unit": ["unit-a", "unit-b"]}, ["unit-a", "unit-b"], id="lane-command"),
    pytest.param("unit", "echo lane-test", {"zone": ["zone-a"]}, [], id="no-ids"),
])
def test_zone_tests(jin_team, group, lane_test, checks, expected):
    team, repo = jin_team
    lane = team.m["lanes"][0]
    lane["jin_checks"] = checks
    if lane_test:
        lane["test"] = lane_test
    steps = cl.zone_tests(team, repo, "app", "land", group=group, files=["app/a.py"])
    assert len(steps) == (1 if expected else 0)
    if expected:
        words = shlex.split(steps[0][1])
        assert [os.path.basename(words[0]), *words[1:]] == ["ccjin", "run", *expected]
        assert not {"make", "zone-test-one", "pytest", "lane-test"} & set(words)


@pytest.mark.parametrize("verdicts,advance,legacy_test,unit_ids,expected", [
    pytest.param(["proven", "proven"], False, True, True, True, id="proven"),
    pytest.param(["proven", "failed"], False, False, True, False, id="failed"),
    pytest.param(["proven", "proven"], True, True, True, True, id="new-commit"),
    pytest.param(["failed", "failed"], False, False, False, True, id="no-ids"),
])
def test_current_units(jin_team, verdicts, advance, legacy_test, unit_ids, expected):
    team, repo = jin_team
    if not unit_ids:
        team.m["lanes"][0]["jin_checks"] = {"zone": ["zone-a"]}
    if legacy_test:
        team.m["lanes"][0]["test"] = "true"
    else:
        team.cfg["skip_tests"] = ["app"]
    (repo / "status.json").write_text(json.dumps({"checks": [
        {"id": "unit-a", "verdict": verdicts[0]}, {"id": "unit-b", "verdict": verdicts[1]}],
        "problems": [], "exit": 0 if verdicts == ["proven", "proven"] else 1}))
    if advance:
        setup.git_out(repo, "commit", "--allow-empty", "-qm", "unrelated")
    assert cl.current_units(team, repo, "app", ["app/a.py"]) is expected


@pytest.mark.parametrize("files,expected", [
    pytest.param(["app/a.py"], ["unit-a", "unit-b"], id="lane-unit-ids"),
])
def test_check_integration(jin_team, monkeypatch, files, expected):
    team, repo = jin_team
    stage2 = Mock(wraps=cl.stage2_steps)
    monkeypatch.setattr(cl, "stage2_steps", stage2)
    cl.check_integration(team, {"wo": "scratch", "tree": str(repo), "files": files}, False)
    commands = [command for call in stage2.call_args_list if call.args[3] == "unit"
                for _, command in call.args[2]]
    assert len(commands) == 1
    words = shlex.split(commands[0])
    assert [os.path.basename(words[0]), *words[1:]] == ["ccjin", "run", *expected]
    assert not {"pytest", "--level", "app/a.py"} & set(words)


@pytest.mark.parametrize("verdict,expected_proven", [
    pytest.param("proven", True, id="proven"),
    pytest.param("failed", False, id="failed"),
])
def test_folder_zone_unit_checks(jin_team, verdict, expected_proven):
    team, repo = jin_team
    del team.m["lanes"][0]["jin_checks"]
    (repo / "app/jin.toml").write_text('[[check]]\nid = "app-unit"\nkind = "command"\nlevel = "unit"\n'
                                       'run = ["true"]\ncovers = ["app/"]\n')
    steps = cl.zone_tests(team, repo, "app", "land", files=["app/a.py"])
    assert len(steps) == 1
    words = shlex.split(steps[0][1])
    assert [os.path.basename(words[0]), *words[1:]] == ["ccjin", "run", "app-unit"]
    (repo / "status.json").write_text(json.dumps({"checks": [{"id": "app-unit", "verdict": verdict}], "problems": []}))
    assert cl.current_units(team, repo, "app", ["app/a.py"]) is expected_proven


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
