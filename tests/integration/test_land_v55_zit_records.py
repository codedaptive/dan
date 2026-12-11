"""ZIT commands joined to real zone folders, make and zone-tool records.

The team keeps its history with Wuji: the sandbox's manifest sets [land] history = "ccwuji", and the first
wo-cut's setup runs `ccwuji init` in the sandbox repo, so each zone folder is a ccwuji folder.
Nested zone-tool runs retain an outer make job's ticket when present. Otherwise
the sandbox's isolated queue uses zone-tool's local fallback, never the live runner.
Every inner run writes its own execution record.
"""

import json
import os

import pytest

from test_land_v55_real import (
    TeamSandbox, pytestmark, repository_seed, sandbox,
)


@pytest.fixture
def zit_box(sandbox: TeamSandbox) -> TeamSandbox:
    box = sandbox
    # An outer request filter must not deselect the disposable repo's probe tests.
    box.env.pop("PYTEST_ADDOPTS", None)
    if ticket := os.environ.get("CODETEAM_BUILDQ_TICKET"):
        box.env["CODETEAM_BUILDQ_TICKET"] = ticket
    files = {
        "Makefile": '.PHONY: test-one\ntest-one:\n\t@$(ZONE_TOOL) test-one "$(DIR)"\n',
        "app/tests/test_probe.py": '''import os
from pathlib import Path


def test_zone_inputs():
    assert os.environ["CODETEAM_TEST_GROUP"] == "integration"
    assert Path("README.md").read_text() == "root build input\\n"
    assert Path("lib/l.txt").read_text() == "dependency\\n"
    Path(".zit-app-ran").write_text("app integration executed\\n")
''',
        "lib/tests/test_probe.py": '''def test_must_not_run_for_orc():
    raise AssertionError("orc ran a named zone's lib root")
''',
        "checks/tests/test_probe.py": '''import os
from pathlib import Path


def test_unowned_input():
    assert os.environ["CODETEAM_TEST_GROUP"] == "integration"
    assert Path("README.md").read_text() == "root build input\\n"
    Path(".zit-unowned-ran").write_text("unowned integration executed\\n")
''',
    }
    for name, contents in files.items():
        path = box.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
    box.git("add", ".")
    box.git("commit", "-qm", "seed real ZIT roots and make target")
    box.git("branch", "-f", "integration", "HEAD")
    box.git("branch", "-f", "landing", "HEAD")
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]\n',
        'root_files = ["README.md", "Makefile"]\n',
    ))
    return box


def test_orc_zit_runs_unowned_root_and_prints_real_zone_tool_record(
    zit_box: TeamSandbox,
) -> None:
    box = zit_box
    box.land("wo-cut", "orc", "orc-roots",
             "--goal", "Exercise the unowned root through the orc zone.",
             "--done", "Only the unowned integration probe runs and its record passes.")
    folder = box.team / "zwt/orc"
    assert (folder / "app/tests/test_probe.py").is_file()
    assert (folder / "lib/tests/test_probe.py").is_file()

    result = box.land("zit", "orc")

    assert "zit orc: PASS" in result.stdout
    assert (folder / ".zit-unowned-ran").read_text() == "unowned integration executed\n"
    assert not (folder / ".zit-app-ran").exists()
    records = list(folder.glob(".test-record-*.json"))
    assert len(records) == 1
    record = json.loads(records[0].read_text())
    assert record["key"] == "one checks group=integration test-group=integration"
    assert record["group"] == "integration"
    assert record["result"] == "PASS"
    assert record["exit"] == 0
    assert f"  ran {record['key']}:" in result.stdout
    log = (folder / record["log"]).read_text()
    summaries = [
        line.strip() for line in log.splitlines()
        if line.strip().startswith("1 passed in ")
    ]
    assert len(summaries) == 1
    assert f"    {summaries[0]}" in result.stdout


def test_zit_fails_when_real_makefile_has_no_test_one(zit_box: TeamSandbox) -> None:
    box = zit_box
    (box.repo / "Makefile").write_text(".PHONY: build\nbuild:\n\t@true\n")
    box.git("add", "Makefile")
    box.git("commit", "-qm", "seed Makefile without test-one")
    box.cut("no-target")
    folder = box.team / "zwt/app"

    result = box.land("zit", "app", expected=3)

    assert "zit app: could not start: no test target:" in result.stdout
    assert "has no test-one" in result.stdout
    assert "zit app: FAIL" in result.stdout
    record, = [json.loads(path.read_text()) for path in folder.glob(".test-record-*.json")]
    assert record["result"] == "FAIL"
    assert record["exit"] != 0
    assert "No rule to make target" in (folder / record["log"]).read_text()
    assert not (folder / ".zit-app-ran").exists()


def test_started_zit_with_real_no_tests_record_passes(zit_box: TeamSandbox) -> None:
    box = zit_box
    (box.repo / "app/README.md").write_text("")
    box.git("rm", "app/tests/test_probe.py")
    box.git("add", "app/README.md")
    box.git("commit", "-qm", "seed app without integration tests")
    box.cut("empty-zit")
    folder = box.team / "zwt/app"

    result = box.land("zit", "app")

    assert "zit app: no zone integration tests" in result.stdout
    assert "zit app: PASS" in result.stdout
    record, = [json.loads(path.read_text()) for path in folder.glob(".test-record-*.json")]
    assert record["result"] == "NO TESTS"
    assert record["group"] == "integration"
    assert record["exit"] == 0
    assert f"  ran {record['key']}:\n    no tests" in result.stdout
    assert "test-one: app: no tests" in (folder / record["log"]).read_text()
    assert not (folder / ".zit-app-ran").exists()
