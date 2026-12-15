"""Command checks for the history commit reader."""
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def commit_of_case(tmp_path):
    """Return build(revision, code, output) -> (root, calls, run, verify) for one commit_of case in root = tmp_path.
    run(argv, **kwargs) records argv in calls and answers git's `verify` argv (rev-parse --verify -q
    <revision>^{commit}) with (code, output, empty stderr); any other process fails the test."""

    def build(revision, code, output):
        calls = []
        verify = ["rev-parse", "--verify", "-q", f"{revision}^{{commit}}"]

        def run(argv, **kwargs):
            calls.append(list(argv))
            if Path(argv[0]).name == "git" and argv[1:] == verify:
                return SimpleNamespace(returncode=code, stdout=output, stderr="")
            pytest.fail(f"unexpected process: {argv}")

        return tmp_path, calls, run, verify

    return build
