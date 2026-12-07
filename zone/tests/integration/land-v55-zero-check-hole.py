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
    ("app", ["app/tests/test_z.py", "app/tests/test_a.py"], [], 3, "FAIL", "app/tests/test_a.py"),
    ("app", [], [], 0, "PASS", None),
    ("orc", ["other/tests/test_orc.py"], ["other/tests"], 3, "FAIL", "other/tests/test_orc.py"),
    ("orc", ["other/source.py"], ["other/source.py"], 0, "PASS", None),
], ids=["holds-tests", "no-tests", "orc-holds-tests", "orc-no-tests"])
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
        path.write_text("def test_example(): pass\n" if first else "value = 1\n")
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
        assert first in result.stdout
    else:
        assert "no zone tests" in result.stdout
    assert not marker.exists()
    assert not calls.exists() or {"run", "status"}.isdisjoint(calls.read_text().splitlines())
