# codechi:test zut
import errno
import json
from contextlib import nullcontext
from pathlib import Path

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.checks.detached_tree import detached_tree
from dan.landing.checks.proof_folder_parent import proof_folder_parent
from dan.landing.checks.sweep_proof_trees import sweep_proof_trees
from dan.model.errors import FileError
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize(
    "scenario,failures,expected_attempts",
    [
        ("maintenance-disabled", 0, 1),
        ("enotempty-once", 1, 2),
        ("other-error", 1, 1),
        ("enotempty-always", 3, 3),
    ],
    ids=["maintenance-disabled", "enotempty-once", "other-error", "enotempty-always"],
)
def test_detached_tree(monkeypatch, scenario, failures, expected_attempts):
    ports = folder_case()
    ports.files.ensure_folder("/tmp")
    team = RequestTeam(ports)
    ports.git_history.init(str(team.repo))
    commit = ports.git_history.commit(str(team.repo), "base", allow_empty=True)
    discard = ports.files.discard_folder
    attempts = []
    error = (OSError(errno.EACCES, "denied") if scenario == "other-error"
             else FileError(errno.ENOTEMPTY, "not empty"))

    def discard_with_error(folder):
        attempts.append(folder)
        if len(attempts) <= failures:
            raise error
        discard(folder)

    monkeypatch.setattr(ports.files, "discard_folder", discard_with_error)
    started = ports.clock.now()
    expected = pytest.raises(type(error)) if scenario in ("other-error", "enotempty-always") else nullcontext()
    with expected as caught:
        with detached_tree(ports, team, commit, prefix="dan-proof-") as tree:
            scratch = tree.parent
            if scenario == "maintenance-disabled":
                assert {key: ports.git_history.config(str(tree), key) for key in (
                    "maintenance.auto", "maintenance.autoDetach", "gc.auto", "gc.autoDetach"
                )} == {
                    "maintenance.auto": "false", "maintenance.autoDetach": "false",
                    "gc.auto": "0", "gc.autoDetach": "false",
                }
    if caught is not None:
        assert caught.value is error
    assert len(attempts) == expected_attempts
    if scenario == "enotempty-once":
        assert not ports.files.exists(scratch)
        assert ports.clock.now() > started


def test_sweep_proof_trees(monkeypatch, capsys):
    ports = folder_case()
    scratch = Path(proof_folder_parent(ports)) / "dan-proof-abandoned"
    ports.files.ensure_folder(scratch / "tree")
    ports.files.write_text(scratch / "owner.json", json.dumps({"pid": 1234, "birth": None}))
    remove = ports.files.remove_tree
    attempts = []

    def remove_with_error(folder):
        attempts.append(folder)
        if len(attempts) == 1:
            raise FileError(errno.ENOTEMPTY, "not empty")
        remove(folder)

    monkeypatch.setattr(ports.files, "remove_tree", remove_with_error)
    sweep_proof_trees(ports)
    assert not ports.files.exists(scratch)
    assert len(attempts) == 2
    captured = capsys.readouterr()
    assert "Proof folder sweep failed" not in captured.out + captured.err
