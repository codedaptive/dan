"""Stage 6 reads a local kept log and routes per-file findings (D571)."""
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_validation_files", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

C = "c" * 40
LOG_PATH = "~/land-check-logs/" + "c" * 40 + ".log"


@pytest.fixture
def kept_log(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    logs = tmp_path / "land-check-logs"
    logs.mkdir()
    (logs / (C + ".log")).write_text(
        "unrelated build output\n" * 450 +
        " ❯  engine  __tests__/mcp-daemon.test.ts (17 tests | 8 failed) 30007ms\n" +
        "\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m "
        "__tests__/mcp-daemon.test.ts\x1b[2m > \x1b[22mmcp daemon\x1b[2m > \x1b[22mstarts one server\n" +
        " FAIL   engine  __tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install\n")
    monkeypatch.setattr(cl, "all_findings", lambda team: [])
    monkeypatch.setattr(cl, "ssh", lambda *args, **kwargs: pytest.fail("local run must not use ssh"))
    return SimpleNamespace(c=lambda k, d: d, notify=lambda *a: None, manifest="m.toml", landing="landing",
                           zones={"__tests__/mcp-daemon.test.ts": ["__tests__/mcp-daemon.test.ts"]})


def test_failed_local_log_names_files_and_their_tests(kept_log):
    assert cl.validation_test_rows(kept_log, {"local": True}, C, {"result": "fail", "tail": "last output"}) == [
        {"name": "__tests__/mcp-daemon.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/mcp-daemon.test.ts > mcp daemon > starts one server"], "log": LOG_PATH},
        {"name": "__tests__/daemon-older-version.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"],
         "log": LOG_PATH}]


def test_hung_local_log_keeps_suite_beside_files(kept_log):
    rows = cl.validation_test_rows(kept_log, {"local": True}, C, {"result": "hung", "seconds": 41, "tail": ""})
    assert rows == [
        {"name": "__tests__/mcp-daemon.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/mcp-daemon.test.ts > mcp daemon > starts one server"], "log": LOG_PATH},
        {"name": "__tests__/daemon-older-version.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"],
         "log": LOG_PATH},
        {"name": "suite", "result": "hung", "seconds": 41,
         "failing": ["__tests__/mcp-daemon.test.ts > mcp daemon > starts one server",
                     "__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"],
         "log": LOG_PATH}]


def test_local_file_finding_names_kept_log(kept_log, monkeypatch):
    rows = cl.validation_test_rows(kept_log, {"local": True}, C, {"result": "fail", "tail": ""})
    saved = []
    monkeypatch.setattr(cl, "load_findings", lambda team, feature: [])
    monkeypatch.setattr(cl, "save_findings", lambda team, feature, items: saved.extend(items))
    cl.open_validation_finding(kept_log, C, rows[0], "now")
    assert saved[0]["what"].endswith("; log: ~/land-check-logs/" + "c" * 40 + ".log")
