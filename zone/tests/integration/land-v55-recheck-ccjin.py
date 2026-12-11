import importlib
import json
import os
import shlex
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only"
)


@pytest.fixture
def ccjin_team(tmp_path, monkeypatch):
    cl = setup.land_module(monkeypatch, tmp_path, "land_recheck_suite_ccjin")
    repo = tmp_path / "repo"
    (repo / "src/a/tests/integration").mkdir(parents=True)
    (repo / "src/a/code.py").write_text("value = 1\n")
    (repo / "src/a/tests/integration/test_probe.py").write_text("def test_probe(): pass\n")
    (repo / "jin.toml").write_text("")
    setup.git_out(repo, "init", "-q", "-b", "main")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "base")
    ccjin = tmp_path / "ccjin"
    ccjin.write_text(
        '#!/bin/sh\n'
        'case "$1" in\n'
        '  --version) echo "ccjin 0.5.7" ;;\n'
        '  checks) echo \'{"checks": []}\' ;;\n'
        '  status) if [ "$CCJIN_COVER" = yes ]; then '
        'echo \'{"checks": [{"id": "integration"}]}\'; else echo \'{"checks": []}\'; fi ;;\n'
        '  run) printf "%s\\n" "$*" >> "$CCJIN_LOG"; '
        'if [ "$3" = "$CCJIN_FAIL" ]; then exit 1; fi ;;\n'
        'esac\n'
    )
    ccjin.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', os.defpath)}")
    monkeypatch.setenv("CCJIN_LOG", str(tmp_path / "calls"))
    monkeypatch.setenv("CCJIN_COVER", "yes")
    monkeypatch.setenv("CCJIN_FAIL", "")
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        f'[env]\nTMPDIR = {json.dumps(str(tmp_path))}\n'
        '[land]\nroot_files = ["jin.toml"]\ncheck = "true"\ngates = ""\ntest = "exit 8"\n'
        '[[lanes]]\nname = "a"\npath = "src/a"\n'
    )
    return cl, cl.Team(manifest), repo, ccjin, tmp_path / "calls"


@pytest.mark.parametrize("cover,expected", [("yes", True), ("no", False)], ids=["covered", "uncovered"])
def test_recheck_steps_ccjin(ccjin_team, monkeypatch, cover, expected):
    cl, team, repo, ccjin, _ = ccjin_team
    monkeypatch.setenv("CCJIN_COVER", cover)
    compile_steps, tests = cl.recheck_steps(team, repo, ["a"], ["src/a/code.py"], {})
    assert compile_steps == [("type check", "true")]
    assert [(name, shlex.split(command)) for name, command in tests] == (
        [("ccjin integration (a)", [str(ccjin), "run", "--level", "integration", "src/a/code.py"])]
        if expected else []
    )


@pytest.mark.parametrize(
    "cover,fail,expected", [("no", "", []), ("yes", "", ["pass"]), ("yes", "integration", ["fail"])],
    ids=["uncovered", "passed", "failed"],
)
def test_recheck_result_ccjin(ccjin_team, monkeypatch, cover, fail, expected):
    cl, team, repo, _, log = ccjin_team
    monkeypatch.setenv("CCJIN_COVER", cover)
    monkeypatch.setenv("CCJIN_FAIL", fail)
    row = {"M": "abc", "wo": "w", "zones": ["a"], "overlapping": [], "files": ["src/a/code.py"]}
    result = cl.recheck_result(team, repo, row)
    tests = [step for step in result["tests"] if step["name"] != "type check"]
    assert [step["result"] for step in tests] == expected
    assert [step["name"] for step in tests] == (["ccjin integration (a)"] if cover == "yes" else [])
    assert (log.read_text().splitlines() if log.exists() else []) == (
        ["run --level integration src/a/code.py"] if cover == "yes" else []
    )


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
