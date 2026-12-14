
import pytest
from dan.zone.ccjin_zone_run import ccjin_zone_test


@pytest.mark.parametrize(
    "landing,cmd,rc,narrow,expected,run_direct,check_status",
    [
        pytest.param(
            True, ["ccjin", "run", "zone-tool-tests-integration", "zone-tests-integration"],
            0, None, 0, True, False, id="landing-exit-0",
        ),
        pytest.param(
            True, ["ccjin", "run", "zone-tool-tests-integration", "zone-tests-integration"],
            1, None, 1, True, False, id="landing-exit-1",
        ),
        pytest.param(
            True, ["ccjin", "run", "zone-tool-tests-integration", "zone-tests-integration"],
            4, None, 2, True, False, id="landing-exit-4",
        ),
        pytest.param(
            True, ["env", "CODETEAM_TEST_GROUP=integration", "/opt/bin/ccjin", "run", "zone-tests"],
            0, None, 0, True, False, id="landing-env-prefix",
        ),
        pytest.param(
            True, ["sh", "-c", "ccjin run zone-tests"],
            0, None, 0, False, True, id="landing-shell-falls-through",
        ),
        pytest.param(
            False, ["ccjin", "run", "zone-tests"],
            0, None, 0, False, True, id="non-landing-falls-through",
        ),
        pytest.param(
            True, ["ccjin", "run", "zone-tests"],
            0, "-k x", 2, False, False, id="landing-narrowed",
        ),
        pytest.param(
            True, ["CODETEAM_TEST_GROUP=integration", "ccjin", "run", "zone-tests"],
            0, None, 0, ["env"], False, id="landing-assignment-prefix-runs-through-env",
        ),
        pytest.param(
            True, ["/opt/x=y/ccjin", "run", "zone-tests"],
            0, None, 0, True, False, id="landing-equals-in-ccjin-path-runs-unchanged",
        ),
        pytest.param(
            True, ["pytest", "-q"],
            0, None, 0, False, True, id="landing-non-ccjin-falls-through",
        ),
    ],
)
def test_ccjin_zone_test_landing(zone_ports,
    landing, cmd, rc, narrow, expected, run_direct, check_status, tmp_path, monkeypatch,
):
    zone_ports.files.ensure_folder(tmp_path / "pkg" / "tests")
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[[lanes]]\nname = "pkg-lane"\npath = "pkg"\nowns = ["pkg"]\n'
        'jin_checks = { unit = ["pkg-test"] }\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    zone_ports.env["CODETEAM_OWNS"] = "pkg"
    zone_ports.env["CODETEAM_TEST_GROUP"] = "unit"
    zone_ports.env.pop("CODETEAM_LANDING", None)
    if landing:
        zone_ports.env["CODETEAM_LANDING"] = "1"
    for name in ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS"):
        zone_ports.env.pop(name, None)
    if narrow is not None:
        zone_ports.env["PYTEST_ARGS"] = narrow

    calls = []
    processes = []
    check = {"id": "pkg-test", "kind": "test", "level": "unit", "verdict": "proven", "covers": ["pkg/"]}

    def call(root, words, **kwargs):
        calls.append((root, list(words)))
        return {"verb": words[0], "checks": [check], "problems": [], "exit": 0, "next": ""}

    def run(cwd, argv, **kwargs):
        processes.append((list(argv), cwd))
        return rc

    monkeypatch.setattr("dan.zone.ccjin_zone_run.ccjin_run_log", call)
    monkeypatch.setattr(zone_ports.jin, "execute", run)
    result = ccjin_zone_test(tmp_path, "pkg", cmd, ports=zone_ports)

    assert result == expected
    assert processes == ([([*(run_direct if isinstance(run_direct, list) else []), *cmd], tmp_path)]
                         if run_direct else [])
    if check_status:
        assert calls[0] == (tmp_path, ["status", "--level", "unit", "pkg-test"])
    else:
        assert calls == []
