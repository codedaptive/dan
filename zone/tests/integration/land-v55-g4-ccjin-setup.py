"""Sandbox and external ccjin probe for the G4 receipt tests."""
import importlib
import os

sets_setup = importlib.import_module("land-v55-sets-setup")
sandbox = sets_setup.sandbox
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark


def configure(box, scenario, ccjin=True):
    if ccjin:
        (box.repo / "jin.toml").write_text("# checks\n")
        receipts = box.repo / "validation/jin"
        receipts.mkdir(parents=True)
        (receipts / "old.json").write_text("old\n")
        (receipts / "keep.json").write_text("before\n")
        box.git("add", "jin.toml", "validation")
        box.git("commit", "-qm", "seed receipts")
        box.manifest.write_text(box.manifest.read_text().replace(
            'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml", "validation"]'))
    with box.manifest.open("a") as manifest:
        manifest.write('test = "true"\n')
    fake = box.root / "fake-bin"
    fake.mkdir()
    log = box.root / "ccjin.log"
    program = fake / "ccjin"
    program.write_text(f'''#!/usr/bin/env python3
import json, pathlib, sys
cwd = pathlib.Path.cwd()
with pathlib.Path({str(log)!r}).open("a") as out:
    out.write(json.dumps({{"argv": sys.argv[1:], "cwd": str(cwd),
                          "lib": (cwd / "lib/l.txt").read_text()}}) + "\\n")
scenario = {scenario!r}
if sys.argv[1] == "status":
    empty = scenario == "no-zone-check"
    code = 2 if empty else 6
    checks = [] if empty else [{{"id": "a-zone", "kind": "command", "level": "zone", "verdict": "unproven"}}]
    print(json.dumps({{"verb": "status", "commit": None, "checks": checks, "problems": [],
                      "partial": False, "exit": code,
                      "next": "no check matches: see ccjin checks" if empty else "ccjin run"}}))
    sys.exit(code)
receipts = cwd / "validation/jin"
receipts.mkdir(parents=True, exist_ok=True)
(receipts / (sys.argv[-1] + ".json" if scenario == "set" else "new.json")).write_text("new\\n")
if scenario == "receipts":
    (receipts / "keep.json").write_text("after\\n")
    (receipts / "old.json").unlink()
if scenario == "stray":
    (cwd / "app/stray.txt").write_text("stray\\n")
sys.exit(2 if scenario == "run-exit-2" else 4 if scenario == "no-tests" else 1 if scenario == "failure" else 0)
''')
    program.chmod(0o755)
    box.env["PATH"] = f'{fake}{os.pathsep}{box.env["PATH"]}'
    return log
