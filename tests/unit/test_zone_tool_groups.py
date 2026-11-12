"""zone-tool and D281's test groups when the repo's own Makefile reads GROUP (Orc-Moot #3982, 2026-11-12).

moot's test-one reads GROUP, and its Package.swift declares the integration and validation test targets only for
their GROUP. make exports a command-line GROUP=integration to zone-tool and to the queued job, but zone-tool read
only CODETEAM_TEST_GROUP, so the record of such a run said group "unit" (and counted as unit proof at its commit),
and a clean check of the unit targets answered for a GROUP=integration run at the same code.
"""

import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def zt():
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("zone_tool_groups", str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode


@pytest.fixture
def env(monkeypatch):
    for name in ("CODETEAM_TEST_GROUP", "GROUP", "ZONE_CHECK", "CODETEAM_OWNS"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.mark.parametrize("test_group, group, expect", [
    (None, None, "unit"),
    (None, "integration", "integration"),
    (None, "  validation ", "validation"),
    ("integration", None, "integration"),
    ("validation", "unit", "validation"),
    ("  ", "integration", "integration"),
    (None, "  ", "unit"),
])
def test_group_reads_codeteam_test_group_then_group(zt, env, test_group, group, expect):
    if test_group is not None:
        env.setenv("CODETEAM_TEST_GROUP", test_group)
    if group is not None:
        env.setenv("GROUP", group)
    assert zt.test_group() == expect


def checks(zt, env, tmp_path):
    """run_check over pk/A with a fake ZONE_CHECK_CMD: the GROUP each real run saw, and the guard state."""
    (tmp_path / "pk" / "A").mkdir(parents=True)
    env.setenv("ZONE_CHECK_CMD", "true")
    seen = []

    def run(cmd, **kw):
        seen.append(kw["env"].get("GROUP"))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    env.setattr(subprocess, "run", run)
    return seen, {"check": {}}


def test_a_clean_unit_check_does_not_answer_for_an_integration_run(zt, env, tmp_path):
    seen, g = checks(zt, env, tmp_path)
    assert zt.run_check(tmp_path, "pk/A", "h1", g)[0] is True
    assert zt.run_check(tmp_path, "pk/A", "h1", g)[0] is True        # the same group and code: from the cache
    assert seen == [None]
    env.setenv("GROUP", "integration")
    assert zt.run_check(tmp_path, "pk/A", "h1", g)[0] is True
    assert seen == [None, "integration"]                              # run again, with the caller's GROUP
    assert zt.run_check(tmp_path, "pk/A", "h1", g)[0] is True
    assert seen == [None, "integration"]
    env.delenv("GROUP")
    zt.run_check(tmp_path, "pk/A", "h1", g)
    assert seen == [None, "integration", None]                        # nor does an integration check answer for unit
