# codechi:test zit
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

from dan.landing.checks.set_check import tool_check_set
from dan.landing.folders.checks import carry_tool_check, require_tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.folders.set_source import set_source
from dan.landing.folders.set_tool_check import set_tool_check
from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.shared.records import save_record
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing
from test_landing_sets_held import make_held_set_case, standin_ting


@pytest.fixture
def set_setup(tmp_path, monkeypatch):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_SSH_COMMAND": "",
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(where, *args):
        return subprocess.run(["git", *args], cwd=where, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    (repo / "tao.toml").write_text("")
    (repo / "a.txt").write_text("base a\n")
    (repo / "b.txt").write_text("base b\n")
    (repo / "shared.txt").write_text("".join(f"line {i}\n" for i in range(1, 13)))
    git(repo, "add", ".")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    trees = {wo: tmp_path / wo for wo in ("A", "B")}
    for wo, tree in trees.items():
        git(repo, "worktree", "add", "-b", f"request/{wo}", str(tree), base)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\ncheck_rules = "tao.toml"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    (team.dir / "v55-sets.json").write_text(json.dumps({"NAME": {"named": "2026-12-23", "members": [
        {"zone": "a", "wo": "A"}, {"zone": "b", "wo": "B"}]}}))
    for wo, tree in trees.items():
        team.save_wo({"zone": wo.lower(), "wo": wo, "workspace": wo, "tree": str(tree)})
    monkeypatch.setattr(ports, "request_partners", lambda team, zone, wo: ["partner"])
    monkeypatch.setattr(ports, "wuji_base", lambda tree: base)
    calls = tmp_path / "calls.jsonl"
    slot = tmp_path / "codeteam-slot"
    slot.write_text(
        f"#!{sys.executable}\n"
        "import json, pathlib, subprocess, sys\n"
        "if sys.argv[1:] == ['cctao', '--version']:\n"
        "    print('cctao 1.2.3')\n"
        "    sys.exit(0)\n"
        "if sys.argv[1:3] != ['cctao', 'check']: sys.exit(2)\n"
        f"with open({str(calls)!r}, 'a') as f:\n"
        f"    worktrees = subprocess.check_output(['git', '-C', {str(repo)!r}, 'worktree', 'list', '--porcelain'], text=True)\n"
        "    f.write(json.dumps({'cwd': str(pathlib.Path.cwd()), 'argv': sys.argv[1:], 'worktrees': worktrees}) + '\\n')\n"
        "findings = []\n"
        "for path in subprocess.check_output(['git', 'ls-files'], text=True).splitlines():\n"
        "    for line, text in enumerate(pathlib.Path(path).read_text().splitlines(), 1):\n"
        "        for marker in ('FIND_A', 'FIND_B'):\n"
        "            if marker in text:\n"
        "                findings.append({'severity': 'error', 'kind': 'quality', 'rule': marker, "
        "'what': marker, 'path': path, 'line': line})\n"
        "code = 1 if findings else 0\n"
        "print(json.dumps({'exit': code, 'findings': findings}))\n"
        "sys.exit(code)\n"
    )
    slot.chmod(0o755)
    monkeypatch.setattr(ports, "find_tool", lambda name: (str(slot) if name == "codeteam-slot" else None,
                                                         ("PATH", "home")))

    return SimpleNamespace(ports=ports, team=team, repo=repo, trees=trees, git=git, calls=calls,
                           manifest=manifest, base=base)


@pytest.fixture
def set_case(set_setup):
    ports, team, repo, trees, git, calls = (set_setup.ports, set_setup.team, set_setup.repo, set_setup.trees,
                                           set_setup.git, set_setup.calls)

    def build(kind="separate"):
        a, b = trees["A"], trees["B"]
        if kind == "shared":
            lines = (a / "shared.txt").read_text().splitlines(keepends=True)
            lines.insert(1, "FIND_A\n")
            (a / "shared.txt").write_text("".join(lines))
            lines = (b / "shared.txt").read_text().splitlines(keepends=True)
            lines[9] = "FIND_B\n"
            (b / "shared.txt").write_text("".join(lines))
        elif kind in ("own-path", "member-path"):
            (a / "a.txt").write_text("change A\n")
            (b / "b.txt").write_text("FIND_B\n")
            tree = a if kind == "own-path" else b
            lines = (tree / "shared.txt").read_text().splitlines(keepends=True)
            lines[1 if kind == "own-path" else 9] = "request change\n"
            (tree / "shared.txt").write_text("".join(lines))
        elif kind == "conflict":
            for tree, value in ((a, "change A"), (b, "change B")):
                lines = (tree / "shared.txt").read_text().splitlines(keepends=True)
                lines[5] = value + "\n"
                (tree / "shared.txt").write_text("".join(lines))
        else:
            (a / "a.txt").write_text("change A\n")
            if kind != "empty":
                (b / "b.txt").write_text("FIND_B\n")
        for wo, tree in trees.items():
            if wo == "B" and kind == "empty":
                continue
            git(tree, "add", ".")
            git(tree, "commit", "-m", f"request {wo}")
        return SimpleNamespace(ports=ports, team=team, repo=repo, trees=trees, git=git, calls=calls,
                               records={wo: team.dir / "checks" / f"{wo}.jsonl" for wo in trees})

    return build


def test_tool_check_set_waits_for_set_lock(set_case):
    case = set_case()
    started = [Event(), Event()]

    def check(event):
        event.set()
        return tool_check_set(case.ports, case.team, "NAME")

    with ThreadPoolExecutor(max_workers=2) as pool:
        with case.ports.file_lock(case.team.dir / "v55-set-NAME.lock"):
            checks = [pool.submit(check, event) for event in started]
            for event in started:
                event.wait()
            done, _ = wait(checks, timeout=3)
            assert not done
            assert not any(path.exists() for path in case.records.values())
            tree = case.trees["A"]
            (tree / "a.txt").write_text("new A pin\n")
            case.git(tree, "add", "a.txt")
            case.git(tree, "commit", "-m", "move A pin")
            pins = [f"a:A@{case.git(tree, 'rev-parse', 'HEAD')}",
                    f"b:B@{case.git(case.trees['B'], 'rev-parse', 'HEAD')}"]
        assert [future.result() for future in checks] == [0, 0]
    for path in case.records.values():
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(rows) == 2
        assert all(row["pins"] == pins for row in rows)


def test_cmd_join_waits_for_set_lock(tmp_path, monkeypatch, capsys):
    ports, team, git, repo, _, _, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin")
    standin_ting(tmp_path, ports)
    assert tool_check_set(ports, team, "pair") == 0
    before = git(repo, "rev-parse", "zone/app")
    asked, zit = Event(), Event()
    lock, zit_lock = ports.file_lock, ports.history.zit_lock
    set_lock = team.dir / "v55-set-pair.lock"

    def observe_lock(path, **kwargs):
        if path == set_lock:
            asked.set()
        return lock(path, **kwargs)

    def observe_zit(*args, **kwargs):
        zit.set()
        return zit_lock(*args, **kwargs)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with lock(set_lock):
            monkeypatch.setattr(ports, "file_lock", observe_lock)
            monkeypatch.setattr(ports.history, "zit_lock", observe_zit)
            future = pool.submit(cmd_join, ports, team, SimpleNamespace(wo=wo))
            assert asked.wait(60)
            assert not zit.is_set()
        assert future.result() in (None, 0)
    assert git(repo, "rev-parse", "zone/app") != before
    assert "joined APP" in capsys.readouterr().out


@pytest.mark.parametrize("state", ["live", "retired"])
def test_tool_check_set_pins_compose_once(set_case, state):
    case = set_case()
    if state == "retired":
        path = case.team.dir / SETS_FILE
        record = json.loads(path.read_text())["NAME"]
        record["g4"] = None
        for member in record["members"]:
            member["outcome"] = "released"
        case.ports.files.ensure_folder(case.team.dir / RETIRED_SETS_DIR)
        save_record(case.ports, case.team.dir / RETIRED_SETS_DIR / "NAME.retired.json", record)
        save_record(case.ports, path, {})
    before = case.git(case.repo, "worktree", "list", "--porcelain")
    heads = {wo: case.git(tree, "rev-parse", "HEAD") for wo, tree in case.trees.items()}
    snapshots = {wo: case.git(tree, "status", "--porcelain") for wo, tree in case.trees.items()}
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    calls = [json.loads(line) for line in case.calls.read_text().splitlines()]
    assert len(calls) == 1
    assert not any(line.startswith("worktree ") and "dan-proof-" in line
                   for line in calls[0]["worktrees"].splitlines())
    assert case.git(case.repo, "worktree", "list", "--porcelain") == before
    assert Path(calls[0]["cwd"]) not in (*case.trees.values(), case.repo)
    assert {"a.txt", "b.txt"} <= set(calls[0]["argv"])
    rows = {wo: [json.loads(line) for line in path.read_text().splitlines()]
            for wo, path in case.records.items()}
    assert [len(rows[wo]) for wo in ("A", "B")] == [1, 1]
    a, b = rows["A"][0], rows["B"][0]
    pins = [f"a:A@{heads['A']}", f"b:B@{heads['B']}"]
    assert a["pins"] == b["pins"] == pins
    assert a["patches"] == b["patches"] == sorted([f"a:A@{a['own_patch']}", f"b:B@{b['own_patch']}"])
    assert a["composition"] == b["composition"]
    assert a["pin"] == pins[0] and b["pin"] == pins[1]
    assert a["findings"] == [] and b["findings"] == ["B#1"]
    for wo, tree in case.trees.items():
        assert case.git(tree, "rev-parse", "HEAD") == heads[wo]
        assert case.git(tree, "status", "--porcelain") == snapshots[wo]
    (case.trees["A"] / "a.txt").write_text("another A change\n")
    case.git(case.trees["A"], "add", "a.txt")
    case.git(case.trees["A"], "commit", "-m", "move A pin")
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    rows = {wo: [json.loads(line) for line in path.read_text().splitlines()]
            for wo, path in case.records.items()}
    assert [len(rows[wo]) for wo in ("A", "B")] == [2, 2]
    assert rows["A"][-1]["composition"] == rows["B"][-1]["composition"] != a["composition"]
    assert len(case.calls.read_text().splitlines()) == 2


@pytest.mark.parametrize("kind,name,token", [
    pytest.param("conflict", "NAME", "shared.txt", id="pins-conflict"),
    pytest.param("empty", "NAME", "b:B has an empty own diff", id="empty-own-diff"),
    pytest.param("separate", "MISSING", "no landing set", id="unknown-set"),
])
def test_tool_check_set_could_not_run(set_case, capsys, kind, name, token):
    case = set_case(kind)
    assert tool_check_set(case.ports, case.team, name) == 2
    last = capsys.readouterr().out.splitlines()[-1]
    assert last.startswith(f"tool-check --set {name}: REFUSED: the check could not run:")
    assert token in last
    assert all(not path.exists() or not path.read_text() for path in case.records.values())
    assert not case.calls.exists()


@pytest.mark.parametrize("scenario,expected", [
    pytest.param("identical-replay", True, id="identical-replay"),
    pytest.param("base-moved-member-path", False, id="base-moved-member-path"),
    pytest.param("base-moved-own-path", False, id="base-moved-own-path"),
    pytest.param("member-patch-changed", False, id="member-patch-changed"),
    pytest.param("partner-joined-old-ids", True, id="partner-joined-old-ids"),
    pytest.param("partner-joined-replayed", True, id="partner-joined-replayed"),
    pytest.param("partner-joined-not-held", False, id="partner-joined-not-held"),
    pytest.param("partner-holds-old-copy", False, id="partner-holds-old-copy"),
    pytest.param("member-added-after-check", False, id="member-added-after-check"),
    pytest.param("member-removed-from-set", False, id="member-removed-from-set"),
    pytest.param("reach-from-move", False, id="reach-from-move"),
    pytest.param("reach-into-move", False, id="reach-into-move"),
    pytest.param("no-reach", True, id="no-reach"),
    pytest.param("unreadable", False, id="unreadable"),
])
def test_carry_tool_check_set_row(set_case, monkeypatch, capsys, scenario, expected):
    kind = {"base-moved-member-path": "member-path", "base-moved-own-path": "own-path"}.get(scenario, "separate")
    case = set_case(kind)
    target = {"reach-from-move": "b.txt", "reach-into-move": "unrelated.txt"}.get(scenario)
    answers = ({target: json.dumps({"affectedTests": [target], "staleFiles": [],
                                   "completeness": {"complete": True, "reasons": []}})} if target else {})
    if scenario == "unreadable":
        answers = {"a.txt": "not JSON", "b.txt": "not JSON", "unrelated.txt": "not JSON"}
    ting_calls = standin_ting(case.repo.parent, case.ports, answers)
    if kind == "member-path":
        case.team.save_wo({**case.team.wo("A"), "paths": ["a.txt"]})
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    original = json.loads(case.records["A"].read_text().splitlines()[0])
    if kind == "separate":
        path = "unrelated.txt"
        (case.repo / path).write_text("new base\n")
    else:
        path = "shared.txt"
        lines = (case.repo / path).read_text().splitlines(keepends=True)
        lines[5] = "new base\n"
        (case.repo / path).write_text("".join(lines))
    case.git(case.repo, "add", path)
    case.git(case.repo, "commit", "-m", "move base")
    if scenario.startswith("partner-joined-"):
        joined_tree = case.repo
        if scenario != "partner-joined-replayed":
            joined_tree = case.repo.parent / "joined-B"
            case.git(case.repo, "worktree", "add", "-b", "zone/b", str(joined_tree), "main")
        case.git(joined_tree, "cherry-pick", "request/B")
        joined_tip = case.git(joined_tree, "rev-parse", "HEAD")
        assert joined_tip != case.git(case.trees["B"], "rev-parse", "HEAD")
        member = case.team.wo("B")
        member["joined"] = "2026-12-24T00:00:00"
        member["joined_tip"] = joined_tip
        case.team.save_wo(member)
    case.git(case.trees["A"], "rebase", "main")
    if scenario not in ("partner-joined-replayed", "partner-joined-not-held"):
        case.git(case.trees["A"], "merge", "--no-ff", "request/B", "-m", "compose members")
    monkeypatch.setattr(case.ports, "wuji_base", lambda tree: case.git(tree, "merge-base", "HEAD", "main"))
    if scenario == "partner-holds-old-copy":
        case.git(case.trees["B"], "commit", "--amend", "-m", "reworded B")
    if scenario == "member-patch-changed":
        (case.trees["B"] / "b.txt").write_text("changed B\n")
        case.git(case.trees["B"], "add", "b.txt")
        case.git(case.trees["B"], "commit", "--amend", "--no-edit")
    if scenario in ("member-added-after-check", "member-removed-from-set"):
        path = case.team.dir / "v55-sets.json"
        sets = json.loads(path.read_text())
        if scenario == "member-added-after-check":
            sets["NAME"]["members"].append({"zone": "c", "wo": "C"})
            case.team.save_wo({"zone": "c", "wo": "C", "workspace": "C", "tree": str(case.repo)})
        else:
            sets["NAME"]["members"] = [{"zone": "a", "wo": "A"}]
        path.write_text(json.dumps(sets))
    rec = case.team.wo("A")
    assert carry_tool_check(case.ports, case.team, rec, original) is expected
    if scenario in ("reach-from-move", "reach-into-move", "no-reach", "unreadable"):
        captured = capsys.readouterr()
        calls = [json.loads(line) for line in ting_calls.read_text().splitlines()] if ting_calls.exists() else []
        assert calls
        assert all(call["cwd"] == str(case.trees["A"]) for call in calls)
        if expected:
            assert {tuple(call["argv"]) for call in calls} == {
                ("affected", "-j", "-d", "5", "-f", "a.txt", "unrelated.txt"),
                ("affected", "-j", "-d", "5", "-f", "b.txt", "unrelated.txt"),
                ("affected", "-j", "-d", "5", "-f", "unrelated.txt", "a.txt", "b.txt"),
            }
            assert len(calls) == 3
            lines = [line for line in captured.out.splitlines() if line.startswith("join A: tool-check carried;")]
            assert len(lines) == 3
            assert set(lines) == {
                "join A: tool-check carried; a.txt (own diff to zone move): ccting affected -j -d 5 -f a.txt unrelated.txt: no reach",
                "join A: tool-check carried; b.txt (own diff to zone move): ccting affected -j -d 5 -f b.txt unrelated.txt: no reach",
                "join A: tool-check carried; unrelated.txt (zone move to own diff): ccting affected -j -d 5 -f unrelated.txt a.txt b.txt: no reach",
            }
            assert "ccting affected calls" not in captured.out
        else:
            assert "tool-check not carried:" in captured.err
            if target:
                assert target in captured.err
                sources = ["unrelated.txt"] if target == "b.txt" else ["a.txt", "b.txt"]
                assert ["affected", "-j", "-d", "5", "-f", target, *sources] in [call["argv"] for call in calls]
    rows = [json.loads(line) for line in case.records["A"].read_text().splitlines()]
    assert len(rows) == (2 if expected else 1)
    record_set = set_source(case.ports, case.team, rec)
    assert record_set is not None
    result = set_tool_check(case.ports, case.team, rec, record_set)
    if expected:
        carried = rows[-1]
        assert carried["carried_from"] == original["tree"]
        assert carried["patches"] == original["patches"]
        assert "pins" not in carried and "pin" not in carried
        assert carried["composed_tree"] == case.git(case.trees["A"], "rev-parse", "HEAD^{tree}")
        assert result == carried
        assert result["exit"] == 0
    elif scenario == "partner-holds-old-copy":
        stderr = capsys.readouterr().err
        assert "tool-check not carried:" in stderr
        assert "b:B" in stderr
        assert next(pin.split("@", 1)[1] for pin in original["pins"] if pin.startswith("b:B@")) in stderr
    else:
        assert result is None
        if scenario in ("base-moved-member-path", "base-moved-own-path"):
            stderr = capsys.readouterr().err
            assert "tool-check not carried:" in stderr
            assert "shared.txt" in stderr


@pytest.mark.parametrize("scenario", [
    pytest.param("unchanged", id="members-unchanged"),
    pytest.param("no-commits", id="member-added-no-commits"),
    pytest.param("empty-net-diff", id="member-added-empty-net-diff"),
])
def test_set_tool_check_members(set_case, scenario):
    case = set_case("separate")
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    original = json.loads(case.records["A"].read_text().splitlines()[0])
    a = case.trees["A"]
    case.git(a, "merge", "--no-ff", "request/B", "-m", "compose members")
    if scenario != "unchanged":
        tree = case.repo
        if scenario == "empty-net-diff":
            tree = case.repo.parent / "C"
            case.git(case.repo, "worktree", "add", "-b", "request/C", str(tree), "main")
            (tree / "transient.txt").write_text("temporary change\n")
            case.git(tree, "add", "transient.txt")
            case.git(tree, "commit", "-m", "add transient file")
            case.git(tree, "rm", "transient.txt")
            case.git(tree, "commit", "-m", "remove transient file")
            before = case.git(a, "rev-parse", "HEAD^{tree}")
            case.git(a, "merge", "--no-ff", "request/C", "-m", "compose C")
            assert case.git(a, "rev-parse", "HEAD^{tree}") == before
        path = case.team.dir / "v55-sets.json"
        sets = json.loads(path.read_text())
        sets["NAME"]["members"].append({"zone": "c", "wo": "C"})
        path.write_text(json.dumps(sets))
        case.team.save_wo({"zone": "c", "wo": "C", "workspace": "C", "tree": str(tree)})
    rec = case.team.wo("A")
    if scenario == "unchanged":
        result = require_tool_check(case.ports, case.team, rec)
        assert result == original
        assert result["exit"] == 0
    else:
        with pytest.raises(SystemExit) as error:
            require_tool_check(case.ports, case.team, rec)
        assert error.value.code == 3


def test_tool_check_set_shared_path_judged_per_source(set_case):
    case = set_case("shared")
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    for wo, expected_line in (("A", 2), ("B", 11)):
        rows = [json.loads(line) for line in case.records[wo].read_text().splitlines()]
        assert len(rows) == 1
        assert rows[0]["findings"] == [f"{wo}#1"]
        findings = json.loads((case.team.dir / "findings" / f"{wo}.json").read_text())
        assert [(f["id"], f["where"]) for f in findings] == [(f"{wo}#1", f"shared.txt:{expected_line}")]
    assert len(case.calls.read_text().splitlines()) == 1
