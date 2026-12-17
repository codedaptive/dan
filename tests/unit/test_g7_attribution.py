# codechi:test zit
"""G7 comparisons in an in-memory integration checkout."""

import pytest

from dan.landing.checks import comparison, off_path
from dan.landing.land_files import INTEGRATION_FOLDER
from dan.landing.landing import attribution

TRACKED = "validation/jin/training-support-integration/498ac2192bd5ba01.json"
FAILURE = {"step": "integration", "check": "data-sweep-integration", "tests": []}


@pytest.fixture
def integration(landing_case):
    ports, team = landing_case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files.update({TRACKED: b"base", ".jin/state": b"base", "src/code": b"source"})
    git.stage(repo)
    base = git.commit(repo, "base")
    folder = team.root / INTEGRATION_FOLDER
    git.add_worktree(repo, str(folder), base, branch=team.integration)
    return ports, team, folder, base


def _back_out(ports, team, landed, where):
    git = ports.git_history
    assert not git.status(str(where))
    git.reset(str(where), landed["base"])


def test_empty_remainder_is_backed_out_without_a_trial(integration, monkeypatch):
    ports, team, folder, base = integration
    git, repo = ports.git_history, str(folder)
    a, b = [{"change_id": key, "zone": key.lower()} for key in "AB"]

    def land(p, t, ids, *, zones):
        assert ids == ["B"]
        return folder, {"base": base, "position": base}

    monkeypatch.setattr(comparison.landing_assemble, "land_batch", land)
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", _back_out)
    runs = comparison._one_out(ports, team, {"batch": [a, b]}, folder, "land-verdict", [FAILURE], [[a]])
    assert runs == ["without A: nothing landed"]
    assert git.resolve(repo) == base


def test_removed_names_count_in_all_tracked_files(integration):
    ports, team, folder, _ = integration
    git, repo = ports.git_history, str(folder)
    git.remove_files(repo, (TRACKED, ".jin/state", "src/code"))
    rec = {"change_id": "A", "commit": git.commit(repo, "delete")}
    assert attribution.removed_name_members(ports, team, rec, "base") == ["A"]
    assert attribution.removed_name_members(ports, team, rec, "source") == ["A"]


@pytest.mark.parametrize("path", [TRACKED, ".jin/state", "src/code"])
def test_reland_compares_work_only(integration, path):
    ports, team, folder, base = integration
    git, repo = ports.git_history, str(folder)
    git.working(repo).files[path] = b"changed"
    git.stage(repo)
    tip = git.commit(repo, "reland")
    before = {"change_id": "A", "position": base}
    after = dict(before, position=tip)
    assert not off_path._same_landing(ports, team, [before], [after])
    assert off_path._same_landing(ports, team, [before], [before])
    assert not off_path._same_landing(ports, team, [before], [dict(after, change_id="B")])
