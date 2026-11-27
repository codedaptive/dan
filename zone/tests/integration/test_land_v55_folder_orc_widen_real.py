"""Real sparse-folder cuts and widening for orc requests."""
import importlib
import os
from pathlib import Path
import subprocess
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


def test_orc_cut_includes_root_conftest_and_loaded_file(sandbox):
    team = sandbox.configure(["temperare.toml"])
    cl.cmd_wo_cut(team, SimpleNamespace(zone="orc", wo="orc-cut", paths=["tests/unit/t.py"], staff_as_orc=False))
    rec = team.wo("orc-cut")
    assert rec["paths"] == ["tests/unit/t.py", "temperare.toml", "tests/unit/conftest.py", "share/m.py"]
    assert (Path(rec["tree"]) / "temperare.toml").is_file()


@pytest.mark.parametrize("whole_tree", [pytest.param(False, id="own-paths"), pytest.param(True, id="whole-tree"),
                                       pytest.param("root-imports", id="root-imports")])
def test_orc_request_widen(sandbox, whole_tree):
    if whole_tree == "root-imports":
        (sandbox.repo / "lab").mkdir()
        (sandbox.repo / "lab/read_form_record.py").write_text("read_form_record = None\n")
        (sandbox.repo / "tests/test_form.py").write_text(
            "from lab.read_form_record import read_form_record\nfrom share import m\n"
        )
        subprocess.run(["git", "add", "lab", "tests/test_form.py"], cwd=sandbox.repo, check=True)
        subprocess.run(["git", "commit", "-qm", "add form test"], cwd=sandbox.repo, check=True)
        team = sandbox.configure([])
        cl.cmd_wo_cut(team, SimpleNamespace(zone="orc", wo="orc-widen", paths=["tests/test_form.py"],
                                            staff_as_orc=False))
        rec = team.wo("orc-widen")
        folder = Path(rec["tree"])
        subprocess.run([JJ, "sparse", "set", "--clear", "--add", "tests/test_form.py"],
                       cwd=folder, env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))), check=True, capture_output=True)
        rec["paths"] = ["tests/test_form.py"]
        team.save_wo(rec)
        cl.widen_request_folder(team, rec, cl.jj_config(team))
        assert {"lab/read_form_record.py", "share/m.py"} <= set(team.wo("orc-widen")["paths"])
        assert (folder / "lab/read_form_record.py").is_file()
        assert (folder / "share/m.py").is_file()
        return
    own = ["tests/unit/t.py", "tests/extra1.py", "tests/extra2.py", "tests/extra3.py"]
    for path in own[1:]:
        (sandbox.repo / path).write_text("pass\n")
    subprocess.run(["git", "add", "tests"], cwd=sandbox.repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add test paths"], cwd=sandbox.repo, check=True)
    team = sandbox.configure(["temperare.toml"])
    cl.cmd_wo_cut(team, SimpleNamespace(zone="orc", wo="orc-widen", paths=None if whole_tree else own,
                                        staff_as_orc=False))
    rec = team.wo("orc-widen")
    folder = Path(rec["tree"])
    if not whole_tree:
        subprocess.run([JJ, "sparse", "set", "--clear", *(arg for path in own for arg in ("--add", path))],
                       cwd=folder, env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))), check=True, capture_output=True)
        rec["paths"] = own
        team.save_wo(rec)
    added = cl.widen_request_folder(team, rec, cl.jj_config(team))
    if whole_tree:
        assert added == ()
        assert team.wo("orc-widen")["paths"] == ["."]
    else:
        assert team.wo("orc-widen")["paths"] == [
            "tests/unit/t.py", "tests/extra1.py", "tests/extra2.py", "tests/extra3.py",
            "temperare.toml", "tests/unit/conftest.py", "share/m.py",
        ]
        assert (folder / "temperare.toml").is_file()
        assert (folder / "share/m.py").is_file()
