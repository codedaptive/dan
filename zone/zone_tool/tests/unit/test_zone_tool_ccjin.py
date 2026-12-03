import pytest

import zone_tool.ccjin_all_proven as all_proven
from zone_tool.ccjin_checks import ccjin_test


@pytest.mark.parametrize("case,verdict,answered,expected_rc,expected_made", [
    pytest.param("order", "unproven", False, 0, True, id="type-first"),
    pytest.param("type-fails", "unproven", False, 1, False, id="type-failure-stops"),
    pytest.param("command-failed", "failed", False, 0, True, id="failed-command-whole"),
    pytest.param("answered", "proven", True, 0, False, id="receipt-free"),
    pytest.param("empty", "unproven", True, 8, False, id="no-checks"),
    pytest.param("other-level", "unproven", True, 8, False, id="checks-at-other-levels"),
    pytest.param("whole-failed", "unproven", False, 1, None, id="whole-failed"),
    pytest.param("whole-mixed", "unproven", False, 1, None, id="whole-failed-and-broken"),
    pytest.param("partial-mixed", "unproven", False, 1, None, id="failed-partial-and-no-tests"),
    pytest.param("whole-4", "unproven", False, 2, None, id="whole-no-tests"),
    pytest.param("whole-5", "unproven", False, 2, None, id="whole-broken"),
    pytest.param("whole-3", "unproven", False, 2, None, id="whole-unavailable"),
    pytest.param("whole-6", "unproven", False, 2, None, id="whole-unproven"),
    pytest.param("type-2", "unproven", False, 2, None, id="type-problem"),
    pytest.param("type-3", "unproven", False, 2, None, id="type-unavailable"),
    pytest.param("type-4", "unproven", False, 2, None, id="type-no-tests"),
    pytest.param("type-5", "unproven", False, 2, None, id="type-broken"),
    pytest.param("type-6", "unproven", False, 2, None, id="type-unproven"),
    pytest.param("status-error", "unproven", False, 2, None, id="status-error"),
    pytest.param("status-problems", "unproven", False, 2, None, id="status-problems"),
    pytest.param("status-no-checks-key", "unproven", False, 2, None, id="status-no-checks-key"),
    pytest.param("run-error", "unproven", False, 2, None, id="run-error"),
])
def test_ccjin_test(case, verdict, answered, expected_rc, expected_made, capsys):
    checks = [
        {"id": "pkg-test", "kind": "test", "level": "unit", "covers": ["pkg/"],
         "verdict": "unproven", "answered": False},
        {"id": "pkg-type", "kind": "command", "level": "unit", "covers": ["pkg/"],
         "verdict": verdict, "answered": answered},
    ] if case != "empty" else []
    if case in ("whole-mixed", "partial-mixed"):
        checks.append(dict(checks[0], id="pkg-other"))
    if case == "partial-mixed":
        checks[0].update(verdict="failed", answered=True, receipt="r1")
    calls = []

    def call(root, words):
        calls.append(list(words))
        verb = words[0]
        if verb == "show":
            return {"tools": {"pytest": "8.0"}}
        selected = [check for check in checks if check["id"] in words]
        is_type = any(c["id"] == "pkg-type" for c in selected)
        if (case == "status-error" and verb == "status") or (case == "run-error" and verb == "run"):
            return {"verb": verb, "error": "broken", "exit": 2, "next": ""}
        if case == "status-no-checks-key" and verb == "status":
            return {"verb": verb, "problems": [], "exit": 0}
        failed = case == "type-fails" and is_type
        exit_code = int(failed)
        if verb == "run" and is_type and case.startswith("type-") and case != "type-fails":
            exit_code = int(case[-1])
        if verb == "run" and not is_type:
            if case.startswith("whole-"):
                exit_code = {"whole-failed": 1, "whole-mixed": 1}.get(case, int(case[-1]) if case[-1].isdigit() else 0)
            if case == "partial-mixed":
                exit_code = 1 if "--failed" in words else 4
        run_verdict = {1: "failed", 3: "unproven", 4: "no tests", 5: "broken", 6: "unproven"}.get(exit_code, "proven")
        result = [dict(c, verdict=run_verdict, answered=answered) for c in selected]
        if case == "whole-mixed" and verb == "run" and not is_type:
            result = [dict(c, verdict="failed" if c["id"] == "pkg-test" else "broken", answered=False) for c in selected]
        shown = [] if case == "other-level" and "--level" in words else checks
        return {"verb": verb, "commit": None, "checks": result if verb == "run" else shown,
                "problems": ["broken"] if case == "status-problems" and verb == "status" else [],
                "partial": "--failed" in words, "exit": exit_code, "next": ""}

    rc, made = ccjin_test("/team", "pkg", "unit", call, {})
    assert rc == expected_rc
    if expected_made is not None:
        assert made == expected_made
    runs = [words for words in calls if words[0] == "run"]
    if case in ("empty", "other-level"):
        assert not runs
    elif case == "partial-mixed":
        assert any("pkg-test" in words and "--failed" in words for words in runs)
        assert any("pkg-other" in words and "--failed" not in words for words in runs)
    elif case in ("order", "type-fails", "command-failed", "answered"):
        assert "pkg-type" in runs[0]
        assert "pkg-test" not in runs[0]
        assert all("--failed" not in words for words in runs if "pkg-type" in words)
        if case == "type-fails":
            assert len(runs) == 1
        else:
            assert any("pkg-test" in words for words in runs[1:])


@pytest.mark.parametrize("target,expected,nameless,lane_path", [
    pytest.param(".", ["status", "--level", "unit", "pkg-type", "pkg-test"], False, "pkg", id="dot"),
    pytest.param("./", ["status", "--level", "unit", "pkg-type", "pkg-test"], False, "pkg", id="dot-slash"),
    pytest.param("absolute-root", ["status", "--level", "unit", "pkg-type", "pkg-test"], False, "pkg", id="absolute-root"),
    pytest.param("home-root", ["status", "--level", "unit", "pkg-type", "pkg-test"], False, "pkg", id="home-root"),
    pytest.param("pkg", ["status", "--level", "unit", "pkg-type", "pkg-test"], False, "pkg", id="lane-path"),
    pytest.param("pkg/sub", ["status", "--level", "unit", "pkg/sub"], False, "pkg", id="subfolder"),
    pytest.param("pkg/a.py", ["status", "--level", "unit", "pkg/a.py"], False, "pkg", id="file"),
    pytest.param(".", None, True, None, id="nameless-default-root"),
    pytest.param(".", None, True, "lane", id="nameless-repo-root"),
    pytest.param("lane", None, True, "lane", id="nameless-zone"),
    pytest.param("pkg", ["status", "--level", "unit", "pkg"], True, None, id="nameless-other-folder"),
    pytest.param(".", [], False, "no-ids", id="lane-no-ids-at-level"),
])
def test_ccjin_test_folder_lane_root(target, expected, nameless, lane_path, tmp_path, monkeypatch):
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        '[[lanes]]\n' + ('' if nameless else 'name = "pkg-lane"\n')
        + (f'path = "{lane_path}"\n' if lane_path is not None and lane_path != "no-ids" else '')
        + ('owns = ["pkg"]\njin_checks = { zone = ["pkg-zone"] }\n' if lane_path == "no-ids"
           else 'owns = ["pkg"]\njin_checks = { unit = ["pkg-type", "pkg-test"] }\n'), encoding="utf-8"
    )
    monkeypatch.setenv("HOME", str(tmp_path.parent))
    environ = {"CODETEAM_MANIFEST": str(manifest), "CODETEAM_OWNS": "pkg", "HOME": str(tmp_path.parent)}
    target = {"absolute-root": str(tmp_path), "home-root": f"~/{tmp_path.name}"}.get(target, target)
    calls = []

    def call(root, words):
        calls.append(list(words))
        return {"verb": words[0], "checks": [], "problems": [], "exit": 0}

    result = ccjin_test(tmp_path, target, "unit", call, environ)
    if expected is None:
        assert calls == []
        assert result == (2, False)
    elif expected == []:
        assert calls == []
        assert result == (8, False)
    else:
        assert calls[0] == expected


@pytest.mark.parametrize("target,lane,zone_ids,integration_ids,run_exit,expected_rc,expected_runs", [
    pytest.param("pkg/sub", False, [], ["rit"], 0, 0, ["rit"], id="folder-integration-proven"),
    pytest.param("pkg/sub", False, [], ["rit"], 1, 1, ["rit"], id="folder-integration-failed"),
    pytest.param("pkg/sub", False, ["zit"], ["rit"], 0, 0, ["zit"], id="folder-both-levels"),
    pytest.param("pkg/sub", False, [], [], 0, 8, [], id="folder-neither-level"),
    pytest.param("pkg", True, ["zit"], ["rit"], 0, 0, ["zit"], id="lane-zone-both"),
    pytest.param(".", True, ["zit"], ["rit"], 0, 0, ["zit"], id="lane-root-both"),
    pytest.param("pkg", True, [], ["rit"], 0, 0, ["rit"], id="lane-zone-integration-only"),
    pytest.param(".", True, [], ["rit"], 0, 0, ["rit"], id="lane-root-integration-only"),
    pytest.param("pkg", True, [], [], 0, 8, [], id="lane-zone-neither"),
    pytest.param(".", True, [], [], 0, 8, [], id="lane-root-neither"),
])
def test_ccjin_test_integration_level(target, lane, zone_ids, integration_ids, run_exit, expected_rc,
                                      expected_runs, tmp_path):
    environ = {}
    if lane:
        manifest = tmp_path / "team.toml"
        entries = []
        if zone_ids:
            entries.append('zone = ["zit"]')
        if integration_ids:
            entries.append('integration = ["rit"]')
        manifest.write_text('[[lanes]]\nname = "pkg-lane"\npath = "pkg"\nowns = ["pkg"]\n'
                            + 'jin_checks = { ' + ', '.join(entries) + ' }\n', encoding="utf-8")
        environ = {"CODETEAM_MANIFEST": str(manifest), "CODETEAM_OWNS": "pkg"}
    checks = [{"id": check_id, "kind": "test", "level": level, "verdict": "unproven"}
              for level, ids in (("zone", zone_ids), ("integration", integration_ids)) for check_id in ids]
    calls = []

    def call(root, words):
        calls.append(list(words))
        selected = [c for c in checks if (target in words or c["id"] in words)
                    and ("--level" not in words or c["level"] == words[words.index("--level") + 1])]
        return {"verb": words[0], "checks": selected, "problems": [],
                "exit": run_exit if words[0] == "run" else (0 if selected else 4), "next": ""}

    rc, _ = ccjin_test(tmp_path, target, "integration", call, environ)
    assert rc == expected_rc
    assert [word for words in calls if words[0] == "run" for word in words[1:]] == expected_runs
    if lane and not zone_ids and not integration_ids:
        assert calls == []


@pytest.mark.parametrize("zone_exit,integration_exit,expected", [
    pytest.param(None, 0, True, id="integration-only-proven"),
    pytest.param(0, 0, True, id="both-zone-proven"),
    pytest.param(1, 0, False, id="both-zone-unproven"),
    pytest.param(None, None, False, id="neither-level"),
])
def test_ccjin_all_proven_integration_level(zone_exit, integration_exit, expected, tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_TEST_GROUP", "integration")
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    calls = []

    def call(root, words):
        calls.append(list(words))
        level = words[words.index("--level") + 1]
        result = {"zone": zone_exit, "integration": integration_exit}[level]
        checks = [] if result is None else [{"id": level, "kind": "test", "level": level,
                                             "verdict": "proven" if result == 0 else "unproven"}]
        return {"checks": checks, "problems": [], "exit": 0 if result is None else result}

    monkeypatch.setattr(all_proven, "ccjin_json", call)
    assert all_proven.ccjin_all_proven(tmp_path, "pkg/sub") is expected
    if zone_exit is None and integration_exit is not None:
        assert any(words[1:3] == ["--level", "integration"] for words in calls)
