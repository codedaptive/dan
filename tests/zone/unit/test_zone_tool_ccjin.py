
import dan.zone.ccjin_all_proven as all_proven
import pytest
from dan.zone.ccjin_checks import ccjin_test
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.ccjin_stop import ccjin_stop


@pytest.mark.parametrize("answer,expected", [
    pytest.param({"verb": "run", "error": "not checked out", "paths": ["LICENSE", "validation/jin"],
                  "checks_by_path": {"LICENSE": ["pkg-test"], "validation/jin": ["pkg-test"]}, "exit": 2},
                 "ccjin run: not checked out: LICENSE, validation/jin", id="not-checked-out-paths"),
    pytest.param({"verb": "run", "error": "not checked out", "check": "pkg-test", "path": "LICENSE", "exit": 2,
                  "next": "ccwuji folder widen LICENSE"}, "ccjin run: not checked out: LICENSE", id="not-checked-out-path"),
    pytest.param({"verb": "run", "error": "broken", "reason": "ccwuji failed", "exit": 5, "next": ""},
                 "ccjin run: broken: ccwuji failed", id="broken-reason"),
])
def test_ccjin_stop(answer, expected, capsys):
    assert ccjin_stop(answer) == NO_VERDICT
    assert capsys.readouterr().out == expected + "\n"


@pytest.mark.parametrize("case,verdict,expected_rc", [
    pytest.param("order", "unproven", 0, id="type-first"),
    pytest.param("type-fails", "unproven", 1, id="type-failure-stops"),
    pytest.param("command-failed", "failed", 0, id="failed-command-whole"),
    pytest.param("answered", "proven", 0, id="proven-command-still-asked"),
    pytest.param("empty", "unproven", 8, id="no-checks"),
    pytest.param("other-level", "unproven", 8, id="checks-at-other-levels"),
    pytest.param("whole-failed", "unproven", 1, id="whole-failed"),
    pytest.param("whole-mixed", "unproven", 1, id="whole-failed-and-broken"),
    pytest.param("partial-mixed", "unproven", 1, id="failed-partial-and-no-tests"),
    pytest.param("whole-4", "unproven", 2, id="whole-no-tests"),
    pytest.param("whole-5", "unproven", 2, id="whole-broken"),
    pytest.param("whole-3", "unproven", 2, id="whole-unavailable"),
    pytest.param("whole-6", "unproven", 2, id="whole-unproven"),
    pytest.param("type-2", "unproven", 2, id="type-problem"),
    pytest.param("type-3", "unproven", 2, id="type-unavailable"),
    pytest.param("type-4", "unproven", 2, id="type-no-tests"),
    pytest.param("type-5", "unproven", 2, id="type-broken"),
    pytest.param("type-6", "unproven", 2, id="type-unproven"),
    pytest.param("status-error", "unproven", 2, id="status-error"),
    pytest.param("status-problems", "unproven", 2, id="status-problems"),
    pytest.param("status-no-checks-key", "unproven", 2, id="status-no-checks-key"),
    pytest.param("run-error", "unproven", 2, id="run-error"),
])
def test_ccjin_test(zone_ports, case, verdict, expected_rc):
    checks = [
        {"id": "pkg-test", "kind": "test", "level": "unit", "covers": ["pkg/"],
         "verdict": "unproven", "answered": False},
        {"id": "pkg-type", "kind": "command", "level": "unit", "covers": ["pkg/"],
         "verdict": verdict, "answered": False},
    ] if case != "empty" else []
    if case in ("whole-mixed", "partial-mixed"):
        checks.append(dict(checks[0], id="pkg-other"))
    if case == "partial-mixed":
        checks[0].update(verdict="failed", answered=True, receipt="r1")
    calls = []

    def call(root, words, **kwargs):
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
        result = [dict(c, verdict=run_verdict, answered=False) for c in selected]
        if case == "whole-mixed" and verb == "run" and not is_type:
            result = [dict(c, verdict="failed" if c["id"] == "pkg-test" else "broken", answered=False) for c in selected]
        shown = [] if case == "other-level" and "--level" in words else checks
        return {"verb": verb, "commit": None, "checks": result if verb == "run" else shown,
                "problems": ["broken"] if case == "status-problems" and verb == "status" else [],
                "partial": "--failed" in words, "exit": exit_code, "next": ""}

    assert ccjin_test("/team", "pkg", "unit", call, {}, ports=zone_ports) == expected_rc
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
    pytest.param(".", ["status", "--level", "unit", "orc-type", "orc-test"], False, "orc", id="orc-root"),
])
def test_ccjin_test_folder_lane_root(zone_ports, target, expected, nameless, lane_path, tmp_path):
    manifest = tmp_path / "team.toml"
    orc = lane_path == "orc"
    if orc:
        lane_path = "pkg"
    zone_ports.files.write_atomic(manifest, ('orchestrator_jin_checks = { unit = ["orc-type", "orc-test"] }\n' if orc else '')
        + '[[lanes]]\n' + ('' if nameless else 'name = "pkg-lane"\n')
        + (f'path = "{lane_path}"\n' if lane_path is not None and lane_path != "no-ids" else '')
        + ('owns = ["pkg"]\njin_checks = { zone = ["pkg-zone"] }\n' if lane_path == "no-ids"
           else 'owns = ["pkg"]\njin_checks = { unit = ["pkg-type", "pkg-test"] }\n'))
    zone_ports.env["HOME"] = str(tmp_path.parent)
    environ = {"CODETEAM_MANIFEST": str(manifest), "HOME": str(tmp_path.parent)}
    environ.update({"CODETEAM_SESSION": "orc"} if orc else {"CODETEAM_OWNS": "pkg"})
    target = {"absolute-root": str(tmp_path), "home-root": f"~/{tmp_path.name}"}.get(target, target)
    calls = []

    def call(root, words, **kwargs):
        calls.append(list(words))
        return {"verb": words[0], "checks": [], "problems": [], "exit": 0}

    result = ccjin_test(tmp_path, target, "unit", call, environ, ports=zone_ports)
    if expected is None:
        assert calls == []
        assert result == 2
    elif expected == []:
        assert calls == []
        assert result == 8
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
def test_ccjin_test_integration_level(zone_ports, target, lane, zone_ids, integration_ids, run_exit, expected_rc,
                                      expected_runs, tmp_path):
    environ = {}
    if lane:
        manifest = tmp_path / "team.toml"
        entries = []
        if zone_ids:
            entries.append('zone = ["zit"]')
        if integration_ids:
            entries.append('integration = ["rit"]')
        zone_ports.files.write_atomic(manifest, '[[lanes]]\nname = "pkg-lane"\npath = "pkg"\nowns = ["pkg"]\n'
                            + 'jin_checks = { ' + ', '.join(entries) + ' }\n')
        environ = {"CODETEAM_MANIFEST": str(manifest), "CODETEAM_OWNS": "pkg"}
    checks = [{"id": check_id, "kind": "test", "level": level, "verdict": "unproven"}
              for level, ids in (("zone", zone_ids), ("integration", integration_ids)) for check_id in ids]
    calls = []

    def call(root, words, **kwargs):
        calls.append(list(words))
        selected = [c for c in checks if (target in words or c["id"] in words)
                    and ("--level" not in words or c["level"] == words[words.index("--level") + 1])]
        return {"verb": words[0], "checks": selected, "problems": [],
                "exit": run_exit if words[0] == "run" else (0 if selected else 4), "next": ""}

    assert ccjin_test(tmp_path, target, "integration", call, environ, ports=zone_ports) == expected_rc
    assert [word for words in calls if words[0] == "run" for word in words[1:]] == expected_runs
    if lane and not zone_ids and not integration_ids:
        assert calls == []


@pytest.mark.parametrize("zone_exit,integration_exit,expected", [
    pytest.param(None, 0, True, id="integration-only-proven"),
    pytest.param(0, 0, True, id="both-zone-proven"),
    pytest.param(1, 0, False, id="both-zone-unproven"),
    pytest.param(None, None, False, id="neither-level"),
])
def test_ccjin_all_proven_integration_level(zone_ports, zone_exit, integration_exit, expected, tmp_path, monkeypatch):
    zone_ports.env["CODETEAM_TEST_GROUP"] = "integration"
    zone_ports.env.pop("CODETEAM_MANIFEST", None)
    calls = []

    def call(root, words, **kwargs):
        calls.append(list(words))
        level = words[words.index("--level") + 1]
        result = {"zone": zone_exit, "integration": integration_exit}[level]
        checks = [] if result is None else [{"id": level, "kind": "test", "level": level,
                                             "verdict": "proven" if result == 0 else "unproven"}]
        return {"checks": checks, "problems": [], "exit": 0 if result is None else result}

    monkeypatch.setattr(all_proven, "ccjin_json", call)
    assert all_proven.ccjin_all_proven(tmp_path, "pkg/sub", ports=zone_ports) is expected
    if zone_exit is None and integration_exit is not None:
        assert any(words[1:3] == ["--level", "integration"] for words in calls)


@pytest.mark.parametrize("scope,narrow,expected_words,exit_code,status_checks,expected_rc,cmd", [
    pytest.param("pkg/tests", {}, [], 0, True, 0, None, id="subfolder-pass"),
    pytest.param("pkg/tests", {}, [], 1, True, 1, None, id="subfolder-fail"),
    pytest.param("pkg/tests", {}, [], 5, True, 2, None, id="subfolder-broken"),
    pytest.param("pkg/tests", {}, [], 0, False, 0, None, id="subfolder-no-status-checks"),
    pytest.param("pkg", {"SWIFT_TEST_ARGS": "-filter Foo"}, ["SWIFT_TEST_ARGS=-filter Foo"], 0, True, 0, None, id="swift-filter"),
    pytest.param("pkg", {"CARGO_TEST_ARGS": "-filter Foo"}, ["CARGO_TEST_ARGS=-filter Foo"], 0, True, 0, None, id="cargo-filter"),
    pytest.param("pkg", {"PYTEST_ARGS": "-filter Foo"}, ["PYTEST_ARGS=-filter Foo"], 0, True, 0, None, id="pytest-filter"),
    pytest.param("pkg", {"CARGO_TEST_ARGS": "  cargo  ", "SWIFT_TEST_ARGS": " swift ", "PYTEST_ARGS": " pytest "},
                 ["PYTEST_ARGS=pytest", "SWIFT_TEST_ARGS=swift", "CARGO_TEST_ARGS=cargo"], 0, True, 0, None, id="all-filters-trimmed-in-order"),
    pytest.param("pkg/tests", {"PYTEST_ARGS": "  ", "CARGO_TEST_ARGS": " cargo "},
                 ["CARGO_TEST_ARGS=cargo"], 0, True, 0, None, id="blank-filter-omitted"),
    pytest.param("pkg/tests", {"ZONE_TEST_KEY_VARS": "KEY_B KEY_A KEY_BLANK", "KEY_A": " alpha ",
                               "KEY_B": " beta ", "KEY_BLANK": "  "},
                 ["KEY_B=beta", "KEY_A=alpha"], 0, True, 0, None, id="key-vars-ordered-trimmed-blank"),
    pytest.param("pkg/tests", {"CODETEAM_KINDS_BY_NAME": " 1 "},
                 ["CODETEAM_KINDS_BY_NAME=1"], 0, True, 0, None, id="kinds-unlisted"),
    pytest.param("pkg/tests", {"ZONE_TEST_KEY_VARS": "CODETEAM_KINDS_BY_NAME", "CODETEAM_KINDS_BY_NAME": " 1 "},
                 ["CODETEAM_KINDS_BY_NAME=1"], 0, True, 0, None, id="kinds-listed-once"),
    pytest.param("pkg/tests", {"CODETEAM_KINDS_BY_NAME": "2"}, [], 0, True, 0, None, id="kinds-two-unlisted"),
    pytest.param("pkg/tests", {"ZONE_TEST_KEY_VARS": "CODETEAM_RIT_SELECTOR KEY_A", "KEY_A": " alpha ",
                               "CODETEAM_RIT_SELECTOR": " chosen "},
                 ["KEY_A=alpha", "CODETEAM_RIT_SELECTOR=chosen"], 0, True, 0, None, id="rit-listed-last-once"),
    pytest.param("pkg/tests", {"CODETEAM_RIT_SELECTOR": " chosen "},
                 ["CODETEAM_RIT_SELECTOR=chosen"], 0, True, 0, None, id="rit-unlisted"),
    pytest.param("pkg/tests", {"CODETEAM_RIT_SELECTOR": "  "}, [], 0, True, 0, None, id="rit-blank-omitted"),
    pytest.param("pkg/tests", {"PYTEST_ARGS": " -k example ", "ZONE_TEST_KEY_VARS": "KEY_A", "KEY_A": " alpha "},
                 ["PYTEST_ARGS=-k example", "KEY_A=alpha"], 0, True, 0, None, id="narrow-before-key"),
    pytest.param("pkg/tests", {"PYTEST_ARGS": "-k example", "CODETEAM_TEST_GROUP": "integration"},
                 ["PYTEST_ARGS=-k example", "CODETEAM_TEST_GROUP=integration"], 0, True, 0, None,
                 id="integration-group"),
    pytest.param("pkg/tests", {"PYTEST_ARGS": "-k example", "CODETEAM_TEST_GROUP": "", "GROUP": "integration"},
                 ["PYTEST_ARGS=-k example", "CODETEAM_TEST_GROUP=integration"], 0, True, 0, None,
                 id="integration-group-fallback"),
    pytest.param("pkg/tests", {"PYTEST_ARGS": "-k example", "CODETEAM_TEST_GROUP": "integration",
                               "ZONE_TEST_KEY_VARS": "KEY_A", "KEY_A": "alpha"},
                 ["PYTEST_ARGS=-k example", "CODETEAM_TEST_GROUP=integration", "KEY_A=alpha"], 0, True, 0, None,
                 id="integration-group-before-key"),
    pytest.param("pkg", {}, [], 0, True, 0, None, id="zone-declared-checks"),
    pytest.param("pkg/tests", {}, [], 0, True, 0, ["pytest", "-q", "-k", "ccjin"], id="ccjin-pytest-argument"),
    pytest.param("pkg/tests", {}, [], 0, True, 0, ["sh", "-c", "/x/bin/zone-tool test-one tools/ccjin"], id="ccjin-path-argument"),
    pytest.param("pkg", {"PYTEST_ARGS": "-k example"}, [], 0, True, 2,
                 ["sh", "-c", "ccjin run pkg-test; touch {marker}"], id="ccjin-narrowed-refused"),
    pytest.param("pkg", {"PYTEST_ARGS": "-k example"}, [], 0, True, 2,
                 ["sh", "-c", "true\nccjin run pkg-test; touch {marker}"], id="ccjin-narrowed-newline-refused"),
    pytest.param("pkg", {"PYTEST_ARGS": "-k example"}, [], 0, True, 2,
                 ["sh", "-c", "true & ccjin run pkg-test; touch {marker}"], id="ccjin-narrowed-background-refused"),
])
def test_ccjin_zone_test_command(zone_ports, scope, narrow, expected_words, exit_code, status_checks, expected_rc, cmd,
                                 tmp_path, monkeypatch, capsys):
    from dan.zone.ccjin_zone_run import ccjin_zone_test

    zone_ports.files.ensure_folder(tmp_path / "pkg" / "tests")
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[[lanes]]\nname = "pkg-lane"\npath = "pkg"\nowns = ["pkg"]\n'
        'jin_checks = { unit = ["pkg-test"] }\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    zone_ports.env["CODETEAM_OWNS"] = "pkg"
    zone_ports.env["CODETEAM_TEST_GROUP"] = "unit"
    for name in ("SWIFT_TEST_ARGS", "CARGO_TEST_ARGS", "PYTEST_ARGS", "ZONE_TEST_KEY_VARS", "GROUP",
                 "CODETEAM_KINDS_BY_NAME", "CODETEAM_RIT_SELECTOR", "KEY_A", "KEY_B", "KEY_BLANK"):
        zone_ports.env.pop(name, None)
    for name, value in narrow.items():
        zone_ports.env[name] = value
    calls = []
    check = {"id": "pkg-test", "kind": "test", "level": "unit", "verdict": "proven", "covers": ["pkg/"]}

    def call(root, words, **kwargs):
        calls.append((root, list(words)))
        checks = [check] if words[0] == "run" or status_checks else []
        return {"verb": words[0], "checks": checks, "problems": [], "exit": exit_code, "next": ""}

    monkeypatch.setattr("dan.zone.ccjin_zone_run.ccjin_run_log", call)
    marker = tmp_path / "marker"
    if cmd is None:
        cmd = ["sh", "-c", f"make --no-print-directory test-one DIR={scope}"]
    else:
        zone_ports.env["PATH"] = str(tmp_path / "no-executables")
        cmd = [word.replace("{marker}", str(marker)) for word in cmd]
    try:
        result = ccjin_zone_test(tmp_path, scope, cmd, ports=zone_ports)
    except FileNotFoundError:
        result = None
    if scope == "pkg" and not narrow:
        assert calls[0] == (tmp_path, ["status", "--level", "unit", "pkg-test"])
    elif expected_rc == 2 and narrow:
        assert calls == []
        assert not zone_ports.files.exists(marker)
        assert result == expected_rc
        assert len(capsys.readouterr().err.splitlines()) == 1
    else:
        assert calls == [(tmp_path, ["run", "--", "env", "CODETEAM_CCJIN_INNER=1",
                                      "PYTHONDONTWRITEBYTECODE=1", *expected_words, *cmd])]
    assert result == expected_rc


@pytest.mark.parametrize("target,group,python,exit_code,command,expected", [
    pytest.param("pkg/test_thing.py", "unit", "/custom/python", 0,
                 ["/custom/python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir=.",
                  "pkg/test_thing.py"], 0, id="pytest-prefix-covered"),
    pytest.param("pkg/thing_test.py", "integration", None, 0,
                 ["/opt/homebrew/bin/python3", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir=.",
                  "pkg/thing_test.py"], 0, id="pytest-suffix-default-python"),
    pytest.param("pkg/script.py", "unit", "/custom/python", 0,
                 ["/custom/python", "pkg/script.py"], 0, id="plain-python"),
    pytest.param("pkg/check.sh", "unit", None, 0,
                 ["bash", "pkg/check.sh"], 0, id="shell"),
    pytest.param("pkg/check.sh", "unit", None, 1,
                 ["bash", "pkg/check.sh"], 1, id="exit-one"),
    pytest.param("pkg/check.sh", "unit", None, 5,
                 ["bash", "pkg/check.sh"], 2, id="exit-five"),
])
def test_ccjin_test_existing_file(zone_ports, target, group, python, exit_code, command, expected, tmp_path,
                                  monkeypatch):
    zone_ports.files.ensure_folder(tmp_path / "pkg")
    zone_ports.files.write_atomic(tmp_path / target, "")
    zone_ports.files.write_atomic(tmp_path / "jin.toml", '[[check]]\nid = "covering-whole"\nlevel = "unit"\ncovers = ["pkg/"]\n')
    zone_ports.env["CODETEAM_TEST_GROUP"] = "original-group"
    zone_ports.env["PYTHONDONTWRITEBYTECODE"] = "original-bytecode"
    calls = []

    def call(root, words, **kwargs):
        calls.append((root, words, zone_ports.env.get("CODETEAM_TEST_GROUP"), zone_ports.env.get("PYTHONDONTWRITEBYTECODE")))
        check = {"id": "covering-whole", "kind": "test", "level": "unit", "verdict": "proven"}
        return {"verb": words[0], "checks": [check], "problems": [], "exit": exit_code, "next": ""}

    environ = {"ZONE_PYTHON": python} if python else {}
    result = ccjin_test(tmp_path, target, group, call, environ, ports=zone_ports)
    assert calls == [(tmp_path, ["run", "--", *command], group, "1")]
    assert result == expected
    assert zone_ports.env["CODETEAM_TEST_GROUP"] == "original-group"
    assert zone_ports.env["PYTHONDONTWRITEBYTECODE"] == "original-bytecode"


@pytest.mark.parametrize("target,level,expected_ids", [
    pytest.param("pkg", "unit", ["pkg-first", "pkg-second"], id="lane-excludes-nested"),
    pytest.param(".", "unit", ["root-check", "free-check"], id="root-excludes-lanes"),
    pytest.param("pkg", "validation", [], id="no-own-checks-at-level"),
    pytest.param("pkg", "integration", ["pkg-rit"], id="integration-no-own-zone-checks"),
    pytest.param("empty", "unit", [], id="no-check-file-at-or-under-zone"),
])
def test_ccjin_test_folder_own_checks(zone_ports, target, level, expected_ids, tmp_path, capsys):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[[lanes]]\nname = "root"\npath = "."\n'
        '[[lanes]]\nname = "pkg"\npath = "pkg"\n'
        '[[lanes]]\nname = "inner"\npath = "pkg/inner"\n'
        '[[lanes]]\nname = "empty"\npath = "empty"\n')
    zone_ports.files.ensure_folder(tmp_path / "empty")
    for folder, checks in [
        (".", [("root-check", "unit")]),
        ("free", [("free-check", "unit")]),
        ("pkg", [("pkg-first", "unit"), ("pkg-second", "unit"), ("pkg-rit", "integration")]),
        ("pkg/inner", [("inner-check", "unit"), ("inner-validation", "validation")]),
    ]:
        directory = tmp_path / folder
        zone_ports.files.ensure_folder(directory)
        zone_ports.files.write_atomic(directory / "jin.toml", "".join(f'[[check]]\nid = "{name}"\nlevel = "{check_level}"\n' for name, check_level in checks))
    calls = []

    def call(root, words, **kwargs):
        calls.append(words)
        return {"verb": words[0], "checks": [], "problems": [], "exit": 0}

    result = ccjin_test(tmp_path, target, level, call, {"CODETEAM_MANIFEST": str(manifest)}, ports=zone_ports)
    if expected_ids:
        assert calls[0] == ["status", "--level", level, *expected_ids]
    else:
        assert calls == []
        assert result == 8
        assert f"test-one: {target}: no {level} checks" in capsys.readouterr().out


@pytest.mark.parametrize("target,swift_args,expected_rc", [
    pytest.param("pkg/tests", None, 0, id="non-zone-folder"),
    pytest.param("pkg", "--filter X", 2, id="narrowed-zone"),
])
def test_cmd_test_one_ccjin_folder(zone_ports, target, swift_args, expected_rc, tmp_path, monkeypatch):
    import importlib

    module = importlib.import_module("dan.zone.cmd_test_one")
    zone_ports.files.ensure_folder(tmp_path / target)
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\nroot_files = ["jin.toml"]\n'
                        '[[lanes]]\nname = "pkg"\npath = "pkg"\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    zone_ports.env["CODETEAM_ZONE"] = "pkg"
    zone_ports.env["CODETEAM_TEST_GROUP"] = "unit"
    zone_ports.env.pop("CODETEAM_CCJIN_INNER", None)
    for name in ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS"):
        zone_ports.env.pop(name, None)
    if swift_args:
        zone_ports.env["SWIFT_TEST_ARGS"] = swift_args
    monkeypatch.chdir(tmp_path)

    calls = []

    def call(root, words, **kwargs):
        calls.append((root, list(words)))
        return {"verb": words[0], "checks": [], "problems": [], "exit": 0}

    monkeypatch.setattr(module, "ccjin_run_log", call)
    assert module.cmd_test_one([target], ports=zone_ports) == expected_rc
    if expected_rc:
        assert calls == []
    else:
        assert len(calls) == 1
        assert calls[0][0] == tmp_path
        assert calls[0][1][:5] == ["run", "--", "env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1"]
        assert calls[0][1][-2:] == ["test-one", "pkg/tests"]


@pytest.mark.parametrize("level", [pytest.param("zone", id="no-own-unit-checks")])
def test_jin_covered_folder_without_unit_checks(zone_ports, level, tmp_path, monkeypatch, capsys):
    import importlib

    module = importlib.import_module("dan.zone.cmd_covered")
    zone_ports.files.ensure_folder(tmp_path / "pkg")
    zone_ports.files.write_atomic(tmp_path / "pkg" / "jin.toml", f'[[check]]\nid = "pkg-check"\nlevel = "{level}"\n')
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[[lanes]]\nname = "pkg"\npath = "pkg"\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    zone_ports.env["CODETEAM_ZONE"] = "pkg"
    calls = []
    monkeypatch.setattr(module, "ccjin_json", lambda root, words, **kwargs: calls.append((root, words)))
    assert module._jin_covered(tmp_path, ports=zone_ports) == 1
    assert calls == []
    assert "not covered: no unit check is proven on this exact code" in capsys.readouterr().out
