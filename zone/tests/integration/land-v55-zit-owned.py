"""G4 runs a zone's owned integration tests, including marked modules."""
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_zit_owned")
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from test_land_v55_real import cl as sandbox_cl, repository_seed, sandbox


@pytest.mark.parametrize("zone,owns,files,expected", [
    ("buildq", ["zone/tests/integration/disk-and-gate.py", "zone/tests/integration/queue-sweeper.py",
                "zone/tests/integration/slot-same-build.py", "zone/tests/test_buildq_hang.py", "bin/buildq"],
     {"zone/tests/integration/disk-and-gate.py": "script", "zone/tests/integration/queue-sweeper.py": "script",
      "zone/tests/integration/slot-same-build.py": "script", "zone/tests/test_buildq_hang.py": "pytest",
      "bin/buildq": "other"}, {"disk-and-gate.py", "queue-sweeper.py", "slot-same-build.py"}),
    ("shared", ["zone/tests/integration/test_codeteam_*", "zone/tests/integration/conftest.py", "share/x.py"],
     {"zone/tests/integration/test_codeteam_b.py": "pytest", "zone/tests/integration/test_codeteam_a.py": "pytest",
      "zone/tests/integration/conftest.py": "other", "share/x.py": "other"},
     {"test_codeteam_a.py", "test_codeteam_b.py"}),
    ("loop", ["v2/tests/integration/*", "v2/tests/test_marked.py", "v2/tests/test_plain.py"],
     {"v2/tests/integration/test_loop.py": "pytest", "v2/tests/test_marked.py": "marked",
      "v2/tests/test_plain.py": "pytest"}, {"test_loop.py", "test_marked.py"}),
    ("deck", ["v2/tests/integration/test_deck_*"],
     {"v2/tests/integration/test_deck_a.py": "pytest"}, {"test_deck_a.py"}),
    ("x", ["bin/x", "tests/unit/test_x.py"],
     {"bin/x": "other", "tests/unit/test_x.py": "pytest"}, set()),
], ids=["buildq", "shared", "loop-marked", "deck", "none"])
def test_zit_passes_owned_files(tmp_path, monkeypatch, capsys, zone, owns, files, expected):
    for key in list(os.environ):
        if (key.startswith(("GIT_", "JJ_", "HERDR_", "CODETEAM_")) and key != "CODETEAM_BUILDQ_TICKET") or key in (
            "PYTEST_ADDOPTS", "PYTEST_ARGS", "MAKEFLAGS", "MAKEFILES", "GROUP"
        ):
            monkeypatch.delenv(key)
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    (repo / "ran").mkdir()
    for name, kind in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        mark = f"Path({str(repo / 'ran' / path.name)!r}).touch()"
        if kind == "script":
            text = f"from pathlib import Path\n{mark}\n"
        elif kind in ("pytest", "marked"):
            gate = ('pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != '
                    '"integration", reason="integration only")\n' if kind == "marked" else "")
            text = f"import os\nimport pytest\nfrom pathlib import Path\n{gate}\ndef test_probe():\n    {mark}\n"
        else:
            text = ""
        path.write_text(text)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        f'[env]\nCODETEAM_KINDS_BY_NAME = "1"\nTMPDIR = {json.dumps(str(tmp_path))}\n'
                        f'[[lanes]]\nname = {json.dumps(zone)}\npath = "."\nowns = {json.dumps(owns)}\n')
    team = cl.Team(manifest)
    monkeypatch.setattr(cl, "zit_slow_tests", Mock())

    result = cl.zit_passes(team, repo, zone)
    assert {path.name for path in (repo / "ran").iterdir()} == expected
    assert result is True
    if not expected:
        assert f"zit {zone}: no zone integration tests" in capsys.readouterr().out
        assert not list(repo.glob(".test-record-*.json"))


def test_zit_runs_owned_file_added_after_sparse_cut(sandbox, monkeypatch):
    box = sandbox
    box.env.pop("PYTEST_ADDOPTS", None)
    if ticket := os.environ.get("CODETEAM_BUILDQ_TICKET"):
        box.env["CODETEAM_BUILDQ_TICKET"] = ticket
    monkeypatch.setattr(sandbox_cl, "zit_slow_tests", Mock())
    box.manifest.write_text(
        f'repo = {json.dumps(str(box.repo))}\nworktree_root = {json.dumps(str(box.team))}\n'
        '[land]\nv55 = true\nseed_index = false\n'
        '[env]\nCODETEAM_KINDS_BY_NAME = "1"\n'
        '[[lanes]]\nname = "app"\npath = "."\nowns = ["app/tests/integration/test_*"]\n'
    )
    existing = box.repo / "app/tests/integration/test_existing.py"
    existing.parent.mkdir(parents=True)
    existing.write_text('from pathlib import Path\ndef test_existing():\n    Path(".ran-existing").touch()\n')
    box.git("add", ".")
    box.git("commit", "-qm", "existing integration test")
    box.git("branch", "-f", "integration", "HEAD")
    box.git("branch", "-f", "landing", "HEAD")
    request = box.cut("added-zit")
    box.jj("sparse", "set", "--add", "app/tests/integration/test_new.py", cwd=request)
    new = request / "app/tests/integration/test_new.py"
    new.write_text('from pathlib import Path\ndef test_new():\n    Path(".ran-new").touch()\n')
    box.jj("commit", "-m", "add integration test", cwd=request)
    assert box.land("join", "added-zit").stdout == "joined added-zit: zone/app\n"
    assert "app/tests/integration/test_new.py" in box.jj("file", "list", "-r", "zone/app").stdout.splitlines()

    result = box.land("zit", "app")
    folder = box.team / "zwt/app"
    assert "zit app: PASS" in result.stdout
    assert (folder / ".ran-existing").is_file()
    assert (folder / ".ran-new").is_file()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "--durations=0"]))
