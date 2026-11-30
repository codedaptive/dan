"""Joining a request keeps test records out of the zone tree."""

import importlib
import os
from pathlib import Path
import subprocess
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
jj = Path("/opt/homebrew/bin/jj")
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only"),
    pytest.mark.skipif(not jj.is_file(), reason="jj is not installed"),
]


@pytest.mark.parametrize("ccjin", [False, True], ids=["non-ccjin", "ccjin"])
def test_join_test_records_by_team_kind(tmp_path, ccjin):
    cut = setup.cut_request(
        tmp_path, {"code.py": "value = 1\n"}, ("Test Author", "author@example.test"),
        'base = "main"\nintegration = "integration"\n'
        '[[lanes]]\nname = "app"\npath = "."\nowns = ["."]\n'
        '[land]\nv55 = true\ncheck = ""\ngates = ""\nnotify = "true"\nseed_index = false\n'
        + ('root_files = ["jin.toml"]\n' if ccjin else ''),
        "app", "ignore-records")
    cut.env["JJ_CONFIG"] = setup.run_ok([setup.LAND, cut.manifest, "jj-config"], cut.repo, cut.env)
    (cut.folder / "code.py").write_text("value = 2\n")
    (cut.folder / ".test-record-old.json").write_text('{"old": true}\n')
    setup.run_ok([jj, "--config", 'snapshot.auto-track="all()"', "commit", "-m", "request change"],
                 cut.folder, cut.env)
    records = {
        ".test-record-old.json": '{"old": false}\n',
        ".test-record-0a1b.json": '{"result": "PASS"}\n',
        ".test-record-0a1b.log": "test output\n",
        ".test-record-0a1b.jsonl": '{"event": "done"}\n',
    }
    for name, content in records.items():
        (cut.folder / name).write_text(content)

    result = subprocess.run([str(setup.LAND), str(cut.manifest), "join", "ignore-records"],
                            cwd=cut.repo, env=cut.env, capture_output=True, text=True)
    if ccjin:
        assert result.returncode == 5, f"{result.stdout}\n{result.stderr}"
        assert "uncommitted" in result.stderr
        assert ".test-record-0a1b.json" in result.stderr
        assert setup.run_ok([jj, "file", "show", "-r", "zone/app", "code.py"], cut.repo, cut.env) == "value = 1"
        return
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert "joined ignore-records:" in result.stdout
    paths = setup.run_ok([jj, "file", "list", "-r", "zone/app"], cut.repo, cut.env).splitlines()
    assert "code.py" in paths
    assert not any(path.startswith(".test-record") for path in paths)
    assert not cut.folder.exists(), f"{result.stdout}\n{result.stderr}"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
