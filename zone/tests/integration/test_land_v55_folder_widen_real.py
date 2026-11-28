"""Real sparse-folder widening on zone reuse and request use, and a real cut's conftest.py.

Past 150 lines: these integration tests share the real-jj sandbox.
"""
import importlib
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest

support = importlib.import_module("land-v55-folder-widen-sandbox")
sandbox = support.sandbox
JJ = support.JJ
cl = support.cl
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


def test_cut_includes_conftest_and_imports_folder_module(sandbox):
    team = sandbox.configure([])
    sandbox.cut(team, "conftest", paths=["share/m.py", "tests/unit/t.py"])
    folder = Path(team.wo("conftest")["tree"])
    assert "tests/unit/conftest.py" in sandbox.jj(team, folder, "sparse", "list").splitlines()
    assert (folder / "tests/unit/conftest.py").is_file()
    result = subprocess.run(
        ["python3", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/unit/t.py"],
        cwd=folder, env=dict(os.environ, PYTHONPATH=str(sandbox.repo / "share")), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_zone_reuse_widens_once_when_manifest_adds_root(sandbox):
    box = sandbox
    team = box.configure(["README.md"])
    box.cut(team, "first")
    zone = team.root / "zwt/app"
    assert set(box.jj(team, zone, "sparse", "list").splitlines()) == {"app", "lib", "README.md"}
    team = box.configure(["README.md", "tao.toml"])
    calls = []
    real_run = subprocess.run

    def record(argv, **kwargs):
        calls.append((list(argv), kwargs.get("cwd")))
        return real_run(argv, **kwargs)

    with patch.object(cl.codeteam_jj.subprocess, "run", side_effect=record):
        box.cut(team, "second")
        assert any(argv[0] == JJ and "sparse" in argv and "set" in argv and cwd == str(zone)
                   for argv, cwd in calls)
        assert set(box.jj(team, zone, "sparse", "list").splitlines()) == {
            "app", "lib", "README.md", "tao.toml"}
        calls.clear()
        box.cut(team, "third")
        assert not any(argv[0] == JJ and "sparse" in argv and "set" in argv and cwd == str(zone)
                       for argv, cwd in calls)
        assert any(argv[0] == JJ and "sparse" in argv and "set" in argv
                   and cwd == str(team.root / "wo/app/third") for argv, cwd in calls)


def test_request_widen_adds_new_root_without_other_zone_paths(sandbox):
    box = sandbox
    team = box.configure(["README.md"])
    box.cut(team, "narrow", paths=["app/a.txt", "README.md"])
    folder = Path(team.wo("narrow")["tree"])
    assert set(box.jj(team, folder, "sparse", "list").splitlines()) == {"app/a.txt", "README.md", "lib"}
    team = box.configure(["README.md", "tao.toml"])
    cl.widen_request_folder(team, team.wo("narrow"), cl.jj_config(team))
    expected = {"app/a.txt", "README.md", "lib", "tao.toml"}
    assert set(box.jj(team, folder, "sparse", "list").splitlines()) == expected
    assert set(team.wo("narrow")["paths"]) == expected


@pytest.mark.parametrize("case", [pytest.param("transitive", id="transitive"),
                                  pytest.param("sibling-fstrings", id="sibling-fstrings")])
def test_cut_includes_transitive_python_loads_from_tests(sandbox, case):
    files = {
        "zone/zone_tool/__init__.py": "",
        "zone/zone.mk": "",
        "zone/docs/readme.md": "",
        "bin/zone-tool": "",
        "zone/tests/integration/land-x.py": (
            'import sys\nfrom pathlib import Path\n'
            'sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests/integration"))\n'
            'from quiet_seed import quiet_seed\n'
        ),
        "zone/tests/integration/test_y.py": (
            'import runpy\nfrom pathlib import Path\nROOT = Path(__file__).resolve().parents[3]\n'
            'runpy.run_path(str(ROOT / "tests/integration/test_land_v55_real.py"))\n'
        ),
        "tests/integration/test_land_v55_real.py": (
            "from jj_user_config_state import state\nfrom stub_tmutil import stub\n"
        ),
        "tests/integration/quiet_seed.py": "quiet_seed = None\n",
        "tests/integration/jj_user_config_state.py": "state = None\n",
        "tests/integration/stub_tmutil.py": "stub = None\n",
        "tests/integration/helper_x.py": "value = None\n",
        "tests/integration/unrelated.py": "",
    }
    if case == "sibling-fstrings":
        files.update({
            "zone/tests/integration/test_host.py": (
                'import m_host\nimport runpy\nfrom pathlib import Path\n'
                'for x in ("c",):\n'
                '    runpy.run_path(str(Path(__file__).resolve().parents[3] / "share" / f"m_root_{x}.py"))\n'
            ),
            "share/m_host.py": (
                'import runpy\nfrom pathlib import Path\n_here = Path(__file__).resolve().parent\n'
                'for stem in ("a", "b"):\n    runpy.run_path(str(_here / f"m_host_{stem}.py"))\n'
            ),
            "share/m_host_a.py": "a = 1\n",
            "share/m_host_b.py": "b = 2\n",
            "share/m_root_c.py": "c = 3\n",
            "share/m_other.py": "other = 3\n",
        })
    for name, content in files.items():
        path = sandbox.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    subprocess.run(["git", "add", "zone", "tests/integration", "bin", "share"], cwd=sandbox.repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add test layout"], cwd=sandbox.repo, check=True)
    team = sandbox.configure([])
    paths = (["zone/tests"] if case == "sibling-fstrings" else
             ["zone/zone_tool", "zone/zone.mk", "zone/docs", "zone/tests", "bin/zone-tool"])
    sandbox.cut(team, "loads", paths=paths)
    rec = team.wo("loads")
    folder = Path(rec["tree"])
    sparse = set(sandbox.jj(team, folder, "sparse", "list").splitlines())
    recorded = set(rec["paths"])
    expected = {"tests/integration/jj_user_config_state.py", "tests/integration/test_land_v55_real.py",
                "tests/integration/quiet_seed.py", "tests/integration/stub_tmutil.py"}
    assert expected <= sparse
    assert expected <= recorded
    assert "tests/integration/unrelated.py" not in sparse
    assert "tests/integration/unrelated.py" not in recorded
    assert "tests/integration/helper_x.py" not in sparse
    assert "tests/integration/helper_x.py" not in recorded

    if case == "sibling-fstrings":
        cl.widen_request_folder(team, team.wo("loads"), cl.jj_config(team))
        widened_sparse = set(sandbox.jj(team, folder, "sparse", "list").splitlines())
        widened_recorded = set(team.wo("loads")["paths"])
        for paths in (sparse, recorded, widened_sparse, widened_recorded):
            assert "share/m_host.py" in paths
            assert "share/m_other.py" not in paths
            assert {"share/m_host_a.py", "share/m_host_b.py"} <= paths
            assert "share/m_root_c.py" in paths
    else:
        (folder / "zone/tests/integration/test_new.py").write_text("import helper_x\n")
        subprocess.run([JJ, "status"], cwd=folder, env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                       check=True, capture_output=True, text=True)
        cl.widen_request_folder(team, team.wo("loads"), cl.jj_config(team))
        assert "tests/integration/helper_x.py" in sandbox.jj(team, folder, "sparse", "list").splitlines()
        assert "tests/integration/helper_x.py" in team.wo("loads")["paths"]


@pytest.mark.parametrize(
    ("mode", "pattern", "expected", "paths", "excluded"),
    [
        pytest.param("cut", "extra/*.txt", "extra/added.txt", None, None, id="cut"),
        pytest.param("cut", "extra/n*", "extra/new", None, None, id="cut-folder-glob"),
        pytest.param("widen", "extra/*.txt", "extra/added.txt", None, None, id="widen"),
        pytest.param("widen-after-cut", "share/codeteam_*.py", "share/codeteam_new.py", None, "extra/added.txt",
                     id="widen-after-cut"),
        pytest.param("cut", "tests/x/test_*", "tests/x/test_a.py", ["app/a.txt"], "extra/added.txt",
                     id="cut-narrow-owned-tests"),
        pytest.param("widen", "tests/x/test_*", "tests/x/test_a.py", ["app/a.txt"], "extra/added.txt",
                     id="widen-narrow-owned-tests"),
    ],
)
def test_request_folder_paths_at_zone_revision(sandbox, mode, pattern, expected, paths, excluded):
    env = dict(os.environ, GIT_INDEX_FILE=str(sandbox.repo.parent / "zone-index"))

    def git(*args, input=None):
        return subprocess.run(["git", *args], cwd=sandbox.repo, env=env, input=input,
                              check=True, capture_output=True, text=True).stdout.strip()

    if mode == "widen-after-cut":
        (sandbox.repo / "share/codeteam_a.py").write_text("old = True\n")
        subprocess.run(["git", "add", "share/codeteam_a.py"], cwd=sandbox.repo, check=True)
        subprocess.run(["git", "commit", "-qm", "add old owned file"], cwd=sandbox.repo, check=True)
    team = sandbox.configure([], owns=["app", pattern] if mode == "widen-after-cut" else None)
    sandbox.cut(team, "seed")
    if mode == "widen-after-cut":
        sandbox.cut(team, "revision")
        folder = Path(team.wo("revision")["tree"])
        assert "share/codeteam_a.py" in sandbox.jj(team, folder, "sparse", "list").splitlines()
        assert "share/codeteam_a.py" in team.wo("revision")["paths"]
    git("read-tree", "zone/app")
    blob = git("hash-object", "-w", "--stdin", input="new\n")
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},extra/added.txt")
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},share/codeteam_new.py")
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},extra/new/child.txt")
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},tests/x/test_a.py")
    tree = git("write-tree")
    commit = git("commit-tree", tree, "-p", "zone/app", "-m", "zone adds files")
    git("update-ref", "refs/heads/zone/app", commit)
    sandbox.jj(team, sandbox.repo, "git", "import")
    assert not (sandbox.repo / "extra/added.txt").exists()

    if mode == "cut":
        team = sandbox.configure([], owns=["app", pattern, *(["extra/*.txt"] if excluded else [])])
    if mode != "widen-after-cut":
        sandbox.cut(team, "revision", paths=paths)
    folder = Path(team.wo("revision")["tree"])
    if mode == "widen-after-cut":
        subprocess.run([JJ, "new", commit], cwd=folder, env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                       check=True, capture_output=True, text=True)
        cl.widen_request_folder(team, team.wo("revision"), cl.jj_config(team))
    if mode == "widen":
        team = (sandbox.configure([], owns=["app", pattern, "extra/*.txt"])
                if excluded else sandbox.configure([pattern]))
        cl.widen_request_folder(team, team.wo("revision"), cl.jj_config(team))
    sparse = sandbox.jj(team, folder, "sparse", "list").splitlines()
    recorded = team.wo("revision")["paths"]
    if excluded:
        assert excluded not in sparse
        assert excluded not in recorded
    assert expected in sparse
    assert expected in recorded


@pytest.mark.parametrize(
    ("owns", "lib_owns", "path"),
    [
        pytest.param(["app"], ["lib", "shared/*.txt"], "shared/new.txt", id="dependency"),
        pytest.param(["app", "extra/*.txt"], ["lib"], "extra/new.txt", id="own"),
    ],
)
def test_move_zone_widens_to_paths_at_new_base(sandbox, owns, lib_owns, path):
    team = sandbox.configure([], owns=owns, lib_owns=lib_owns)
    sandbox.cut(team, "seed")
    zone = team.root / "zwt/app"
    assert set(sandbox.jj(team, zone, "sparse", "list").splitlines()) == {"app", "lib"}
    env = dict(os.environ, GIT_INDEX_FILE=str(sandbox.repo.parent / "main-index"))

    def git(*args, input=None):
        return subprocess.run(["git", *args], cwd=sandbox.repo, env=env, input=input,
                              check=True, capture_output=True, text=True).stdout.strip()

    git("read-tree", "main")
    blob = git("hash-object", "-w", "--stdin", input="new\n")
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    tree = git("write-tree")
    commit = git("commit-tree", tree, "-p", "main", "-m", "base adds file")
    git("update-ref", "refs/heads/main", commit)
    sandbox.jj(team, sandbox.repo, "git", "import")
    assert not (sandbox.repo / path).exists()

    cl.move_zones_onto(team, "main", ["app"], cl.jj_config(team))
    assert path in sandbox.jj(team, zone, "sparse", "list").splitlines()
    assert (zone / path).is_file()


@pytest.mark.parametrize(
    ("paths", "edited", "orchestrator_owns", "expected"),
    [
        pytest.param(["app/a.txt", "README.md"], "app/a.txt", [], {"app/a.txt", "lib", "README.md", "gen/out.json"},
                     id="input-changed"),
        pytest.param(["app/a.txt", "README.md"], None, [], {"app/a.txt", "lib", "README.md"}, id="no-input-change"),
        pytest.param(["app/a.txt", "README.md"], "app/a.txt", ["gen/out.json"], {"app/a.txt", "lib", "README.md"},
                     id="orchestrator-owned"),
        pytest.param(["README.md"], "README.md", [], {"README.md", "lib"}, id="input-outside-folder-unchanged"),
    ],
)
def test_request_widen_adds_generated_files_for_changed_inputs(sandbox, paths, edited, orchestrator_owns, expected):
    team = sandbox.configure(["README.md"], generated=True, orchestrator_owns=orchestrator_owns)
    sandbox.cut(team, "generated", paths=paths)
    folder = Path(team.wo("generated")["tree"])
    if edited:
        (folder / edited).write_text("changed\n")
    cl.widen_request_folder(team, team.wo("generated"), cl.jj_config(team))
    assert set(sandbox.jj(team, folder, "sparse", "list").splitlines()) == expected
    assert set(team.wo("generated")["paths"]) == expected
