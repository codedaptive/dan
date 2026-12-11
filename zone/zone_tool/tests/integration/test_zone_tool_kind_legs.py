"""Real test-one kind selection and per-file run records."""
import json
import re
import subprocess
import sys

import pytest


@pytest.mark.parametrize("group,target,owns,imported,executed,seconds,hint,unfiltered", [
    pytest.param("integration", "pkg", "", {"n", "i"}, ["i"],
                 {"pkg/tests/integration/test_i.py"}, False, False, id="integration-folder"),
    pytest.param("unit", "pkg", "", {"n", "u"}, ["n", "shell", "u"],
                 {"pkg/tests/test_n.py", "pkg/tests/unit/test_u.py", "pkg/tests/plain.sh"}, False, False, id="unit-folder"),
    pytest.param("integration", ".",
                 "pkg/tests/unit/test_u.py:pkg/tests/integration/test_i.py:pkg/tests/validation/test_v.py",
                 {"i"}, ["i"], {"pkg/tests/integration/test_i.py"}, True, False, id="integration-owned-files"),
    pytest.param("unit", ".",
                 "pkg/tests/unit/test_u.py:pkg/tests/integration:pkg/tests/validation/test_v.py",
                 {"u"}, ["u"], {"pkg/tests/unit/test_u.py"}, False, True, id="unit-mixed-owned-unfiltered"),
    pytest.param("unit", ".", "pkg", {"n", "u"}, ["n", "shell", "u"],
                 {"pkg/tests/test_n.py", "pkg/tests/unit/test_u.py", "pkg/tests/plain.sh"},
                 False, True, id="unit-owned-folder-unfiltered"),
])
def test_kind_legs_and_file_seconds(kind_legs, root, group, target, owns, imported, executed, seconds, hint, unfiltered):
    repo, env, tool, imports, executions = kind_legs
    env.update(CODETEAM_TEST_GROUP=group, GROUP=group, CODETEAM_OWNS=owns)
    if unfiltered:
        env.pop("CODETEAM_KINDS_BY_NAME", None)
    run = tool("test", "--key", "k", "--", sys.executable, str(root / "bin/zone-tool"), "test-one", target)
    assert run.returncode == 0, run.stdout + run.stderr
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    observations = [json.loads(line) for line in imports.read_text().splitlines()]
    names = [path.rsplit("/", 1)[-1][5:-3] for path, _ in observations]
    named = [(name, observed_group) for name, (_, observed_group) in zip(names, observations) if name != "n"]
    values = record.get("file_seconds", {})
    assert {
        "imports": set(names),
        "named_imports": named,
        "executions": sorted(executions.read_text().splitlines()),
        "file_seconds": set(values),
        "numeric_seconds": all(isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0
                               for value in values.values()),
        "unit_hint": "CODETEAM_TEST_GROUP=unit" in run.stdout if hint else False,
    } == {
        "imports": imported,
        "named_imports": [(next(iter(imported - {"n"})), group)],
        "executions": executed,
        "file_seconds": seconds,
        "numeric_seconds": True,
        "unit_hint": hint,
    }


@pytest.mark.parametrize("group,args,files,unfiltered,expected", [
    pytest.param("integration", "pkg/tests/integration/test_i.py", {}, False,
                 {"returncode": 0, "executions": ["i"], "groups": ["integration"], "calls": 1}, id="one-file"),
    pytest.param("integration", "pkg/tests/integration/test_i.py pkg/tests/integration/deep/test_j.py", {}, False,
                 {"returncode": 0, "executions": ["i", "j"], "groups": ["integration", "integration"], "calls": 2},
                 id="two-files"),
    pytest.param("unit", "-ktest_u", {}, False, {"returncode": 0, "executions": ["u"], "groups": []}, id="k-word"),
    pytest.param("unit", "pkg/tests/unit/test_u.py ./pkg/tests/unit/test_u.py", {}, False,
                 {"returncode": 0, "executions": ["u"], "groups": []}, id="duplicate-file-spellings"),
    pytest.param("unit", "pkg/tests/integration/test_i.py", {}, False,
                 {"returncode": 2, "executions": [], "groups": []}, id="other-group"),
    pytest.param("unit", "pkg/tests/unit/test_u.py pkg/tests/integration/harness_check.py",
                 {"pkg/tests/integration/harness_check.py":
                  "import os\nfrom pathlib import Path\ndef test_harness():\n"
                  "    with Path(os.environ['TEST_RUN_LOG']).open('a') as log: log.write('harness\\n')\n"},
                 True, {"returncode": 2, "executions": [], "groups": []}, id="unnamed-other-group"),
    pytest.param("unit", "pkg/tests/unit/test_broken.py pkg/tests/unit/test_u.py",
                 {"pkg/tests/unit/test_broken.py": "import no_such_module_for_this_row\n"}, False,
                 {"returncode": 1, "result": "FAIL", "failure_names_file": True, "failure_names_other": False},
                 id="collect-error"),
])
def test_pytest_args_file_narrowing(kind_legs, root, group, args, files, unfiltered, expected):
    repo, env, tool, _, executions = kind_legs
    groups = repo / "groups.log"
    groups.write_text("")
    env.update(CODETEAM_TEST_GROUP=group, GROUP=group, CODETEAM_OWNS="pkg/tests",
               PYTEST_ARGS=args, TEST_GROUP_LOG=str(groups))
    if unfiltered:
        env.pop("CODETEAM_KINDS_BY_NAME", None)
    for path, content in files.items():
        (repo / path).write_text(content)
    integration_test = repo / "pkg/tests/integration/test_i.py"
    integration_test.write_text(integration_test.read_text() +
                                "    with Path(os.environ['TEST_GROUP_LOG']).open('a') as log: "
                                "log.write(os.environ.get('CODETEAM_TEST_GROUP', '') + '\\n')\n")
    if "test_j.py" in args:
        second = repo / "pkg/tests/integration/deep/test_j.py"
        second.parent.mkdir(parents=True)
        second.write_text(integration_test.read_text().replace("test_i.py", "test_j.py")
                          .replace("test_i(", "test_j(").replace("'i' +", "'j' +"))
    run = tool("test", "--key", "k", "--", sys.executable, str(root / "bin/zone-tool"), "test-one", ".")
    observed = {"returncode": run.returncode}
    if "executions" in expected:
        observed["executions"] = sorted(executions.read_text().splitlines())
        observed["groups"] = sorted(groups.read_text().splitlines())
    if "calls" in expected:
        observed["calls"] = sum(line.startswith("test-one: run ") for line in run.stdout.splitlines())
    if "result" in expected:
        record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
        observed["result"] = record["result"]
        observed["failure_names_file"] = any(
            line.startswith("FAIL ") and "pkg/tests/unit/test_broken.py" in line for line in record["tail"]
        )
        observed["failure_names_other"] = any(
            line.startswith("FAIL ") and "pkg/tests/unit/test_u.py" in line for line in record["tail"]
        )
    assert observed == expected, run.stdout + run.stderr


def test_make_named_integration_file_uses_integration_record(kind_legs, root, tmp_path):
    repo, env, _, _, executions = kind_legs
    groups = tmp_path / "groups.log"
    groups.write_text("")
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"),
               ZONE_CHECK="0", ZONE_JOB_WAIT="0", CODETEAM_BUILDQ_LAUNCH="/nonexistent",
               CODETEAM_OWNS="", TEST_GROUP_LOG=str(groups), PYTHONDONTWRITEBYTECODE="1")
    env.pop("GROUP", None)
    env.pop("CODETEAM_TEST_GROUP", None)
    integration_test = repo / "pkg/tests/integration/test_i.py"
    integration_test.write_text(integration_test.read_text() +
                                "    with Path(os.environ['TEST_GROUP_LOG']).open('a') as log: "
                                "log.write(os.environ.get('CODETEAM_TEST_GROUP', '') + '\\n')\n")
    command = ["make", "--no-print-directory", "zone-test-one", "DIR=pkg/tests/integration/test_i.py"]
    first = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True)
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    observed = {"first_exit": first.returncode, "first_executions": executions.read_text().splitlines(),
                "first_groups": groups.read_text().splitlines(), "result": record["result"], "group": record["group"]}
    second = subprocess.run(command, cwd=repo, env=dict(env, CODETEAM_TEST_GROUP="integration"),
                            capture_output=True, text=True)
    observed.update(second_exit=second.returncode, executions=executions.read_text().splitlines(),
                    groups=groups.read_text().splitlines(), records=len(list(repo.glob(".test-record-*.json"))))
    assert observed == {"first_exit": 0, "first_executions": ["i"], "first_groups": ["integration"],
                        "result": "PASS", "group": "integration", "second_exit": 0, "executions": ["i"],
                        "groups": ["integration"], "records": 1}, first.stdout + first.stderr + second.stdout + second.stderr


@pytest.mark.parametrize("nested_kind_legs,unnamed", [
    pytest.param(False, False, id="nested-only"),
    pytest.param(True, True, id="nested-with-unnamed"),
], indirect=["nested_kind_legs"])
def test_nested_integration_overrides_unit_folder(nested_kind_legs, root, unnamed):
    repo, tool, imports, executions = nested_kind_legs
    run = tool("test", "--key", "k", "--", sys.executable, str(root / "bin/zone-tool"), "test-one", "pkg")
    assert run.returncode == 0, run.stdout + run.stderr
    observations = [json.loads(line) for line in imports.read_text().splitlines()]
    assert [entry for entry in observations if entry[0] != "pkg/tests/test_n.py"] == [
        ["pkg/tests/unit/integration/test_i2.py", "integration"]
    ]
    assert any(path == "pkg/tests/test_n.py" for path, _ in observations) == unnamed
    assert executions.read_text().splitlines() == ["pkg/tests/unit/integration/test_i2.py"]
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    assert set(record["file_seconds"]) == {"pkg/tests/unit/integration/test_i2.py"}


def test_failure_tail_keeps_assertion_without_durations(duration_failure, root):
    repo, tool = duration_failure
    run = tool("test", "--key", "k", "--", sys.executable, str(root / "bin/zone-tool"), "test-one", "test_many.py")
    assert run.returncode == 1, run.stdout + run.stderr
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    assert record["result"] == "FAIL"
    assert any("DISTINCT_FAILURE_TOKEN" in line for line in record["tail"])
    assert not any(re.search(r"\b\d+\.\d+s\s+(?:setup|call|teardown)\s+.*::", line) for line in record["tail"])
