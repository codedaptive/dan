"""Sandbox and external ccjin probes shared by the G4, G7 and G9 receipt tests.

This setup exceeds 150 lines because it holds the shared probes for these integration tests.
"""
import importlib
import os

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
sandbox = sets_setup.sandbox
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark


def configure(box, scenario, ccjin=True, version=None):
    if ccjin:
        (box.repo / "jin.toml").write_text(
            '[[check]]\nid = "app-integration"\nkind = "command"\nlevel = "integration"\n'
            'run = ["true"]\ncovers = ["app/"]\n' if scenario.startswith("cover") else "# checks\n")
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
import json, pathlib, subprocess, sys
cwd = pathlib.Path.cwd()
merge = subprocess.run(["/opt/homebrew/bin/jj", "log", "--no-graph", "-r", "@", "-T", "commit_id"],
                       capture_output=True, text=True, check=True).stdout
parents = subprocess.run(["/opt/homebrew/bin/jj", "log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\\\n"'],
                         capture_output=True, text=True, check=True).stdout.splitlines()
with pathlib.Path({str(log)!r}).open("a") as out:
    out.write(json.dumps({{"argv": sys.argv[1:], "cwd": str(cwd), "merge": merge, "parents": parents,
                          "lib": (cwd / "lib/l.txt").read_text()}}) + "\\n")
scenario = {scenario!r}
if sys.argv[1] == "--version":
    print("ccjin {version or '0.3.0'} (build abc)")
    sys.exit(0)
if sys.argv[1] == "proven":
    print(json.dumps({{"verb": "proven", "commit": sys.argv[2], "checks": [], "problems": [], "exit": 0}}))
    sys.exit(0)
if sys.argv[1] == "status":
    if scenario == "status-not-json":
        print("not json")
        sys.exit(2)
    if scenario == "status-error":
        print(json.dumps({{"error": "bad configuration", "checks": []}}))
        sys.exit(2)
    if scenario == "status-no-checks":
        print(json.dumps({{"verb": "status", "problems": []}}))
        sys.exit(2)
    empty = scenario in ("no-zone-check", "problems-empty") or (scenario == "integration-empty" and sys.argv[3] == "integration")
    if scenario.startswith("cover") and sys.argv[3] == "integration":
        empty = scenario == "cover-empty" or not {{"app/a.txt", "."}} & set(sys.argv[4:])
    problem = scenario.startswith("problems")
    code = 2 if empty or problem else 6
    checks = [] if empty else [{{"id": "app-integration" if scenario.startswith("cover") and sys.argv[3] == "integration" else "a-zone",
                                 "kind": "command", "level": sys.argv[3], "verdict": "unproven"}}]
    problems = [{{"file": "app/jin.toml", "line": 1, "col": 1, "what": "bad check", "fix": "fix it"}}] if problem else []
    print(json.dumps({{"verb": "status", "commit": None, "checks": checks, "problems": problems,
                      "partial": False, "exit": code,
                      "next": "no check matches: see ccjin checks" if empty else "ccjin run"}}))
    sys.exit(code)
if scenario.startswith("problems"):
    print("ccjin: bad check")
    sys.exit(2)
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


def configure_proven(box, case):
    fake = box.root / "fake-ccjin-bin"
    fake.mkdir()
    log = box.root / "ccjin-argv.jsonl"
    program = fake / "ccjin"
    program.write_text(f'''#!/usr/bin/env python3
import json, sys
with open({str(log)!r}, "a") as f: f.write(json.dumps(sys.argv[1:]) + "\\n")
if {case!r} == "invalid":
    print("not-json")
    sys.exit(2)
print(json.dumps({{"verb": "proven", "commit": sys.argv[2], "checks": [
    {{"id": "i", "kind": "test", "level": "integration", "verdict": "proven", "receipt": "2884a7a6bc875e1b"}},
    {{"id": "u", "kind": "", "level": None, "verdict": "unproven", "receipt": None}}],
    "problems": [], "partial": False, "exit": 6}}))
sys.exit(6)
''')
    program.chmod(0o755)
    box.env["PATH"] = f'{fake}{os.pathsep}{box.env["PATH"]}'
    return log


def configure_validation_fake(box, case):
    fake = box.root / "fake-bin"
    fake.mkdir()
    log = box.root / "ccjin.jsonl"
    program = fake / "ccjin"
    program.write_text(f'''#!/usr/bin/env python3
import json, pathlib, subprocess, sys
args = sys.argv[1:]
root = pathlib.Path.cwd()
commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
with pathlib.Path({str(log)!r}).open("a") as out:
    out.write(json.dumps({{"args": args, "cwd": str(root), "commit": commit}}) + "\\n")
case = {case!r}
if args[0] == "status":
    checks = [] if case in ("no-checks", "problem") else [{{"id": "validation", "level": "validation"}}]
    problems = [{{"what": "bad check"}}] if case == "problem" else []
    print(json.dumps({{"checks": checks, "problems": problems, "exit": 2 if problems or not checks else 6}}))
    sys.exit(2 if problems or not checks else 6)
if args[0] == "proven":
    if case == "proven-not-json":
        print("not-json")
        sys.exit(2)
    checks = [{{"id": "stale", "verdict": "unproven"}}, {{"id": "disputed", "verdict": "disputed"}},
              {{"id": "done", "verdict": "proven"}}] if case in ("receipts", "rerun-exit-2", "rerun-exit-4") else []
    print(json.dumps({{"verb": "proven", "commit": args[1], "checks": checks, "problems": [], "exit": 6 if checks else 0}}))
    sys.exit(6 if checks else 0)
folder = root / "validation/jin"
folder.mkdir(parents=True, exist_ok=True)
(folder / "new.json").write_text("new\\n")
(folder / "keep.json").write_text("after\\n")
(folder / "old.json").unlink(missing_ok=True)
if args[1:] == ["--level", "validation"]:
    sys.exit(2 if case in ("problem", "validation-exit-2") else 4 if case == "validation-exit-4" else 0)
sys.exit(2 if case == "rerun-exit-2" else 4 if case == "rerun-exit-4" else 0)
''')
    program.chmod(0o755)
    return fake, log


@pytest.fixture
def g7_box(tmp_path, repository_seed, request):
    scenario, ids, *versions = request.param
    box = sets_setup.helpers.TeamSandbox(tmp_path, repository_seed)
    log = configure(box, scenario, ccjin=scenario != "non-ccjin", version=versions[0] if versions else None)
    box.manifest.write_text(box.manifest.read_text().replace(
        'path = "app"\nowns = ["app"]', 'path = "app"\nowns = ["app"]\ntest = "true"').replace(
        'deps = ["lib"]\n[[lanes]]\nname = "lib"\npath = "lib"\n', '')
        + '\n[env]\nZONE_CHECK_CMD = "true"\n')
    if ids is not None:
        lane = 'glob = "ap*"' if ids == "glob" else 'path = "."\nowns = ["app"]'
        if ids != "glob":
            lane += '\njin_checks = { integration = ' + ids + ' }'
        box.manifest.write_text(box.manifest.read_text().replace('path = "app"\nowns = ["app"]', lane))
    for branch in ("integration", "landing"):
        box.git("branch", "-f", branch, "main")
    box.git("push", "origin", "main")
    box.seed = box.git("rev-parse", "main").stdout.strip()
    tree = box.cut("g7work")
    if scenario == "comment-only":
        (tree / "app/notes.md").write_text("# notes\n")
    else:
        (tree / "app/a.txt").write_text("g7 change\n")
    if scenario == "cover-delete":
        (tree / "app/b.txt").unlink()
    box.jj("commit", "-m", "g7 change", cwd=tree)
    if scenario == "no-g7":
        (tree / "app/a.txt").write_text("app seed\n")
        box.jj("commit", "-m", "revert change", cwd=tree)
    box.land("join", "g7work")
    _, change, commit = box.land("squash", "app", "-m", "g7 squash").stdout.split()
    box.land("approve", change, commit)
    return box, change, log
