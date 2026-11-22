"""Landing-set G4 and squash through real jj workspaces."""
import importlib
import json
from pathlib import Path
import shlex
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
_root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_root / "tests/integration"))
_helpers = setup.load_entry("sets_g4_sandbox", _root / "tests/integration/test_land_v55_real.py", run=None)
repository_seed = _helpers.repository_seed
pytestmark = _helpers.pytestmark


@pytest.fixture
def sandbox(tmp_path, repository_seed):
    user_config = Path.home() / ".config" / "jj"
    before = _helpers.config_state(user_config)
    try:
        box = _helpers.TeamSandbox(tmp_path, repository_seed)
        probe = box.root / "zit-probe.py"
        receipt = box.root / "zit-receipt.json"
        fail = box.root / "fail-zit"
        probe.write_text('''import json, pathlib, subprocess, sys
receipt, fail = map(pathlib.Path, sys.argv[1:3])
cwd = pathlib.Path.cwd()
def content(path):
    return path.read_text() if path.is_file() else None
parents = subprocess.run([sys.argv[3], "log", "--no-graph", "-r", "parents(@)",
                          "-T", 'commit_id ++ "\\\\n"'], check=True, capture_output=True, text=True)
receipt.write_text(json.dumps({"cwd": str(cwd), "app": content(cwd / "app/a.txt"),
                               "lib": content(cwd / "lib/l.txt"), "parents": parents.stdout.splitlines()}))
sys.exit(7 if fail.exists() else 0)
''')
        command = shlex.join(["python3", str(probe), str(receipt), str(fail), _helpers.JJ])
        with box.manifest.open("a") as manifest:
            manifest.write(f"test = {json.dumps(command)}\n")
        box.land("set", "S", "lib:wl", "app:wa")
        box.land("wo-cut", "app", "wa")
        app = box.team / "wo/app/wa"
        (app / "app/a.txt").write_text("app change\n")
        box.jj("commit", "-m", "app change", cwd=app)
        box.land("join", "wa")
        box.land("folder-remove", "wa")
        box.land("wo-cut", "lib", "wl")
        lib = box.team / "wo/lib/wl"
        (lib / "lib/l.txt").write_text("lib change\n")
        box.jj("commit", "-m", "lib change", cwd=lib)
        box.land("join", "wl")
        yield box
    finally:
        assert _helpers.config_state(user_config) == before


@pytest.mark.parametrize("fails,exit_code", [(False, 0), (True, 3)], ids=["pass", "fail"])
def test_zit_runs_on_merge_and_restores_zone_folder(sandbox, fails, exit_code):
    box = sandbox
    zone = box.team / "zwt/lib"
    partner = box.commit_id("zone/app")
    own = box.commit_id("zone/lib")
    if fails:
        (box.root / "fail-zit").write_text("fail\n")
    box.land("zit", "lib", expected=exit_code)
    receipt = json.loads((box.root / "zit-receipt.json").read_text())
    assert receipt["cwd"] == str(zone)
    assert receipt["app"] == "app change\n"
    assert receipt["lib"] == "lib change\n"
    assert set(receipt["parents"]) == {own, partner}
    assert box.jj("log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"', cwd=zone).stdout.splitlines() == [own]
    sparse = box.jj("sparse", "list", cwd=zone).stdout.splitlines()
    assert not any(path == "app" or path.startswith("app/") for path in sparse)
    sets = json.loads((box.land_dir / "v55-sets.json").read_text())
    if fails:
        assert "lib" not in sets["S"]["g4"]
    else:
        assert sets["S"]["g4"]["lib"]["partners"] == {"app": partner}


def test_squash_requires_g4_again_after_partner_moves(sandbox):
    box = sandbox
    box.land("zit", "lib")
    before_partner = box.commit_id("zone/app")
    box.land("wo-cut", "app", "next")
    app = box.team / "wo/app/next"
    (app / "app/b.txt").write_text("later app change\n")
    box.jj("commit", "-m", "later app change", cwd=app)
    box.land("join", "next")
    box.land("folder-remove", "next")
    assert box.commit_id("zone/app") != before_partner
    before_lib = box.commit_id("zone/lib")
    bookmarks = box.jj("bookmark", "list").stdout
    held = box.land("squash", "lib", "-m", "lib squash", expected=3)
    assert "a partner zone moved since G4; run zit again" in held.stderr
    assert box.commit_id("zone/lib") == before_lib
    assert box.jj("bookmark", "list").stdout == bookmarks
    box.land("zit", "lib")
    box.land("squash", "lib", "-m", "lib squash")


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", __file__]))
