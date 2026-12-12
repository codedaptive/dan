import sys
from pathlib import Path

import pytest

from zone_tool.tests.conftest import ROOT, run


@pytest.mark.parametrize("source", [
    pytest.param("make", id="make-command-line"),
    pytest.param("environment", id="environment"),
    pytest.param("product-makefile", id="product-makefile"),
])
def test_ccjin_key_words_receipt(jin_team, tmp_path, source):
    repo, env, _, git, _ = jin_team
    Path(env["CODETEAM_MANIFEST"]).write_text('[land]\nroot_files = ["jin.toml"]\n')
    (repo / "pkg/jin.toml").unlink()
    (repo / "pkg/tests/test_mod.py").write_text('''import os
from pathlib import Path


def test_value():
    with Path(os.environ["MOOT_COUNT"]).open("a") as counter:
        counter.write(os.environ.get("MOOT_X", "<missing>") + "\\n")
''')
    if source == "product-makefile":
        (repo / "Makefile").write_text("ZONE_TEST_KEY_VARS = MOOT_X\nMOOT_X = $(MOOT_VALUE)\n")
    git("add", "-A")
    git("commit", "-qm", "ad hoc key variable test")
    env.pop("CODETEAM_BUILDQ_TICKET", None)
    env.pop("MOOT_X", None)
    env.pop("ZONE_TEST_KEY_VARS", None)
    counter = tmp_path / "counter"
    env.update(CODETEAM_HOME=str(ROOT), MAKEFILES=str(ROOT / "zone/zone.mk"),
               ZONE_TOOL=str(ROOT / "bin/zone-tool"),
               CODETEAM_SESSION="zonetool", CODETEAM_OWNS="pkg",
               CODETEAM_LEDGER_ROOT=str(tmp_path), CODETEAM_BUILDQ_LAUNCH="/nonexistent",
               CODETEAM_BUILDQ_START_WAIT="0.5", CODETEAM_BUILDQ_TICK="0.2", CODETEAM_LANDING="1",
               ZONE_CHECK="0", ZONE_JOB_WAIT="0", MOOT_COUNT=str(counter),
               ZONE_PYTHON=sys.executable, PYTEST_ARGS="-k test_value")
    if source != "product-makefile":
        env["ZONE_TEST_KEY_VARS"] = "MOOT_X"
    for value in ("1", "2", "2"):
        args = ["make", "--no-print-directory", "zone-test-one", "DIR=pkg"]
        call_env = env.copy()
        if source == "make":
            args.append(f"MOOT_X={value}")
        elif source == "environment":
            call_env["MOOT_X"] = value
        else:
            call_env["MOOT_VALUE"] = value
        result = run(args, repo, call_env)
        assert result.returncode == 0, result.stdout + result.stderr
    assert counter.read_text().splitlines() == ["1", "2"]
