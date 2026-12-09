import os

import pytest


pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")


@pytest.mark.parametrize(
    "tool_module,expected,check_checkout",
    [
        pytest.param("not-installed", "  INFO cctao 0.3.0 is behind v0.10.0", False, id="behind-cctao"),
        pytest.param("not-installed", "  PASS ccwuji 0.2.0 is current (v0.2.0)", False, id="current-ccwuji"),
        pytest.param("not-installed", "  INFO ccjin not installed (not on PATH nor in {local_bin})", False, id="not-installed-ccjin"),
        pytest.param("local-bin", "  PASS ccjin 0.1.0 is current (v0.1.0)", False, id="local-bin-ccjin"),
        pytest.param("no-home", "  INFO ccjin not installed (not on PATH nor in ~/.local/bin (not searched: no home known))", False, id="no-home-ccjin"),
        pytest.param("no-version", "  INFO ccjin installed unknown, newest v0.1.0", False, id="no-version-ccjin"),
        pytest.param("version-read", "  PASS ccjin 0.1.0 is current (v0.1.0)", False, id="version-read-ccjin"),
        pytest.param("not-installed", "  INFO ts 0.1.0, newest release unknown", False, id="no-release-tag-ts"),
        pytest.param("not-installed", "  PASS ccwuji 0.2.0 is current (v0.2.0)", True, id="manifest-from-checkout"),
        pytest.param("not-installed", "  INFO ccdup named by more than one manifest (dup-a.toml, dup-b.toml); not checked", False, id="duplicate-ccdup"),
    ],
    indirect=["tool_module"],
)
def test_tool_versions(tool_module, capsys, expected, check_checkout):
    module, decoy_repo, local_bin, marker = tool_module
    module.tool_versions()

    lines = capsys.readouterr().out.splitlines()
    assert module.bad == 0
    assert len(lines) == 8
    assert lines[0] == "== tools"
    assert lines[1] == "  INFO teams/badtools.toml: tools is not a list of tool names"
    assert lines[2].startswith("  INFO teams/broken.toml unreadable: ")
    assert [line.split(maxsplit=2)[1] for line in lines[3:]] == ["ccdup", "ccjin", "cctao", "ccwuji", "ts"]
    assert not marker.exists()
    assert lines.count(expected.format(local_bin=local_bin)) == 1
    if check_checkout:
        assert all("v9.9.9" not in line and str(decoy_repo) not in line for line in lines)
