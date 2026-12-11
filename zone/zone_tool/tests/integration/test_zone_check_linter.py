"""make zone-check and zone-test-one through zone.mk with a manifest linter (ZONE_CHECK_CMD) or the repo's make check."""
import pytest


@pytest.mark.parametrize("directory,steps", [
    pytest.param("dirty", [("linter", False)], id="dirty-fails"),
    pytest.param("clean", [("linter", True)], id="clean-passes"),
    pytest.param("later", [("true", True), ("linter", False)], id="changed-command-rechecks-unchanged-tree"),
    pytest.param("dirty", [(None, True)], id="no-linter-uses-make-check"),
])
def test_zone_check(lint_make, directory, steps):
    make, linter = lint_make
    for command, ok in steps:
        result = make("zone-check", directory, linter if command == "linter" else command)
        assert (result.returncode == 0) == ok, result.stdout + result.stderr
        assert f"zone-check: {'clean' if ok else 'FAILS'}" in result.stdout
        assert (f"--> {directory}/x.rs:1:1" in result.stdout) != ok
    if command is None:
        assert "make check dir=dirty" in result.stdout.splitlines()
        assert "zone-check: clean (make --no-print-directory check)" in result.stdout.splitlines()


def test_zone_test_one_refuses_linter_finding(lint_make, tmp_path):
    make, linter = lint_make
    result = make("zone-test-one", "dirty", linter)
    assert "Error 5" in result.stderr, result.stdout + result.stderr
    assert "REFUSED" in result.stdout
    assert "--> dirty/x.rs:1:1" in result.stdout
    assert "make zone-check DIR=dirty" in result.stdout  # the command that clears the refusal
    assert not (tmp_path / "queue").exists()
