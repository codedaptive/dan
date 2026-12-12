import pytest

from zone_tool.tests.conftest import ROOT, run


@pytest.mark.parametrize("source", [
    pytest.param("make", id="make-command-line"),
    pytest.param("environment", id="environment"),
])
def test_zone_test_one_ccjin_caller_env(jin_team, tmp_path, source):
    repo, env, _, git, _ = jin_team
    (repo / "pkg/jin.toml").write_text('''[[check]]
id = "pkg-test"
kind = "test"
runner = "pytest"
level = "unit"
covers = ["."]
caller_env = ["MOOT_X"]
run = ["python3", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]
''')
    (repo / "pkg/tests/test_mod.py").write_text('''import os
from pathlib import Path


def test_value():
    with Path(os.environ["MOOT_COUNT"]).open("a") as counter:
        counter.write(os.environ.get("MOOT_X", "<missing>") + "\\n")
''')
    git("add", "pkg/jin.toml", "pkg/tests/test_mod.py")
    git("commit", "-qm", "key test by caller environment")
    env.pop("CODETEAM_BUILDQ_TICKET", None)
    env.pop("MOOT_X", None)
    counter = tmp_path / "counter"
    env.update(CODETEAM_HOME=str(ROOT), MAKEFILES=str(ROOT / "zone/zone.mk"),
               ZONE_TOOL=str(ROOT / "bin/zone-tool"), ZONE_TEST_KEY_VARS="MOOT_X",
               CODETEAM_SESSION="zonetool", CODETEAM_OWNS="pkg",
               CODETEAM_LEDGER_ROOT=str(tmp_path), CODETEAM_BUILDQ_LAUNCH="/nonexistent",
               CODETEAM_BUILDQ_START_WAIT="0.5", CODETEAM_BUILDQ_TICK="0.2", CODETEAM_LANDING="1",
               ZONE_CHECK="0", ZONE_JOB_WAIT="0", MOOT_COUNT=str(counter))
    for value in ("1", "2", "2"):
        args = ["make", "--no-print-directory", "zone-test-one", "DIR=pkg"]
        call_env = env.copy()
        if source == "make":
            args.append(f"MOOT_X={value}")
        else:
            call_env["MOOT_X"] = value
        result = run(args, repo, call_env)
        assert result.returncode == 0, result.stdout + result.stderr
    assert counter.read_text().splitlines() == ["1", "2"]
