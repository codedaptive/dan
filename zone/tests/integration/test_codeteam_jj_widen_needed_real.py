import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

import codeteam_jj
import codeteam_jj_widen_request


pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                       reason="integration group only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]


@pytest.mark.parametrize("state, expected", [
    pytest.param("plain", False, id="plain-folder"),
    pytest.param("never", True, id="never-widened"),
    pytest.param("widened", False, id="widened-unchanged"),
    pytest.param("changed", True, id="widened-then-own-file-changed"),
    pytest.param("failed", True, id="widen-exits-nonzero"),
])
def test_widen_needed_real_jj(jj_sandbox, state, expected):
    tree = jj_sandbox / "wo" / "shared" / "request-42"
    tree.mkdir(parents=True)
    if state != "plain":
        def jj(*args):
            subprocess.run(["jj", "--no-pager", *args], cwd=tree, check=True,
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)

        jj("git", "init", ".")
        jj("describe", "-m", "base")
        jj("bookmark", "create", "zone/shared", "-r", "@")
        jj("new", "zone/shared")
        (tree / "z.txt").write_text("z\n")
        (tree / "a.txt").write_text("a\n")
        record = jj_sandbox / "land" / "wo" / "request-42.json"
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({"bookmark": "zone/shared"}))

    widen_record = tree / ".jj" / "codeteam-widen.json"
    if state in ("widened", "changed", "failed"):
        manifest = str(jj_sandbox / "team.toml")
        calls = []

        def run(argv, **kwargs):
            calls.append(argv)
            assert argv == [str(Path(codeteam_jj_widen_request.__file__).resolve().parent.parent
                                / "bin" / "codeteam-land"), manifest, "folder-widen", "request-42",
                            "--tree", str(tree)]
            return SimpleNamespace(returncode=1 if state == "failed" else 0, stdout="", stderr="")

        codeteam_jj_widen_request.jj_widen_request(tree, {"CODETEAM_MANIFEST": manifest}, run=run)
        assert len(calls) == 1
        if state == "changed":
            (tree / "new.txt").write_text("new\n")

    assert codeteam_jj.widen_needed(tree) is expected
    if state == "widened":
        assert json.loads(widen_record.read_text())["own_files"] == ["a.txt", "z.txt"]
    if state == "failed":
        assert not widen_record.exists()
