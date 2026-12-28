# codechi:test zit
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from dan.landing.documents.docs_land import _request_subjects
from dan.landing.moves.advance import move_zones_onto
from dan.model.errors import JjError
from dan.model.history import ZoneMove
from dan.model.process import Result


@pytest.mark.parametrize("scenario", ["replayed", "unchanged", "mixed", "paused", "status-refused", "move-refused",
                                      "conflicted", "off-zone"])
def test_move_zones_follows_request_boundaries(landing_case, scenario, capsys):
    ports, team = landing_case
    git = ports.git_history
    repo = str(team.repo)
    tree = str(team.root / "wo" / "app" / "w")
    git.init(repo)
    z0 = git.commit(repo, "zone zero", allow_empty=True)
    git.create_branch(repo, "zone/app", z0)
    ports.files.ensure_folder(tree)
    git.add_worktree(repo, tree, z0, detached=True)
    git.commit(tree, "docs: follow squash x (request y)", allow_empty=True)
    git.commit(repo, "other request A", allow_empty=True)
    git.commit(repo, "other request B", allow_empty=True)
    z1 = git.commit(repo, "zone one", allow_empty=True)
    own = git.commit_tree(repo, git.write_tree(repo), (z1,), "docs: follow squash x (request y)")
    if scenario == "mixed":
        own = git.commit_tree(repo, git.write_tree(repo), (own,), "fix: not a doc")
    record = {"wo": "w", "zone": "app", "workspace": "w", "tree": tree, "base": z0, "zone_boundary": z0}
    team.save_wo(record)
    queue = team.dir / "docs-queue.jsonl"
    ports.files.write_text(queue, '{"id": 1, "squash": "earlier"}\n')

    def status(args, cwd, *, actor=None):
        assert args == ["status"] and str(cwd) == tree and actor is None
        if scenario == "status-refused":
            raise JjError("status refused")
        return {"outcome": "paused" if scenario == "paused" else "ok",
                "base": own if scenario == "off-zone" else z1}

    def move(repo_arg, base, folders, **kwargs):
        assert repo_arg == team.repo and "zone/app" in folders
        if scenario == "move-refused":
            raise JjError("move refused")
        git.update_ref(repo, "refs/heads/zone/app", z1)
        if scenario not in ("unchanged", "conflicted"):
            git.checkout(tree, own, detached=True)
        return {"zone/app": ZoneMove("conflicted" if scenario == "conflicted" else "moved", {}, None, None, None)}

    def history_git(args, cwd):
        if args[0] == "rev-list":
            return SimpleNamespace(stdout="")
        assert args[:3] == ["log", "--no-merges", "--format=%s"]
        commits = git.log(repo, (args[3],), exclude=tuple(args[5:]), merges=False)
        return SimpleNamespace(stdout="\n".join(c.message.splitlines()[0] for c in commits))

    ports.history.JjError = JjError
    ports.history.git = git
    ports.history.codeteam_ccwuji = status
    ports.history.squash_out = lambda *args: None
    ports.history.move_zones = move
    ports.history_git = history_git
    def git_command(call):
        if call.argv[1:3] == ("merge-base", "--is-ancestor"):
            return 0, Result(int(not git.is_ancestor(call.cwd, call.argv[3], call.argv[4])))
        return 0, Result(0, b"zone branch\n")

    ports.proc.programs["git"] = git_command
    with pytest.raises(JjError) if scenario == "move-refused" else nullcontext():
        move_zones_onto(ports, team, z1, ["app"], published="app")
    assert ports.files.read_text(queue) == '{"id": 1, "squash": "earlier"}\n'
    if scenario in ("paused", "status-refused"):
        errors = capsys.readouterr().err.splitlines()
        assert len(errors) == 1 and tree in errors[0] and "base not recorded" in errors[0]
    if scenario in ("replayed", "mixed"):
        assert team.wo("w") == dict(record, zone_boundary=z1)
        expected = (["fix: not a doc", "docs: follow squash x (request y)"] if scenario == "mixed"
                    else ["docs: follow squash x (request y)"])
        assert _request_subjects(ports, team.repo, [team.wo("w")["zone_boundary"]], own) == expected
    else:
        assert team.wo("w") == record
