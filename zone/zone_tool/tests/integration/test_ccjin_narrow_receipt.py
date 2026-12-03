import sys
from pathlib import Path

from zone_tool.tests.conftest import ROOT


def test_narrowed_command_receipt_does_not_answer_full_run(jin_team):
    repo, env, tool, git, jin = jin_team
    (repo / "pkg/tests/test_mod.py").write_text(
        "def test_one():\n    assert True\n\ndef test_two():\n    assert True\n"
    )
    Path(env["CODETEAM_MANIFEST"]).write_text('[land]\nroot_files = ["jin.toml"]\n')
    git("add", ".")
    git("commit", "-qm", "two tests")
    env.update(ZONE_PYTHON=sys.executable, PYTEST_ARGS="-k test_one")
    env.pop("SWIFT_TEST_ARGS", None)
    env.pop("CARGO_TEST_ARGS", None)
    args = ("test", "--key", "one pkg", "--scope", "pkg", "--",
            sys.executable, str(ROOT / "bin/zone-tool"), "test-one", "pkg")

    first = tool(*args)
    assert first.returncode == 0, first.stdout + first.stderr
    first_line = next(line for line in first.stdout.splitlines() if "  command  proven  ran " in line)
    first_log = jin("show", first_line.split("receipt ", 1)[1], "--log")
    assert first_log.returncode == 0, first_log.stdout + first_log.stderr
    assert "1 passed" in first_log.stdout
    assert "1 deselected" in first_log.stdout

    env.pop("PYTEST_ARGS")
    second = tool(*args)
    assert second.returncode == 0, second.stdout + second.stderr
    second_line = next(line for line in second.stdout.splitlines() if "  command  proven  " in line)
    assert "  ran " in second_line, second.stdout
    assert "answered from receipt" not in second_line
    second_log = jin("show", second_line.split("receipt ", 1)[1], "--log")
    assert second_log.returncode == 0, second_log.stdout + second_log.stderr
    assert "2 passed" in second_log.stdout
