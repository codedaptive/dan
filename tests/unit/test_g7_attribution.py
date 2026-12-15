"""G7 comparisons in an in-memory integration checkout."""

import pytest

from dan.fakes.ccjin import Check, FakeReceiptJin
from dan.landing.checks import comparison, covers, off_path, receipts
from dan.landing.land_files import INTEGRATION_FOLDER
from dan.landing.landing import attribution, membership

TRACKED = "validation/jin/training-support-integration/498ac2192bd5ba01.json"
NEW = "validation/jin/training-support-integration/dbdf9f3b0f91fc4a.json"
SWEEP = "validation/jin/data-sweep-integration/8c36fcd5f891141a.json"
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


def test_restore_only_tracked_receipts_and_never_jin_state(integration):
    ports, _, folder, _ = integration
    git, repo = ports.git_history, str(folder)
    tree = git.working(repo)
    del tree.files[TRACKED]
    tree.files.update({"src/code": b"staged", NEW: b"staged", ".jin/state": b"changed"})
    git.stage(repo)
    tree.files.update({"src/code": b"edited", SWEEP: b"output", ".jin/tmp": b"new"})
    outside = {"pkg/.jin/state": b"local", "pkg/validation/jin/file": b"other", "validation/jinx": b"keep"}
    tree.files.update(outside)
    receipts.restore_receipts(git, folder)
    # validation/jin/ goes back to the commit; .jin/ (Jin 1's own state) and everything else are left as they were.
    assert tree.index == {TRACKED: b"base", ".jin/state": b"changed", "src/code": b"staged"}
    assert tree.files == {**tree.index, **outside, "src/code": b"edited", ".jin/tmp": b"new"}


@pytest.mark.parametrize("interrupted", [False, True])
def test_trial_restores_its_own_tip_even_on_interruption(integration, monkeypatch, interrupted):
    ports, team, folder, _ = integration
    git, repo = ports.git_history, str(folder)
    tree = git.working(repo)
    tree.files[TRACKED] = b"this squash"
    git.stage(repo)
    git.commit(repo, "trial")
    committed = tree.files.copy()
    del tree.files[TRACKED]
    tree.files[NEW] = b"previous run"

    def run(p, t, where, rec, entries):
        assert where == folder and tree.files == tree.index == committed
        del tree.files[TRACKED]
        tree.files[SWEEP] = b"this run"
        if interrupted:
            raise KeyboardInterrupt
        return entries

    monkeypatch.setattr(comparison.checks_failures, "rerun_g7_steps", run)
    if interrupted:
        with pytest.raises(KeyboardInterrupt):
            comparison._rerun(ports, team, folder, {}, [FAILURE])
    else:
        assert comparison._rerun(ports, team, folder, {}, [FAILURE]) == [FAILURE]
    assert tree.files == tree.index == committed


def test_base_run_cleans_before_the_batch_is_reassembled(integration, monkeypatch):
    ports, team, folder, base = integration
    git, repo = ports.git_history, str(folder)
    files = git.working(repo).files
    files[TRACKED] = b"landed"
    git.stage(repo)
    git.commit(repo, "batch")

    def back_out(p, t, rec, where):
        git.reset(repo, rec["base"])
        files[NEW] = b"left over"

    def run(p, t, where, rec, entries):
        assert files[TRACKED] == b"base" and not git.status(repo)
        del files[TRACKED]
        files[SWEEP] = b"new"
        return [entry for entry in entries if "src/broken" in files]

    monkeypatch.setattr(comparison.publication_reset, "reset_landing", back_out)
    monkeypatch.setattr(comparison.checks_failures, "rerun_g7_steps", run)
    rec = {"base": base, "g7_failures": [FAILURE]}
    assert comparison.base_run(ports, team, rec, folder) == ([FAILURE], True)
    assert files[TRACKED] == b"base" and not git.status(repo)


def _back_out(ports, team, landed, where):
    git = ports.git_history
    assert not git.status(str(where))
    git.reset(str(where), landed["base"])


def test_one_out_reports_every_squash_after_jin_writes(integration, monkeypatch):
    ports, team, folder, base = integration
    git, repo = ports.git_history, str(folder)
    files = git.working(repo).files
    members = [{"change_id": key, "zone": key.lower()} for key in "ABCD"]
    failures = [dict(FAILURE, tests=[key]) for key in "ABCD"]
    tried = []

    def land(p, t, ids, *, zones):
        if git.status(repo):
            return None, None
        files.update({f"src/{key}": b"work" for key in ids})
        git.stage(repo)
        return folder, {"base": base, "position": git.commit(repo, " ".join(ids))}

    def run(p, t, where, rec, entries):
        tried.append("".join(key for key in "ABCD" if f"src/{key}" in files))
        del files[TRACKED]
        files[SWEEP] = files[NEW] = b"generated"
        return [entry for entry in entries if "src/" + entry["tests"][0] in files]

    monkeypatch.setattr(comparison.landing_assemble, "land_batch", land)
    monkeypatch.setattr(comparison.checks_failures, "rerun_g7_steps", run)
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", _back_out)
    files[SWEEP] = b"left by G7"
    runs = comparison._one_out(
        ports, team, {"batch": members}, folder, "land-verdict", failures, [[m] for m in members], set("ABCD")
    )
    assert tried == ["BCD", "ACD", "ABD", "ABC"]
    assert runs == [f"without {key}: {'; '.join(rest)} still fail" for key, rest in zip("ABCD", tried)]
    assert not git.status(repo)


def test_receipt_only_remainder_is_backed_out_without_a_trial(integration, monkeypatch):
    ports, team, folder, base = integration
    git, repo = ports.git_history, str(folder)
    a, b = [{"change_id": key, "zone": key.lower()} for key in "AB"]

    def land(p, t, ids, *, zones):
        assert ids == ["B"]
        git.working(repo).files[NEW] = b"receipt"
        git.stage(repo)
        return folder, {"base": base, "position": git.commit(repo, "only a receipt")}

    monkeypatch.setattr(comparison.landing_assemble, "land_batch", land)
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", _back_out)
    runs = comparison._one_out(ports, team, {"batch": [a, b]}, folder, "land-verdict", [FAILURE], [[a]], {"A"})
    assert runs == ["without A: nothing landed"]
    assert git.resolve(repo) == base


@pytest.mark.parametrize("check", [None, "integration"])
def test_receipts_never_put_a_squash_in_cover(integration, check):
    ports, team, folder, _ = integration
    git, repo = ports.git_history, str(folder)
    ports.landing_members = membership.landing_members
    ports.here = team.root / "bin"
    ports.files.ensure_folder(team.dir / "tmp")
    ports.find_tool = lambda name: (name, None)
    ports.receipts = FakeReceiptJin(ports.clock, {"integration": Check((), bool, level="integration")})
    tree = git.working(repo)
    del tree.files[TRACKED]
    tree.files[".jin/state"] = b"output"
    git.stage(repo)
    output = git.commit(repo, "receipts only")
    tree.files["pkg/.jin/state"] = b"source"
    git.stage(repo)
    work = git.commit(repo, "nested change")
    rec = {"batch": [{"change_id": "A", "commit": output}, {"change_id": "B", "commit": work}]}
    assert covers.cover_members(ports, team, folder, rec, [check]) == ["B"]


def test_removed_name_in_a_receipt_is_not_a_source_removal(integration):
    ports, team, folder, _ = integration
    git, repo = ports.git_history, str(folder)
    git.remove_files(repo, (TRACKED, ".jin/state", "src/code"))
    rec = {"change_id": "A", "commit": git.commit(repo, "delete")}
    assert attribution.removed_name_members(ports, team, rec, "base") == []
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
    assert off_path._same_landing(ports, team, [before], [after]) == (path != "src/code")
    assert not off_path._same_landing(ports, team, [before], [dict(after, change_id="B")])
