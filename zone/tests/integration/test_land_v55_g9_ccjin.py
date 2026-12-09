"""G9's local validation receipts and a real-ccjin push-up."""
import importlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-sets-setup")
ccjin_setup = importlib.import_module("land-v55-g4-ccjin-setup")
sandbox = setup.sandbox
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark

loader = importlib.machinery.SourceFileLoader('cl_g9_ccjin_validate', str(Path(__file__).resolve().parents[3] / 'bin/codeteam-land'))
cl_validate = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl_validate)


@pytest.mark.parametrize("case,integration_exit,validation_exit", [
    ("receipts", 0, 0),
    ("ran-nothing", 0, 0),
    ("no-checks", "no checks", "no checks"),
    ("non-ccjin", None, None),
])
def test_validate_run_ccjin(sandbox, case, integration_exit, validation_exit):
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
    with box.manifest.open("a") as manifest:
        manifest.write(f'\n[land.validate]\nlocal = true\npath = {json.dumps(str(clone))}\nsuite = "true"\ntoolchain = ["true"]\n')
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
    if not ccjin:
        assert row["result"] == "pass" and "ccjin" not in row
        assert not calls and not held
        return
    assert row.get("ccjin") == {"integration": integration_exit, "validation": validation_exit}
    assert row["result"] == ("unproven" if case == "ran-nothing" else "pass")
    if case == "ran-nothing":
        assert "integration-fresh" in row["detail"] and "validation-fresh" in row["detail"]
    assert all(call["cwd"] == str(clone) and call["commit"] == commit for call in calls)
    statuses = [(["status", "--level", level, "--json"], level) for level in ("integration", "validation")]
    attempts = 2 if case == "ran-nothing" else 1
    assert [(call["args"], call["group"]) for call in calls if call["args"][0] == "status"] == (
        statuses * attempts * (1 if case == "no-checks" else 2))
    runs = [call for call in calls if call["args"][0] == "run"]
    assert [(call["args"], call["group"]) for call in runs] == ([] if case == "no-checks" else [
        (["run", "--level", "integration"], "integration"), (["run", "--level", "validation"], "validation")] * attempts)
    assert {check for call in runs for check in call["started"]} == (
        set() if case in ("no-checks", "problem") else {"integration-fresh", "validation-fresh"})
    if case == "receipts":
        assert held == {"validation/jin/new.json": b"new\n", "validation/jin/keep.json": b"after\n", "validation/jin/old.json": None}


@pytest.mark.parametrize("levels,check_result,tail,outcome,runs,finding", [
    ([(0, 2), (0, 2)], "pass", "", "broken", 2, None),
    ([(0, 3), (0, 3)], "pass", "", "broken", 2, None),
    ([(0, 4), (0, 4)], "pass", "", "broken", 2, None),
    ([(0, 5), (0, 5)], "pass", "", "broken", 2, None),
    ([(0, 6), (0, 6)], "pass", "", "unproven", 2, None),
    ([(0, 7), (0, 7)], "pass", "", "broken", 2, None),
    ([(4, 0), (4, 0)], "pass", "", "broken", 2, None),
    ([(1, 5)], "pass", "FAILED MODULES: app/test.js", "fail", 1, "app/test.js"),
    ([(0, 5), (0, 0)], "pass", "", "pass", 2, None),
    ([(0, 5), (0, 1)], "pass", "FAILED MODULES: app/test.js", "fail", 2, "app/test.js"),
    (None, "fail", "", "fail", 1, "suite"),
    (None, "hung", "", "hung", 1, "suite"),
    (None, "hung", "FAILED MODULES: app/test.js", "hung", 1, "app/test.js"),
    ([(0, 1)], "pass", "", "fail", 1, "suite"),
], ids=["exit-2", "exit-3", "exit-4", "exit-5", "exit-6", "exit-7", "integration-exit-4",
        "failed-check-beats-broken", "retry-pass", "retry-fail", "non-ccjin-suite-fails-and-files",
        "non-ccjin-suite-hangs-and-files", "non-ccjin-hung-named", "ccjin-fail-suite"])
def test_validate_one_broken_runs(monkeypatch, tmp_path, levels, check_result, tail, outcome, runs, finding):
    shared = importlib.import_module("land-v55-setup")
    cl = shared.land_module(monkeypatch, tmp_path, "cl_broken_runs")
    roots = 'root_files = ["jin.toml"]\n' if levels is not None else ''
    with shared.v55_team(tmp_path, cl, land_extra=roots) as team:
        team.notify = Mock()
        commit = shared.git_out(team.repo, "rev-parse", "HEAD")
        if outcome == "broken":
            p, x = "a" * 40, "b" * 40
            (team.dir / "validation-results.jsonl").write_text(json.dumps(
                {"time": "2026-12-07T00:00:00+00:00", "commit": p, "result": "pass", "tests": []}) + "\n")
            (team.dir / cl.PUBLISHED_FILE).write_text("".join(
                json.dumps({"commit": c, "zone": "app", "change_id": c}) + "\n" for c in (p, x, commit)))
        (Path.home() / "land-check-logs").mkdir()
        tier = {"local": True, "host": "local", "path": str(team.repo), "suite": "true"}
        calls = []

        def check_at(team_arg, tier_arg, target, *args, **kwargs):
            calls.append(target)
            return {"hash": target, "result": check_result, "tail": tail if levels is None else "",
                    "time": "2026-12-07T00:00:00+00:00", "seconds": 1}

        monkeypatch.setattr(cl, "check_at", check_at)
        if levels is not None:
            fake = tmp_path / "fake-bin"
            fake.mkdir()
            log = tmp_path / "ccjin-runs.jsonl"
            tool = fake / "ccjin"
            tool.write_text(f'''#!/usr/bin/env python3
import json, pathlib, sys
args = sys.argv[1:]
if args[0] == "status":
    marker = pathlib.Path({str(tmp_path)!r}) / ("ran-" + args[2])
    print(json.dumps({{"checks": [{{"id": "check", "verdict": "proven" if marker.exists() else "unproven"}}]}}))
    sys.exit(0)
p = pathlib.Path({str(log)!r})
previous = p.read_text().splitlines() if p.exists() else []
level = args[-1]
with p.open("a") as f:
    f.write(json.dumps(level) + "\\n")
code = {levels!r}[min(len(previous) // 2, {len(levels) - 1})][0 if level == "integration" else 1]
if code == 1:
    print({tail!r})
if code == 0:
    (pathlib.Path({str(tmp_path)!r}) / ("ran-" + level)).touch()
sys.exit(code)
''')
            tool.chmod(0o755)
            monkeypatch.setenv("PATH", f'{fake}{os.pathsep}{os.environ["PATH"]}')
        row = cl.validate_one(team, tier, commit)
        recorded = cl.validation_rows(team)
        assert len(recorded) == (2 if outcome == "broken" else 1) and recorded[-1] == row
        assert row["result"] == outcome
        if outcome == "unproven":
            assert row["detail"].endswith("after ccjin run: check")
        assert calls == [commit] * runs
        if levels is not None:
            assert [json.loads(line) for line in log.read_text().splitlines()] == ["integration", "validation"] * runs
        findings = cl.load_findings(team, "validation")
        if finding is not None:
            # A hung run also files "suite" when it names a different test.
            assert sorted(item["test"] for item in findings) == sorted(
                [finding] + (["suite"] if outcome == "hung" and finding != "suite" else []))
            assert all(call.args[1] == "REQUEST" and "FIX-FORWARD" in call.args[2]
                       for call in team.notify.call_args_list)
            assert team.notify.call_args_list
        else:
            assert findings == []
            if outcome == "broken":
                assert not (team.dir / cl.BISECT_FILE).exists()
            assert [(call.args[0], call.args[1]) for call in team.notify.call_args_list] == (
                [("creator", "NOTE")] if outcome in ("broken", "unproven") else [])


def test_non_ccjin_suite_failure_bisects(monkeypatch, tmp_path):
    shared = importlib.import_module("land-v55-setup")
    cl = shared.land_module(monkeypatch, tmp_path, "cl_suite_bisect")
    with shared.v55_team(tmp_path, cl) as team:
        team.notify = Mock()
        p, x, d = "a" * 40, "b" * 40, "c" * 40
        (team.dir / "validation-results.jsonl").write_text(json.dumps(
            {"time": "2026-12-07T00:00:00+00:00", "commit": p, "result": "pass", "tests": []}) + "\n")
        # Publishes after the pass p put x between the pass and the failure at d.
        (team.dir / cl.PUBLISHED_FILE).write_text("".join(json.dumps({"commit": c, "zone": "app", "change_id": c}) + "\n"
                                                       for c in (p, x, d)))
        tier = {"local": True, "host": "local", "path": str(team.repo), "suite": "true"}
        calls = []

        def check_at(team_arg, tier_arg, target, *args, **kwargs):
            calls.append(target)
            return {"hash": target, "result": "fail" if target == d else "pass", "tail": "",
                    "time": "2026-12-07T00:02:00+00:00", "seconds": 1}

        monkeypatch.setattr(cl, "check_at", check_at)
        row = cl.validate_one(team, tier, d)
        assert row["result"] == "fail"
        assert calls == [d, x]
        assert [item["test"] for item in cl.load_findings(team, "validation")] == ["suite"]
        probes = [json.loads(line) for line in (team.dir / cl.BISECT_FILE).read_text().splitlines()]
        assert [probe["from"] for probe in probes] == [p]


def test_broken_validation_never_moves_last_pass(monkeypatch, tmp_path):
    shared = importlib.import_module("land-v55-setup")
    cl = shared.land_module(monkeypatch, tmp_path, "cl_broken_last_pass")
    with shared.v55_team(tmp_path, cl) as team:
        team.notify = Mock()
        p, c, d = "a" * 40, "b" * 40, "c" * 40
        rows = [{"time": "2026-12-07T00:00:00+00:00", "commit": p, "result": "pass", "tests": []},
                {"time": "2026-12-07T00:01:00+00:00", "commit": c, "result": "broken", "tests": []}]
        (team.dir / "validation-results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        (team.dir / cl.PUBLISHED_FILE).write_text("".join(json.dumps({"commit": x, "zone": "app", "change_id": x}) + "\n"
                                                       for x in (p, c, d)))
        tier = {"local": True, "host": "local", "path": str(team.repo), "suite": "true"}
        calls = []

        def check_at(team_arg, tier_arg, target, *args, **kwargs):
            calls.append(target)
            return {"hash": target, "result": "fail" if target == d else "pass",
                    "tail": "FAILED MODULES: app/test.js" if target == d else "",
                    "time": "2026-12-07T00:02:00+00:00", "seconds": 1}

        monkeypatch.setattr(cl, "check_at", check_at)
        assert cl.stage6_passed(rows, c) is False
        assert cl.validate_due(rows, c, 1796601720, 60) is False
        row = cl.validate_one(team, tier, d)
        assert row["result"] == "fail"
        assert [item["test"] for item in cl.load_findings(team, "validation")] == ["app/test.js"]
        probes = [json.loads(line) for line in (team.dir / cl.BISECT_FILE).read_text().splitlines()]
        assert calls == [d, c]
        assert [probe["from"] for probe in probes] == [p]


def test_real_ccjin_pushup_and_validation(sandbox):
    box = sandbox
    # ~/.local/bin/ccjin is a temporary queue script (until ccjin #5336): each call waits until one of its ten slots is
    # free, and the run holding this test already holds one of them. It also finds its binary under $HOME, which this
    # test moves. So pick the real binary (else the ccjin on PATH) before HOME and PATH change, and link it first on
    # PATH, so every inner ccjin skips the queue. The ccjin-real branch goes when the queue goes.
    real = Path.home() / ".local/bin/ccjin-real"
    binary = real if real.exists() else Path(shutil.which("ccjin"))
    tool_dir = box.root / "ccjin-bin"
    tool_dir.mkdir()
    (tool_dir / "ccjin").symlink_to(binary)
    assert box.run([binary, "--version"]).stdout.split()[0] == "ccjin"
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
    box.env["PATH"] = f'{tool_dir}{os.pathsep}{box.env["PATH"]}'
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
    assert result["result"] == "pass"


@pytest.mark.parametrize('scenario,expected', [('unproven', 'unproven'), ('retry-pass', 'pass')])
def test_validate_one_unproven(tmp_path, monkeypatch, scenario, expected):
    team, tier, commit, binary, log = ccjin_fixture(tmp_path, monkeypatch, scenario)
    with patch.object(cl_validate, 'check_at', return_value={'result': 'pass', 'time': 'now'}), \
         patch.object(cl_validate, 'find_tool', return_value=(str(binary), [])), \
         patch.object(cl_validate, 'validation_test_rows', return_value=[]), \
         patch.object(cl_validate, 'bisect_blame', return_value=None), \
         patch.object(cl_validate, 'apply_validation_findings') as findings, \
         patch.object(cl_validate, 'open_validation_finding') as opened:
        row = cl_validate.validate_one(team, tier, commit)
        assert row['result'] == expected
        if scenario == 'unproven':
            assert 'integration-x' in row['detail'] and 'validation-y' in row['detail']
            findings.assert_not_called()
            opened.assert_not_called()
            assert [(c.args[0], c.args[1]) for c in team.notify.call_args_list] == [('creator', 'NOTE')]
            assert commit[:10] in team.notify.call_args.args[2]
            assert 'integration-x' in team.notify.call_args.args[2]
            second = cl_validate.validate_one(team, tier, commit)
            assert second['result'] == 'unproven'
            assert team.notify.call_count == 1
        rows = [json.loads(line) for line in (tmp_path / 'validation-results.jsonl').read_text().splitlines()]
        assert rows == ([row, second] if scenario == 'unproven' else [row])
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    runs = [call for call in calls if call['args'][0] == 'run']
    assert [call['args'][2] for call in runs] == ['integration', 'validation'] * (4 if scenario == 'unproven' else 2)


def ccjin_fixture(tmp_path, monkeypatch, scenario):
    clone = tmp_path / 'clone'
    clone.mkdir()
    subprocess.run(['git', 'init', '-q', str(clone)], check=True)
    subprocess.run(['git', '-C', str(clone), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '--allow-empty', '-qm', 'test'], check=True)
    commit = subprocess.run(['git', '-C', str(clone), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    home = tmp_path / 'home'
    (home / 'land-check-logs').mkdir(parents=True)
    monkeypatch.setenv('HOME', str(home))
    log = tmp_path / 'calls.jsonl'
    binary = tmp_path / 'ccjin'
    binary.write_text(f'''#!/usr/bin/env python3
import json, os, pathlib, sys
args = sys.argv[1:]
level = args[2]
log = pathlib.Path({str(log)!r})
previous = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
with log.open('a') as f:
    f.write(json.dumps({{'args': args, 'cwd': os.getcwd(), 'group': os.environ.get('CODETEAM_TEST_GROUP')}}) + "\\n")
scenario = {scenario!r}
if args[0] == 'status':
    count = sum(c['args'] == ['run', '--level', level] for c in previous)
    verdict = 'proven' if scenario in ('proven', 'problems') and count or scenario == 'retry-pass' and count >= 2 else 'unproven'
    checks = [] if scenario == 'no-checks' else [{{'id': level + ('-x' if level == 'integration' else '-y'), 'verdict': verdict}}]
    problems = [{{'what': 'bad receipt'}}] if scenario == 'problems' and count else []
    print(json.dumps({{'checks': checks, 'problems': problems}}))
    sys.exit(0)
sys.exit(1 if scenario == 'fail' and level == 'integration' else 0)
''')
    binary.chmod(0o755)
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, manifest=tmp_path / 'team.toml',
                           m={'env': {'TMPDIR': str(tmp_path)}}, cfg={}, lab=True, notify=Mock(),
                           c=lambda key, default=None: ['jin.toml'] if key == 'root_files' else default)
    return team, {'local': True, 'path': str(clone)}, commit, binary, log


@pytest.mark.parametrize('scenario,expected', [
    ('proven', 'pass'), ('unproven', 'unproven'), ('no-checks', 'pass'), ('fail', 'fail'), ('problems', 'error'),
])
def test_ccjin_validate(tmp_path, monkeypatch, scenario, expected):
    team, tier, commit, binary, log = ccjin_fixture(tmp_path, monkeypatch, scenario)
    with patch.object(cl_validate, 'check_at', return_value={'result': 'pass', 'time': 'now'}), \
         patch.object(cl_validate, 'find_tool', return_value=(str(binary), [])):
        result = cl_validate.ccjin_validate(team, tier, commit)
    assert result['result'] == expected
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert all(call['cwd'] == tier['path'] and call['group'] == call['args'][2] for call in calls)
    if scenario == 'unproven':
        assert 'integration-x' in result['detail'] and 'validation-y' in result['detail']
    if scenario == 'no-checks':
        assert not [call for call in calls if call['args'][0] == 'run']
    if scenario == 'problems':
        assert 'bad receipt' in result['detail']
        assert [call['args'][2] for call in calls if call['args'][0] == 'run'] == ['integration', 'validation']
