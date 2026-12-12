import subprocess

import pytest

from zone_tool.ccjin_zone_run import ccjin_zone_test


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
def test_ccjin_zone_test_landing(
    landing, cmd, rc, narrow, expected, run_direct, check_status, tmp_path, monkeypatch,
):
    (tmp_path / "pkg" / "tests").mkdir(parents=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        '[[lanes]]\nname = "pkg-lane"\npath = "pkg"\nowns = ["pkg"]\n'
        'jin_checks = { unit = ["pkg-test"] }\n', encoding="utf-8"
    )
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("CODETEAM_OWNS", "pkg")
    monkeypatch.setenv("CODETEAM_TEST_GROUP", "unit")
    monkeypatch.delenv("CODETEAM_LANDING", raising=False)
    if landing:
        monkeypatch.setenv("CODETEAM_LANDING", "1")
    for name in ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS"):
        monkeypatch.delenv(name, raising=False)
    if narrow is not None:
        monkeypatch.setenv("PYTEST_ARGS", narrow)

    calls = []
    processes = []
    check = {"id": "pkg-test", "kind": "test", "level": "unit", "verdict": "proven", "covers": ["pkg/"]}

    def call(root, words):
        calls.append((root, list(words)))
        return {"verb": words[0], "checks": [check], "problems": [], "exit": 0, "next": ""}

    def run(argv, cwd=None, **kwargs):
        processes.append((list(argv), cwd))
        return subprocess.CompletedProcess(argv, rc)

    monkeypatch.setattr("zone_tool.ccjin_zone_run.ccjin_run_log", call)
    monkeypatch.setattr(subprocess, "run", run)
    result = ccjin_zone_test(tmp_path, "pkg", cmd)

    assert result == expected
    assert processes == ([([*(run_direct if isinstance(run_direct, list) else []), *cmd], tmp_path)]
                         if run_direct else [])
    if check_status:
        assert calls[0] == (tmp_path, ["status", "--level", "unit", "pkg-test"])
    else:
        assert calls == []
