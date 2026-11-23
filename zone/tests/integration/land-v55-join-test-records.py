"""Joining a request leaves test records on disk but out of the zone tree."""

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


def test_join_excludes_test_records_from_zone_tree(tmp_path):
    cut = setup.cut_request(
        tmp_path, {"code.py": "value = 1\n"}, ("Test Author", "author@example.test"),
        'base = "main"\nintegration = "integration"\n'
        '[[lanes]]\nname = "app"\npath = "."\nowns = ["."]\n'
        '[land]\nv55 = true\ncheck = ""\ngates = ""\nnotify = "true"\nseed_index = false\n',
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
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert "joined ignore-records:" in result.stdout
    paths = setup.run_ok([jj, "file", "list", "-r", "zone/app"], cut.folder, cut.env).splitlines()
    assert "code.py" in paths
    assert not any(path.startswith(".test-record") for path in paths)
    for name, content in records.items():
        assert (cut.folder / name).read_text() == content


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
