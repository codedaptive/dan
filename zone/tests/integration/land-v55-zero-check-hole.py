import importlib
import json
import os
import shlex
import shutil
import subprocess

import pytest

setup = importlib.import_module("land-v55-g4-ccjin-setup")
sandbox = setup.sandbox
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark


@pytest.mark.parametrize("zone,files,owns,exit_code,verdict,first", [
    ("app", ["app/tests/integration/test_z.py", "app/tests/integration/test_a.py"], [],
     3, "FAIL", "app/tests/integration/test_a.py"),
    ("app", ["app/Tests/Integration/x_test.py"], [], 3, "FAIL", "app/Tests/Integration/x_test.py"),
    ("app", ["app/tests/test_a.py", "app/tests/unit/test_b.py"], [], 0, "PASS", None),
    ("app", ["app/tests/validation/test_v.py"], [], 0, "PASS", None),
    ("app", [], [], 0, "PASS", None),
    ("orc", ["other/tests/integration/test_orc.py"], ["other/tests"],
     3, "FAIL", "other/tests/integration/test_orc.py"),
    ("orc", ["other/source.py"], ["other/source.py"], 0, "PASS", None),
], ids=["holds-tests", "mixed-case-integration", "unit-only", "validation-only", "no-tests",
        "orc-holds-tests", "orc-no-tests"])
def test_zit_no_zone_check(sandbox, zone, files, owns, exit_code, verdict, first):
    box = sandbox
    marker = box.root / "ccjin-ran"
    calls = box.root / "ccjin-calls"
    real_ccjin = shutil.which("ccjin", path=box.env["PATH"])
    assert real_ccjin is not None
    wrapper = box.root / "ccjin-bin"
    wrapper.mkdir()
    (wrapper / "ccjin").write_text(
        f'#!/bin/sh\nprintf "%s\\n" "$1" >> {shlex.quote(str(calls))}\n'
        f'exec {shlex.quote(real_ccjin)} "$@"\n')
    (wrapper / "ccjin").chmod(0o755)
    box.env["PATH"] = str(wrapper) + os.pathsep + box.env["PATH"]
    (box.repo / "jin.toml").write_text(
        '[[check]]\nid = "unit-only"\nkind = "command"\nlevel = "unit"\n'
        f'run = ["touch", {json.dumps(str(marker))}]\n')
    (box.repo / "app/jin.toml").write_text("")
    for name in files:
        path = box.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("value = 1\n" if name == "other/source.py" else "def test_example(): pass\n")
    box.git("add", "jin.toml", "app", "other")
    box.git("commit", "-qm", "zone inputs")
    box.manifest.write_text(
        f'orchestrator_owns = {json.dumps(owns)}\n' + box.manifest.read_text().replace(
            'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml"]'))
    box.cut("zero-check")
    result = subprocess.run(
        [str(setup.sets_setup.helpers.LAND), str(box.manifest), "zit", zone],
        cwd=box.repo, env=box.env, capture_output=True, text=True,
    )
    assert result.returncode == exit_code, result.stdout + result.stderr
    assert f"zit {zone}: {verdict}" in result.stdout
    if first:
        assert (f"zit {zone}: FAIL: holds test file {first} and selects no zone check; "
                "the zone needs a zone check for its tests") in result.stdout
    else:
        assert f"zit {zone}: no zone integration tests" in result.stdout
    rows = [json.loads(line) for line in (box.land_dir / "landed.log").read_text().splitlines()]
    row = next(row for row in rows if row.get("zit") == f"zone/{zone}")
    assert row["ccjin"] == (8 if first else None)
    assert not marker.exists()
    assert not calls.exists() or {"run", "status"}.isdisjoint(calls.read_text().splitlines())
