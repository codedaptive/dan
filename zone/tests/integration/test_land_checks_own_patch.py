# codechi:test zit
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.proc import ProcAdapter
from dan.landing.checks.command import tool_check
from dan.landing.checks.git_lfs_missing import git_lfs_missing
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.folders.checks import carry_tool_check
from test_landing_sets_held import make_held_set_case, standin_ting


@pytest.mark.parametrize("filtered,installed,large,expected", [
    pytest.param(True, False, False, True, id="tracked-lfs"),
    pytest.param(False, False, False, False, id="no-lfs-attribute"),
    pytest.param(True, True, False, False, id="git-lfs-installed"),
    pytest.param(True, False, True, True, id="large-index"),
])
def test_git_lfs_missing(tmp_path, monkeypatch, filtered, installed, large, expected):
    for key in tuple(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitattributes").write_text("*.lfs filter=lfs\n" if filtered else "")
    subprocess.run(["git", "add", ".gitattributes"], cwd=tmp_path, check=True)
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=tmp_path,
                          input="", text=True, capture_output=True, check=True).stdout.strip()
    paths = [f"ordinary-tracked-file-number-{i:05}.txt" for i in range(2500)] if large else []
    paths.append("zzzz-deep-file.lfs")
    if large:
        assert sum(len(path.encode()) + 1 for path in paths) > 65536
    index = "".join(f"100644 {blob}\t{path}\n" for path in paths)
    subprocess.run(["git", "update-index", "--index-info"], cwd=tmp_path,
                   input=index, text=True, check=True)
    ports = SimpleNamespace(proc=ProcAdapter(), which=lambda name: "/usr/bin/git-lfs" if installed else None)
    assert git_lfs_missing(ports, tmp_path) is expected


@pytest.mark.parametrize("case,expected", [
    pytest.param("zone-moved-same-file", False, id="zone-moved-same-file"),
    pytest.param("zone-moved-other-file", True, id="zone-moved-other-file"),
    pytest.param("own-change-differs", False, id="own-change-differs"),
    pytest.param("no-zone-move", True, id="no-zone-move"),
    pytest.param("no-own-diff", True, id="no-own-diff"),
    pytest.param("reach-from-move", False, id="reach-from-move"),
    pytest.param("reach-into-move", False, id="reach-into-move"),
    pytest.param("nonzero-exit", False, id="nonzero-exit"),
    pytest.param("invalid-json", False, id="invalid-json"),
    pytest.param("non-object", False, id="non-object"),
    pytest.param("affected-not-list", False, id="affected-not-list"),
    pytest.param("stale-index", False, id="stale-index"),
    pytest.param("not-indexed", False, id="not-indexed"),
    pytest.param("not-indexed-count", False, id="not-indexed-count"),
    pytest.param("unresolved-cut", False, id="unresolved-cut"),
    pytest.param("unresolved-bare-module", False, id="unresolved-bare-module"),
    pytest.param("unresolved-in-repo", False, id="unresolved-in-repo"),
    pytest.param("unresolved-repo-path", False, id="unresolved-repo-path"),
    pytest.param("unresolved-repo-basename", False, id="unresolved-repo-basename"),
    pytest.param("unresolved-external-only", True, id="unresolved-external-only"),
])
def test_carry_tool_check_own_patch(tmp_path, monkeypatch, capsys, case, expected):
    ports, team, git, _, app, _, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "lone_shared", Path(__file__).resolve().parents[3] / "bin")
    git(app, "rm", "app/file")
    if case in ("unresolved-in-repo", "unresolved-repo-path", "unresolved-repo-basename", "unresolved-bare-module"):
        (app / "app/pkg").mkdir(parents=True)
        (app / "app/pkg/mod.py").write_text("value = 1\n")
        git(app, "add", "app/pkg/mod.py")
    if case == "no-own-diff":
        git(app, "checkout", "HEAD^", "--", "shared")
    git(app, "commit", "--amend", "--no-edit", "--allow-empty")
    reason = {
        "not-indexed": {"kind": "not-indexed", "detail": "1 files not in the index: shared"},
        "not-indexed-count": {"kind": "not-indexed", "detail": "4 files not in the index"},
        "unresolved-cut": {"kind": "unresolved", "detail": "5 unresolved references named pathlib, os, +3 more"},
        "unresolved-bare-module": {"kind": "unresolved", "detail": "1 unresolved references named mod"},
        "unresolved-in-repo": {"kind": "unresolved", "detail": "1 unresolved references named pkg.mod"},
        "unresolved-repo-path": {"kind": "unresolved", "detail": "1 unresolved references named app/pkg/mod.py"},
        "unresolved-repo-basename": {"kind": "unresolved", "detail": "1 unresolved references named mod.py"},
        "unresolved-external-only": {"kind": "unresolved", "detail": "3 unresolved references named pathlib, os.path, JjError"},
    }.get(case)
    answer = {"affectedTests": [], "staleFiles": ["shared"] if case == "stale-index" else [],
              "completeness": {"complete": reason is None, "reasons": [reason] if reason else []}}
    if case == "affected-not-list":
        answer["affectedTests"] = "shared"
    answers = {"shared": json.dumps(answer), "other": json.dumps(answer), "app/pkg/mod.py": json.dumps(answer)}
    if case in ("reach-from-move", "reach-into-move"):
        target = "shared" if case == "reach-from-move" else "other"
        answers[target] = json.dumps({**answer, "affectedTests": [target]})
    if case in ("invalid-json", "non-object"):
        answers = {name: "not JSON" if case == "invalid-json" else "[]" for name in answers}
    calls = standin_ting(tmp_path, ports, answers, 1 if case == "nonzero-exit" else 0)
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    assert tool_check(ports, team, app, wo, []) == 0
    record = team.dir / "checks/OTHER.jsonl"
    original = json.loads(record.read_text().splitlines()[0])
    if case not in ("own-change-differs", "no-zone-move"):
        zone = tmp_path / "zwt/app"
        path = "shared" if case == "zone-moved-same-file" else "other"
        content = "inserted\n" + (zone / "shared").read_text() if path == "shared" else "unrelated\n"
        (zone / path).write_text(content)
        git(zone, "add", path)
        git(zone, "commit", "-m", "zone move")
        git(app, "rebase", "zone/app")
    elif case == "own-change-differs":
        (app / "shared").write_text((app / "shared").read_text().replace("app change\n", "different change\n"))
        git(app, "add", "shared")
        git(app, "commit", "--amend", "--no-edit")
        assert own_patch_hash(ports, team, app, tool_check_base(ports, team, app)) != original["own_patch"]
    assert carry_tool_check(ports, team, team.wo(wo), original) is expected
    captured = capsys.readouterr()
    if case == "own-change-differs":
        assert "tool-check not carried" not in captured.err
    elif not expected:
        assert "tool-check not carried:" in captured.err
        if case in ("zone-moved-same-file", "reach-from-move", "reach-into-move"):
            assert ("other" if case == "reach-into-move" else "shared") in captured.err
        if case in ("not-indexed-count", "unresolved-cut", "unresolved-bare-module"):
            file = "app/pkg/mod.py" if case == "unresolved-bare-module" else "shared"
            assert f"join {wo}: tool-check not carried: {file} (own diff to zone move): ccting affected " in captured.err
            assert ": unreadable: " in captured.err
    observed = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
    if case in ("zone-moved-same-file", "own-change-differs", "no-zone-move", "no-own-diff"):
        assert observed == []
    elif expected:
        assert {tuple(call["argv"]) for call in observed} == {
            ("affected", "-j", "-d", "5", "-f", "shared", "other"),
            ("affected", "-j", "-d", "5", "-f", "other", "shared"),
        }
        assert len(observed) == 2
    else:
        assert observed
        if case in ("reach-from-move", "reach-into-move"):
            target = "shared" if case == "reach-from-move" else "other"
            source = "other" if target == "shared" else "shared"
            assert ["affected", "-j", "-d", "5", "-f", target, source] in [call["argv"] for call in observed]
    assert all(call["cwd"] == str(app) for call in observed)
    if expected:
        lines = [line for line in captured.out.splitlines() if line.startswith(f"join {wo}: tool-check carried;")]
        if case == "no-zone-move":
            assert lines == [f"join {wo}: tool-check carried; no zone move since the checked commit; no ccting affected call"]
        elif case == "no-own-diff":
            assert lines == [f"join {wo}: tool-check carried; no own diff paths; no ccting affected call"]
        else:
            assert len(lines) == 2
            assert set(lines) == {
                f"join {wo}: tool-check carried; shared (own diff to zone move): ccting affected -j -d 5 -f shared other: no reach",
                f"join {wo}: tool-check carried; other (zone move to own diff): ccting affected -j -d 5 -f other shared: no reach",
            }
        assert "ccting affected calls" not in captured.out
    rows = [json.loads(line) for line in record.read_text().splitlines()]
    assert original.get("own_patch")
    if expected:
        assert len(rows) == 2
        assert rows[1]["carried_from"] == original["tree"]
        assert rows[1]["own_patch"] == original["own_patch"]
        assert rows[1]["own_diff"] == original["own_diff"]
    else:
        assert len(rows) == 1
