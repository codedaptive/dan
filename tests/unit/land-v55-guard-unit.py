#!/opt/homebrew/bin/python3 -u
"""The v5.5 switch of the guarded-position contract: a v55 key turns it on only as boolean true (with no key,
`[land] enabled = true` turns it on), and with it off the guard reads no git and records nothing."""
import contextlib
import importlib
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_guard_unit")

BASE = "refs/heads/main"
FIRST = "1111111111111111111111111111111111111111"
SECOND = "2222222222222222222222222222222222222222"


@contextlib.contextmanager
def fixture(v55):
    with tempfile.TemporaryDirectory(prefix="land-v55-guard-unit-") as tmp:
        root = Path(tmp)
        manifest = root / "sample.toml"
        switch = "" if v55 is None else f"v55 = {v55}\n"
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                            f'[land]\norchestrator = "Skippy"\n{switch}')
        with patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(root / "build-queue")}):
            team = cl.Team(manifest)
            team.notify = Mock()
            yield team, FIRST, SECOND


def test_switch_requires_boolean_true_not_string_or_integer():
    failures = []
    for row, value in (("string", '"yes"'), ("integer", "1"), ("false", "false")):
        try:
            with fixture(value) as (team, first, second):
                assert team.v55 is False
                with patch.object(cl, "git", wraps=cl.git) as call_git:
                    cl.record_positions(team, {BASE: first}, "test")
                    assert cl.positions_hold(team) is False
                call_git.assert_not_called()
                assert not (team.dir / "v55-positions.json").exists()
            print(f"PASS {row}")
        except (Exception, SystemExit) as exc:
            failures.append(row)
            print(f"FAIL {row}: {type(exc).__name__}: {exc}")
    assert not failures, failures


@pytest.mark.parametrize(
    ("land", "expected"),
    [('[land]\nenabled = true\n', True),
     ('[land]\nenabled = true\nv55 = false\n', False),
     ('', False)],
    ids=["absent-key", "explicit-false", "no-land"],
)
def test_team_v55_reads_the_manifest(land, expected):
    with tempfile.TemporaryDirectory(prefix="land-v55-manifest-") as tmp:
        root = Path(tmp)
        manifest = root / "sample.toml"
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n{land}')
        with patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(root / "build-queue")}):
            assert cl.Team(manifest).v55 is expected


if __name__ == "__main__":
    args = [__file__, "-q"]
    if len(sys.argv) > 1:
        args.extend(["-k", " or ".join(sys.argv[1:])])
    sys.exit(pytest.main(args))
