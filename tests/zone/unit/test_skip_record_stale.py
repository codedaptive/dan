# codechi:test zit
import json

import pytest
from dan.zone.load_span import LoadSpan
from dan.zone.ports import local_time
from dan.zone.record_hit import record_hit
from dan.zone.record_path import record_path
from dan.zone.write_run_record import write_run_record


@pytest.mark.parametrize("log, expected", [
    pytest.param("===== 3 passed, 2 skipped in 0.12s =====", 2, id="one-leg"),
    pytest.param("= 3 passed, 2 skipped in 0.12s =\n= 4 passed, 1 skipped in 0.2s =", 3, id="two-legs"),
    pytest.param("\x1b[33m= 4 passed, 1 skipped in 0.5s =\x1b[0m", 1, id="colour"),
    pytest.param("= 3 passed in 0.2s =", 0, id="no-skips"),
    pytest.param("note: 5 skipped earlier", 0, id="not-stats"),
    pytest.param("= 3 passed, 2 skipped in 0.12s =\n" + "noise\n" * 45, 2, id="outside-tail"),
    pytest.param("\x1b[2m Tests \x1b[22m \x1b[33m5 skipped\x1b[39m (5)", 5, id="vitest-only"),
    pytest.param(" Tests  2 skipped | 1 todo (3)", 2, id="vitest-todo"),
    pytest.param(" Test Files  2 skipped (2)\n      Tests  3 passed | 4 skipped (7)", 4, id="vitest-files-not-counted"),
    pytest.param("= 3 passed, 2 skipped in 0.12s =\n Tests  1 passed | 3 skipped (4)", 5, id="mixed-pytest-vitest"),
    pytest.param("test result: ok. 3 passed; 0 failed; 2 ignored; 0 measured; 0 filtered out; finished in 0.01s", 0,
                 id="cargo-ignored"),
])
def test_write_run_record_skipped(zone_ports, tmp_path, log, expected):
    log_path = tmp_path / "run.log"
    zone_ports.files.write_atomic(log_path, log)
    started = (local_time(zone_ports.clock), zone_ports.clock.monotonic(), zone_ports.usage(), LoadSpan(zone_ports.load))
    write_run_record(tmp_path, "key", {"commit": None}, started, zone_ports.rules.build_clock(), log_path,
                     log.splitlines()[-40:], 0, "PASS", None, ports=zone_ports)
    record = json.loads(zone_ports.files.read_text(record_path(tmp_path, "key")))
    assert record.get("skipped") == expected


@pytest.mark.parametrize("branch", ["whole", "restamp"])
@pytest.mark.parametrize("extra, hit", [
    pytest.param({"skipped": 1}, False, id="skipped"),
    pytest.param({"skipped": 0}, True, id="clean"),
    pytest.param({"result": "FAIL", "skipped": 1}, False, id="failed-skipped"),
    pytest.param({"tail": ["= 3 passed, 1 skipped in 0.2s ="]}, False, id="legacy-skipped"),
    pytest.param({"tail": ["= 3 passed in 0.2s ="]}, True, id="legacy-clean"),
])
def test_record_hit_skipped(zone_ports, tmp_path, patch_zt, branch, extra, hit):
    patch_zt("snapshot", lambda root: ("tree", []))
    patch_zt("scope_dirs", lambda root, arg: ["pkg!rust"])
    patch_zt("code_hash", lambda root, scope, snap: {
        None: "whole-now", ("pkg!rust",): "narrow-now", ("pkg",): "wide-now",
    }[tuple(scope) if scope is not None else None])
    rec = {"result": "PASS", "salt": "s", "command": "run", "hash": "whole-now"} | extra
    if branch == "restamp":
        rec.update(hash="old-whole", scope=["pkg"], scope_hash="wide-now")
    path = record_path(tmp_path, "key")
    zone_ports.files.write_atomic(path, json.dumps(rec))
    before = zone_ports.files.read_text(path)
    actual = record_hit(tmp_path, "key", "s", "pkg", "run", ports=zone_ports)[0]
    assert (actual is not None) is hit
    if hit and branch == "restamp":
        assert json.loads(zone_ports.files.read_text(path)) == rec | {"scope": ["pkg!rust"], "scope_hash": "narrow-now"}
    else:
        assert zone_ports.files.read_text(path) == before
