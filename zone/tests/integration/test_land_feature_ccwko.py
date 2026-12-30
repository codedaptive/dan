# codechi:test zit
"""Contract mirror of land FeatureStore readiness and JSON shape against real ccwko."""
import json
import os
import subprocess
from pathlib import Path

import pytest

from dan.landing.features.store import FeatureStore
from dan.landing.shared.records import team_type
from dan.program.landing import landing_ports


@pytest.fixture
def ccwko_feature(tmp_path):
    binary = os.environ.get("CCWKO_FEATURE_BINARY")
    if not binary:
        pytest.skip("CCWKO_FEATURE_BINARY is not set")
    path = Path(binary)
    if not path.is_absolute():
        pytest.fail("CCWKO_FEATURE_BINARY must be an absolute path")
    if not path.is_file():
        pytest.skip("CCWKO_FEATURE_BINARY does not name an available file")

    def run(*args):
        result = subprocess.run(
            [str(path), *args, "--store", str(tmp_path / "store"), "--json"],
            capture_output=True, text=True, cwd=tmp_path,
        )
        return result.returncode, json.loads(result.stdout)

    def apply(*args):
        code, answer = run(*args, "--at", "2026-12-29T12:00:00Z", "--actor", "tester")
        assert code == 0, answer
        assert answer["ok"] is True
        return answer

    def cut(name, *args):
        return apply("cut", name, "--goal", "deliver", "--done-when", "done", "--path", "src", *args)

    def pushed(name):
        apply("join", name, "--revision", "rev1")
        apply("zone-test-pass", name, "--revision", "rev1")
        apply("push-verified", name, "--pushed", "rev1", "--remote", "rev1")

    return run, apply, cut, pushed


@pytest.mark.parametrize(
    "steps,expected_children,ready",
    [
        ([], [], False),
        ([('cut', 'a', 'alpha', None)],
         [{"id": "a", "group": "alpha", "state": "cut", "dependencies": [],
           "unmet_dependencies": [], "cleanup_pending": False}], False),
        ([('cut', 'a', 'alpha', None), ('cut', 'b', 'beta', 'a'), ('withdraw', 'a')],
         [{"id": "a", "group": "alpha", "state": "withdrawn", "dependencies": [],
           "unmet_dependencies": [], "cleanup_pending": False},
          {"id": "b", "group": "beta", "state": "cut", "dependencies": ["a"],
           "unmet_dependencies": ["a"], "cleanup_pending": False}], False),
        ([('cut', 'a', 'alpha', None), ('close', 'a')],
         [{"id": "a", "group": "alpha", "state": "closed", "dependencies": [],
           "unmet_dependencies": [], "cleanup_pending": False}], True),
        ([('cut', 'a', 'alpha', None), ('withdraw', 'a')],
         [{"id": "a", "group": "alpha", "state": "withdrawn", "dependencies": [],
           "unmet_dependencies": [], "cleanup_pending": False}], False),
    ], ids=["empty", "child", "withdrawn-producer", "closed", "all-withdrawn"],
)
def test_feature_store_readiness_and_json_shape_match_real_ccwko(ccwko_feature, tmp_path, steps, expected_children, ready):
    run, apply, cut, pushed = ccwko_feature
    manifest = tmp_path / "team.toml"
    manifest.write_text(f"repo = {json.dumps(str(tmp_path))}\nworktree_root = {json.dumps(str(tmp_path / 'team'))}\n")
    ports = landing_ports(Path(__file__).resolve().parents[3] / "bin")
    store = FeatureStore(ports, team_type(ports)(manifest))
    children = []
    cut("parent")
    for step in steps:
        if step[0] == "cut":
            _, name, group, dependency = step
            cut(name, "--parent", "parent", "--group", group,
                *(["--depends-on", dependency] if dependency else []))
            children.append({"id": name, "parent": "parent", "group": group, "state": "cut",
                             "dependencies": [dependency] if dependency else [], "cleanup_pending": False})
        elif step[0] == "withdraw":
            apply("withdraw", step[1], "--reason", "not needed")
            next(child for child in children if child["id"] == step[1])["state"] = "withdrawn"
        else:
            pushed(step[1])
            apply("close", step[1], "--removed")
            next(child for child in children if child["id"] == step[1])["state"] = "closed"
    with store.edit() as features:
        features["parent"] = {"parent": "parent", "children": children}
    land = store.read()["parent"]
    code, answer = run("feature", "parent")
    assert code == 0
    assert answer["ok"] is True
    assert answer["parent"] == land["parent"] == "parent"
    assert answer["children"] == [{"attempt_of": None, **child} for child in expected_children]
    assert [{key: child[key] for key in ("id", "group", "state", "dependencies", "unmet_dependencies",
                                         "cleanup_pending")} for child in land["children"]] == expected_children
    assert answer["parent_ready"] is land["parent_ready"] is ready


@pytest.mark.parametrize("duplicate,rule", [("child", "record-exists"), ("CHILD", "id-clash")],
                         ids=["same-case", "changed-case"])
def test_ccwko_cut_contract(ccwko_feature, tmp_path, duplicate, rule):
    run, _, cut, _ = ccwko_feature
    cut("parent")
    cut("child", "--parent", "parent", "--group", "alpha")
    store = tmp_path / "store"
    before = {p.relative_to(store): (p.read_bytes(), p.stat().st_mtime_ns)
              for p in store.rglob("*") if p.is_file()}
    assert before
    code, answer = run("cut", duplicate, "--parent", "parent", "--group", "alpha",
                       "--goal", "deliver", "--done-when", "done", "--path", "src",
                       "--at", "2026-12-29T12:00:00Z", "--actor", "tester")
    assert code == 3, answer
    assert answer.get("ok") is False, answer
    assert {p.relative_to(store): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in store.rglob("*") if p.is_file()} == before
    assert answer.get("rule") == rule, answer


@pytest.mark.parametrize(
    "scenario,subject,dependency,exit_code,rule,dependencies",
    [
        ("new", "b", "a", 0, None, ["a"]),
        ("repeat", "b", "a", 0, None, ["a"]),
        ("repeat-terminal", "b", "a", 0, None, ["a"]),
        ("invalid-sibling", "b", "missing", 3, "bad-dependency", []),
        ("cycle", "a", "b", 3, "bad-dependency", []),
        ("terminal", "b", "a", 3, "transition-not-allowed", []),
        ("bad-id", "bad/id", "a", 3, "bad-id", []),
        ("bad-time", "b", "a", 3, "bad-time", []),
        ("evidence-missing", "b", "a", 3, "evidence-missing", []),
        ("missing", "missing", "a", 4, "not-found", []),
    ], ids=["new", "repeat", "repeat-terminal", "invalid-sibling", "cycle", "terminal",
            "bad-id", "bad-time", "evidence-missing", "missing"],
)
def test_ccwko_add_dependency_contract(ccwko_feature, scenario, subject, dependency, exit_code, rule, dependencies):
    run, apply, cut, _ = ccwko_feature
    cut("parent")
    cut("a", "--parent", "parent", "--group", "alpha")
    cut("b", "--parent", "parent", "--group", "beta")
    if scenario in ("repeat", "repeat-terminal", "cycle"):
        apply("add-dependency", "b", "--depends-on", "a")
    if scenario in ("terminal", "repeat-terminal"):
        apply("withdraw", "b", "--reason", "not needed")
    before = run("feature", "parent")[1]
    code, answer = run("add-dependency", subject, "--depends-on", dependency,
                       "--at", "invalid-time" if scenario == "bad-time" else "2026-12-29T12:00:00Z",
                       "--actor", "" if scenario == "evidence-missing" else "tester")
    assert code == exit_code, answer
    assert answer.get("ok") is (exit_code == 0), answer
    if rule:
        key = "error" if scenario == "missing" else "rule"
        assert answer.get(key) == rule, answer
    if scenario == "missing":
        assert "rule" not in answer, answer
    after = run("feature", "parent")[1]
    if scenario == "new":
        assert next(child for child in after["children"] if child["id"] == "b")["dependencies"] == dependencies
    else:
        assert after == before


@pytest.mark.parametrize("joined", [False, True], ids=["cut", "joined"])
def test_ccwko_withdraw_contract(ccwko_feature, joined):
    run, apply, cut, _ = ccwko_feature
    cut("parent")
    cut("a", "--parent", "parent", "--group", "alpha")
    if joined:
        apply("join", "a", "--revision", "rev1")
    answer = apply("withdraw", "a", "--reason", "not needed")
    assert answer["record"]["state"] == "withdrawn"
    code, feature = run("feature", "parent")
    assert code == 0
    assert feature["children"][0]["state"] == "withdrawn"
    assert feature["parent_ready"] is False


@pytest.mark.parametrize(
    "option,values,pending",
    [("--removed", [], False), ("--kept", ["entry"], False),
     ("--clean-failed", ["removal failed"], True)],
    ids=["removed", "kept", "cleanup-failed"],
)
def test_ccwko_close_contract(ccwko_feature, option, values, pending):
    run, apply, cut, pushed = ccwko_feature
    cut("parent")
    cut("a", "--parent", "parent", "--group", "alpha")
    pushed("a")
    answer = apply("close", "a", option, *values)
    assert answer["record"]["state"] == "closed"
    code, feature = run("feature", "parent")
    assert code == 0
    assert feature["children"][0]["cleanup_pending"] is pending
    assert feature["parent_ready"] is True
    code, cleanup = run("cleanup-pending")
    assert code == 0
    assert cleanup["pending"] == ([{"id": "a", "group": "alpha", "error": "removal failed"}] if pending else [])
