"""folder-widen --check on a real request folder: its exit code, and nothing written to the folder or its record."""
import importlib
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

support = importlib.import_module("land-v55-folder-widen-sandbox")
sandbox = support.sandbox
JJ = support.JJ
cl = support.cl
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


@pytest.mark.parametrize(
    ("missing", "expected_code"),
    [pytest.param(False, 0, id="record-changed-nothing-missing"),
     pytest.param(True, 1, id="one-path-missing")],
)
def test_folder_widen_check_exact_missing(sandbox, capsys, missing, expected_code):
    team = sandbox.configure(["README.md"])
    sandbox.cut(team, "check", paths=["app/a.txt", "README.md"])
    rec = team.wo("check")
    folder = Path(rec["tree"])
    if missing:
        team = sandbox.configure(["README.md", "tao.toml"])
    else:
        rec["paths"].remove("README.md")
        team.save_wo(rec)
    before_sparse = sandbox.jj(team, folder, "sparse", "list")
    before_record = team.wo_file("check").read_bytes()
    # The argv shared's gate (share/codeteam_jj_widen_request.py) runs once its --check call publishes with this one.
    argv = [str(team.manifest), "folder-widen", "check", "--tree", str(folder), "--check"]
    try:
        result = cl.main(argv)
    except SystemExit as exc:
        result = exc.code
    output = capsys.readouterr().out
    assert (0 if result is None else result) == expected_code
    assert sandbox.jj(team, folder, "sparse", "list") == before_sparse
    assert team.wo_file("check").read_bytes() == before_record
    if missing:
        assert "tao.toml" in output
        cl.cmd_folder_widen(team, SimpleNamespace(wo="check", tree=str(folder), check=False))
        assert "tao.toml" in sandbox.jj(team, folder, "sparse", "list").splitlines()
