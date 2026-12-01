"""G9's local validation receipts and a real-ccjin push-up."""
import importlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-sets-setup")
ccjin_setup = importlib.import_module("land-v55-g4-ccjin-setup")
sandbox = setup.sandbox
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark


@pytest.mark.parametrize("case,validation_exit,rerun_exit,ids", [
    ("receipts", 0, 0, ["stale", "disputed"]),
    ("no-reruns", 0, None, []),
    ("proven-not-json", 0, None, []),
    ("no-checks", "no checks", None, []),
    ("problem", 2, None, []),
    ("validation-exit-2", 2, None, []),
    ("validation-exit-4", 4, None, []),
    ("rerun-exit-2", 0, 2, ["stale", "disputed"]),
    ("rerun-exit-4", 0, 4, ["stale", "disputed"]),
    ("remote", None, None, []),
    ("non-ccjin", None, None, []),
])
def test_validate_run_ccjin(sandbox, case, validation_exit, rerun_exit, ids):
    box = sandbox
    ccjin = case != "non-ccjin"
    if ccjin:
        (box.repo / "jin.toml").write_text("# team checks\n")
        folder = box.repo / "validation/jin"
        folder.mkdir(parents=True)
        (folder / "old.json").write_text("old\n")
        (folder / "keep.json").write_text("before\n")
        box.git("add", "jin.toml", "validation")
        box.git("commit", "-qm", "seed checks")
        box.manifest.write_text(box.manifest.read_text().replace(
            'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml", "validation"]'))
    clone = box.root / "validate"
    tier = ('[land.alphallm]\nhost = "unreachable.invalid"\n' if case == "remote"
            else '[land.validate]\nlocal = true\n')
    with box.manifest.open("a") as manifest:
        manifest.write(f'\n{tier}path = {json.dumps(str(clone))}\nsuite = "true"\ntoolchain = ["true"]\n')
    fake, log = ccjin_setup.configure_validation_fake(box, case)
    ssh = fake / "ssh"
    ssh.write_text("#!/bin/sh\nexit 1\n")
    ssh.chmod(0o755)
    box.env["PATH"] = f'{fake}{os.pathsep}{box.env["PATH"]}'
    home = box.root / "home"
    home.mkdir()
    box.env["HOME"] = str(home)
    commit = box.git("rev-parse", "main").stdout.strip()
    box.land("validate-run", "--once")
    row = json.loads((box.land_dir / "validation-results.jsonl").read_text().splitlines()[-1])
    assert row["commit"] == commit
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    cl = setup.helpers.cl
    with patch.dict(os.environ, box.env, clear=True):
        held = cl.held_receipts(cl.Team(box.manifest))
    if case == "remote":
        assert row["result"] == "error"
        assert "local" in row["detail"].lower() and "receipt" in row["detail"].lower()
        assert not held and not calls
        return
    if not ccjin:
        assert row["result"] == "pass" and "ccjin" not in row
        assert not calls and not held
        return
    if case == "proven-not-json":
        assert row["result"] == "error"
        assert [call["args"] for call in calls if call["args"][0] == "run"] == [["run", "--level", "validation"]]
        assert not held
        return
    assert row.get("ccjin") == {"validation": validation_exit, "rerun": ids, "rerun_exit": rerun_exit}
    assert row["result"] == ("fail" if validation_exit in (2, 4) or rerun_exit in (2, 4) else "pass")
    assert all(call["cwd"] == str(clone) and call["commit"] == commit for call in calls)
    commands = [call["args"] for call in calls]
    assert ["status", "--level", "validation", "--json"] in commands
    assert ["proven", commit, "--json"] in commands
    runs = [args for args in commands if args[0] == "run"]
    assert runs == ([] if validation_exit == "no checks" else [["run", "--level", "validation"]]) + ([['run', *ids]] if ids else [])
    if case == "receipts":
        assert held == {"validation/jin/new.json": b"new\n", "validation/jin/keep.json": b"after\n", "validation/jin/old.json": None}


def test_real_ccjin_pushup_and_validation(sandbox):
    box = sandbox
    binary = Path.home() / ".local/bin/ccjin"
    assert box.run([binary, "--version"]).stdout.split()[:2] == ["ccjin", "0.3.0"]
    (box.repo / "jin.toml").write_text("# team root\n")
    (box.repo / ".gitattributes").write_text("validation/jin/** -diff\n")
    (box.repo / "validation/jin").mkdir(parents=True)
    (box.repo / "validation/jin/.gitkeep").write_text("")
    checks = ""
    for level in ("zone", "integration", "validation"):
        checks += f'[[check]]\nid = "app-{level}"\nkind = "command"\nlevel = "{level}"\ncovers = ["."]\nrun = ["true"]\n\n'
    (box.repo / "app/jin.toml").write_text(checks)
    box.git("add", "jin.toml", ".gitattributes", "validation", "app/jin.toml")
    box.git("commit", "-qm", "declare checks")
    for branch in ("integration", "landing"):
        box.git("branch", "-f", branch, "main")
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml", "validation", ".gitattributes"]')
        .replace('path = "app"\nowns = ["app"]', 'path = "app"\nowns = ["app"]\ntest = "true"')
        .replace('deps = ["lib"]\n[[lanes]]\nname = "lib"\npath = "lib"\n', '')
        + f'\n[env]\nZONE_CHECK_CMD = "true"\n\n[land.validate]\nlocal = true\npath = {json.dumps(str(box.root / "validate"))}\nsuite = "true"\ntoolchain = ["true"]\n')
    box.env["PATH"] = f'{binary.parent}{os.pathsep}{box.env["PATH"]}'
    home = box.root / "home"
    home.mkdir()
    box.env["HOME"] = str(home)
    probe = box.run([binary, "checks", "--json"])
    assert {check["id"] for check in json.loads(probe.stdout)["checks"]} == {"app-zone", "app-integration", "app-validation"}
    tree = box.cut("proof")
    (tree / "app/a.txt").write_text("proof change\n")
    box.jj("commit", "-m", "proof change", cwd=tree)
    box.land("join", "proof")
    box.land("zit", "app")
    assert box.jj("log", "--no-graph", "-r", "zone/app", "-T", "description").stdout.strip() == "receipts: G4"
    g4_files = box.git("ls-tree", "-r", "--name-only", "zone/app", "validation/jin/app-zone").stdout.splitlines()
    # ccjin writes the receipt (<id>.json) and its test-name list (tests-<hash>.txt); the receipt names the id.
    g4_receipts = [path for path in g4_files if path.endswith(".json")]
    assert len(g4_receipts) == 1
    g4_receipt = Path(g4_receipts[0]).stem
    _, change, commit = box.land("squash", "app", "-m", "proof squash").stdout.split()
    box.land("approve", change, commit)
    box.land("land-change", change)
    box.land("g7-run")
    g7_files = list((box.team / "jj-integration/validation/jin/app-integration").glob("*.json"))
    assert len(g7_files) == 1
    g7_receipt = g7_files[0].stem
    box.land("land-verdict", "pass")
    published = box.commit_id("main")
    assert box.jj("log", "--no-graph", "-r", published, "-T", "description").stdout.strip() == "receipts: G7"
    row = json.loads((box.land_dir / "v55-published.jsonl").read_text().splitlines()[-1])
    assert row["g6"]["commit"] == commit
    assert {item["check"]: (item["verdict"], item["receipt"]) for item in row["g6"]["checks"]} == {
        "app-zone": ("proven", g4_receipt), "app-integration": ("unproven", None), "app-validation": ("unproven", None)}
    assert row["g8"]["commit"] == published
    assert {item["check"]: (item["verdict"], item["receipt"]) for item in row["g8"]["checks"]} == {
        "app-zone": ("proven", g4_receipt), "app-integration": ("proven", g7_receipt), "app-validation": ("unproven", None)}
    published_files = box.git("ls-tree", "-r", "--name-only", published, "validation/jin").stdout.splitlines()
    assert set(g4_files) <= set(published_files)
    box.land("validate-run", "--once")
    result = json.loads((box.land_dir / "validation-results.jsonl").read_text().splitlines()[-1])
    assert result["commit"] == published
    assert result.get("ccjin", {}).get("validation") == 0
