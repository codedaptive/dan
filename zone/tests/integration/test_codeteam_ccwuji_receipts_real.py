"""Squash and rework receipt conflicts against an isolated ccwuji repository."""

import contextlib
import json

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("scenario", ["squash", "rework", "other-file"])
def test_receipt_conflicts(ccwuji_sandbox, tmp_path, scenario):
    config, git, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    receipt = "validation/jin/t/{}.json"
    bodies = {name: json.dumps({"check": "t", "run": name, "lines": [f"line {i}" for i in range(30)]},
                               indent=1) + "\n" for name in ("X", "A", "B")}
    base = repo / receipt.format("X")
    base.parent.mkdir(parents=True)
    base.write_text(bodies["X"])
    git(repo, "git", "add", "validation")
    git(repo, "git", "commit", "-m", "base receipt")
    for branch in ("integration", "zone/a", "zone/b"):
        git(repo, "git", "branch", "-f", branch, "main")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    folders = {f"zone/{zone}": tmp_path / f"zone-{zone}" for zone in ("a", "b")}
    for zone in ("a", "b"):
        ccwuji(repo, "folder", "zone", zone, str(folders[f"zone/{zone}"]), "--actor", "test")

    for zone, name in (("b", "B"), ("a", "A")):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r{zone}", str(request), "--paths", zone, "--actor", "test")
        ccwuji(repo, "folder", "widen", str(request), "validation", "--actor", "test")
        (request / f"{zone}/file").write_text(f"{zone} work\n")
        (request / receipt.format("X")).unlink()
        (request / receipt.format(name)).write_text(bodies[name])
        paths = [receipt.format("X"), receipt.format(name)]
        if scenario == "other-file" and zone == "b":
            ccwuji(repo, "folder", "widen", str(request), "a", "--actor", "test")
            (request / "a/file").write_text("b edits a\n")
            paths.append("a/file")
        ccwuji(request, "save", f"{zone} work", *(part for path in paths for part in ("--path", path)))
        ccwuji(request, "join")
        if zone == "b" and scenario in ("rework", "other-file"):
            old_squash = ccwuji(repo, "squash", "b", "--message=review b", "--actor", "test")
    a_squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", a_squash["commit"], "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    moved = layer.move_zones(repo, "main", folders, config=config, approved={}, published="zone/a")
    assert moved["zone/b"].status == "conflicted"
    before = git(repo, "git", "rev-parse", "zone/b")
    if scenario == "other-file":
        squash_before = git(repo, "git", "rev-parse", "refs/wuji/squash/b")
        with pytest.raises(layer.JjError, match="a/file"):
            layer.squash(repo, folders["zone/b"], "main", "zone/b", "review b", config=config)
        assert git(repo, "git", "rev-parse", "zone/b") == before
        assert git(repo, "git", "rev-parse", "refs/wuji/squash/b") == squash_before
        return
    if scenario == "rework":
        result = layer.rework(repo, folders["zone/b"], "main", "zone/b", config=config,
                              lock=lambda path: contextlib.nullcontext())
        assert result.change_id == old_squash["change_id"]
    else:
        result = layer.squash(repo, folders["zone/b"], "main", "zone/b", "review b", config=config)
    assert result.conflicted is False
    assert git(repo, "git", "show", f"{result.commit_id}:validation/jin/t/A.json") == bodies["A"].strip()
    assert git(repo, "git", "ls-tree", "--name-only", result.commit_id, "validation/jin/t/B.json") == ""
    assert git(repo, "git", "show", f"{result.commit_id}:b/file") == "b work"
    after = git(repo, "git", "rev-parse", "zone/b")
    assert after != before
    changed = git(repo, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", f"{after}^", after).splitlines()
    assert changed and all(path.startswith("validation/jin/") for path in changed)
