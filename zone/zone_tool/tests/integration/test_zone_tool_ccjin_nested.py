import os
import shlex
import signal
import subprocess

import pytest

from zone_tool.tests.conftest import ROOT


@pytest.mark.parametrize("target,variable,args,runtime_if", [
    pytest.param("zone-test-one", "ZONE_TEST_ONE_CMD", ["DIR=pkg/tests"], False, id="test-one"),
    pytest.param("zone-test", "ZONE_TEST", [], False, id="zone-test"),
    pytest.param("zone-test", "ZONE_TEST", [], True, id="zone-test-runtime-if"),
    pytest.param("zone-test", "ZONE_TEST", [], "newline", id="zone-test-newline"),
    pytest.param("zone-test", "ZONE_TEST", [], "land", id="zone-test-land-pytest-chain"),
    pytest.param("zone-test", "ZONE_TEST", [], "adhoc", id="zone-test-adhoc-pytest"),
    pytest.param("zone-test-one", "ZONE_TEST_ONE_CMD", ["DIR=pkg/tests"], "adhoc", id="test-one-adhoc-pytest"),
])
def test_ccjin_command_is_not_nested(jin_team, target, variable, args, runtime_if):
    repo, env, _, _, _ = jin_team
    (repo / "mod.py").write_text("value = 1\n")
    if target == "zone-test-one":
        (repo / "pkg/tests/test_mod.py").write_text("def test_pass():\n    assert True\n")
    env.update(MAKEFILES=str(ROOT / "zone/zone.mk"), CODETEAM_HOME=str(ROOT),
               CODETEAM_BUILDQ_TICKET="in-place", ZONE_CHECK="0", CODETEAM_ZONE="pkg/tests")
    env[variable] = f'{shlex.quote(env["ZONE_CCJIN"])} run pkg-test'
    if runtime_if == "newline":
        env[variable] = f'true\n{env[variable]}'
    elif runtime_if == "land":
        env[variable] = (f'{shlex.quote(env["ZONE_CCJIN"])} run -- /opt/homebrew/bin/python3 -m pytest -q '
                         f'-p no:cacheprovider pkg/tests && {env[variable]}')
    elif runtime_if == "adhoc":
        env[variable] = (f'{shlex.quote(env["ZONE_CCJIN"])} run -- /opt/homebrew/bin/python3 -m pytest -q '
                         f'-p no:cacheprovider pkg/tests/test_mod.py')
    elif runtime_if:
        env["X"] = "unit"
        env[variable] = f'if [ "$$X" = unit ]; then {env[variable]}; else {env[variable]} pkg-zone; fi'
    command = ["make", "--no-print-directory", target, *args]
    if runtime_if == "newline":
        command = [str(ROOT / "bin/zone-tool"), "test", "--scope", "pkg/tests", "--", "sh", "-c", env.pop(variable)]
    elif runtime_if == "land":
        command = [str(ROOT / "bin/zone-tool"), "test", "--scope", "pkg/tests", "--", "env",
                   "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1", "sh", "-c", env.pop(variable)]
    process = subprocess.Popen(command, cwd=repo, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        output, _ = process.communicate(timeout=120)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate()
        pytest.fail(f"make hung waiting for nested ccjin:\n{output}")
    assert process.returncode == 0, output
    assert not any("CODETEAM_CCJIN_INNER=1" in line and env["ZONE_CCJIN"] in line
                   for line in output.splitlines()), output
    if target == "zone-test" and runtime_if == "adhoc":
        assert sum("test_mod.py" in line and "  proven  " in line for line in output.splitlines()) == 1, output
    elif target == "zone-test":
        assert sum(line.startswith("pkg-test  test  proven  ") and " ran " in line for line in output.splitlines()) == 1, output
    else:
        assert sum("test-one pkg/tests" in line and "command  proven  ran " in line
                   for line in output.splitlines()) == 1, output
