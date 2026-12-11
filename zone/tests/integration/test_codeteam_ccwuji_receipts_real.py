"""Squash and rework receipt conflicts against an isolated ccwuji repository."""

import contextlib
import json

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("scenario", ["squash", "rework", "other-file"])
def test_receipt_conflicts(ccwuji_sandbox, tmp_path, scenario):
    _, git, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    version = tuple(map(int, ccwuji(repo, "--version")["version"].split(".")))
    paused = version >= (0, 9, 4)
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
    moved = layer.move_zones(repo, "main", folders, approved={}, published="zone/a")
    assert moved["zone/b"].status == "conflicted"
    before = git(repo, "git", "rev-parse", "zone/b")
    if scenario == "other-file":
        squash_before = git(repo, "git", "rev-parse", "refs/wuji/squash/b")
        with pytest.raises(layer.JjError, match="a/file"):
            layer.squash(repo, folders["zone/b"], "main", "zone/b", "review b")
        assert git(repo, "git", "rev-parse", "zone/b") == before
        assert git(repo, "git", "rev-parse", "refs/wuji/squash/b") == squash_before
        return
    try:
        if scenario == "rework":
            result = layer.rework(repo, folders["zone/b"], "main", "zone/b",
                                  lock=lambda path: contextlib.nullcontext())
        else:
            result = layer.squash(repo, folders["zone/b"], "main", "zone/b", "review b")
    except layer.JjError as error:
        result = error
    assert isinstance(result, layer.Squash), str(result)
    if scenario == "rework":
        assert result.change_id == old_squash["change_id"]
    assert result.conflicted is False
    assert git(repo, "git", "show", f"{result.commit_id}:validation/jin/t/A.json") == bodies["A"].strip()
    assert git(repo, "git", "ls-tree", "--name-only", result.commit_id, "validation/jin/t/B.json") == ""
    assert git(repo, "git", "show", f"{result.commit_id}:b/file") == "b work"
    after = git(repo, "git", "rev-parse", "zone/b")
    assert after != before
    if paused:
        assert git(repo, "git", "merge-base", "--is-ancestor", "main", "zone/b") == ""
    else:
        changed = git(repo, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", f"{after}^", after).splitlines()
        assert changed and all(path.startswith("validation/jin/") for path in changed)


@pytest.mark.parametrize("scenario", ["origin-only-dir", "dirty-zone-folder"])
def test_rework_receipt_settle_after_publish(ccwuji_sandbox, tmp_path, scenario):
    _, git, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    version = tuple(map(int, ccwuji(repo, "--version")["version"].split(".")))
    paused = version >= (0, 9, 4)
    if paused and scenario == "dirty-zone-folder":
        pytest.skip("ccwuji 0.9.4 pauses zone b in its folder, so the later join into zone b refuses before any refresh")
    root = "validation/jin/"
    unit = root + "tests-unit/"
    def body(name):
        return json.dumps({"check": "t", "run": name,
                           "lines": [f"line {i} of the shared receipt" for i in range(40)]}, indent=1) + "\n"
    (repo / ".gitattributes").write_text("validation/jin/** -diff\n")
    (repo / unit).mkdir(parents=True)
    for name in ("R1", "R2"):
        (repo / unit / f"{name}.json").write_text(body(name))
    git(repo, "git", "add", ".gitattributes", "validation")
    git(repo, "git", "commit", "-m", "base receipts")
    for branch in ("integration", "zone/a", "zone/b"):
        git(repo, "git", "branch", "-f", branch, "main")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--root-file", "validation",
           "--root-file", ".gitattributes", "--actor", "test")
    folders = {f"zone/{z}": tmp_path / f"zone-{z}" for z in ("a", "b")}
    for z in ("a", "b"):
        ccwuji(repo, "folder", "zone", z, str(folders[f"zone/{z}"]), "--actor", "test")
    z2 = body("R2").replace("line 1", "LINE 1").replace("line 2", "LINE 2") + "b's zone-tests run\n"
    for z in ("b", "a"):
        request = tmp_path / f"request-{z}"
        ccwuji(repo, "folder", "request", z, f"r{z}", str(request), "--paths", z, "--actor", "test")
        (request / z / "file").write_text(f"{z} work\n")
        paths = [f"{z}/file"]
        renames = [(unit + "R1.json", unit + ("Z1.json" if z == "b" else "O1.json"),
                    body("R1") + ("b's run\n" if z == "b" else "a's run\n")),
                   (unit + "R2.json", root + ("zone-tests/Z2.json" if z == "b" else "zone-tests-validation/O2.json"),
                    z2 if z == "b" else body("R2") + "a's validation run\n")]
        for old, new, content in renames:
            (request / old).unlink()
            (request / new).parent.mkdir(parents=True, exist_ok=True)
            (request / new).write_text(content)
            paths.extend((old, new))
        if z == "a":
            (request / root / "zone-tests").mkdir(parents=True, exist_ok=True)
            (request / root / "zone-tests/Z2.json").write_text(z2)
            paths.append(root + "zone-tests/Z2.json")
        ccwuji(request, "save", f"{z} work", *(arg for path in paths for arg in ("--path", path)))
        ccwuji(request, "join")
        if z == "b":
            old_squash = ccwuji(repo, "squash", "b", "--message=review b", "--actor", "test")
    a_squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", a_squash["commit"], "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    moved = layer.move_zones(repo, "main", folders, approved={}, published="zone/a")
    assert moved["zone/b"].status == "conflicted"
    dirty = folders["zone/b"] / unit / "Z1.json"
    if scenario == "dirty-zone-folder":
        request = tmp_path / "request-b-later"
        ccwuji(repo, "folder", "request", "b", "rb-later", str(request), "--paths", "b", "--actor", "test")
        (request / unit / "Z1.json").write_text(body("R1") + "b's run\njoined receipt\n")
        ccwuji(request, "save", "later receipt", "--path", unit + "Z1.json")
        dirty.write_bytes(b"rewritten receipt\n")
        ccwuji(request, "join")
    zone_before = git(repo, "git", "rev-parse", "zone/b")
    squash_before = git(repo, "git", "rev-parse", "refs/wuji/squash/b")
    if scenario == "dirty-zone-folder":
        assert dirty.read_bytes() == b"rewritten receipt\n"
        assert git(repo, "git", "show", f"zone/b:{unit}Z1.json") == (body("R1") + "b's run\njoined receipt\n").strip()
        with pytest.raises(layer.JjError) as caught:
            layer.rework(repo, folders["zone/b"], "main", "zone/b")
        assert "refresh failed:" in str(caught.value)
        assert "local changes are in the way" in str(caught.value)
        assert caught.value.answer["outcome"] == "conflict"
        assert git(repo, "git", "rev-parse", "zone/b") == zone_before
        assert git(repo, "git", "rev-parse", "refs/wuji/squash/b") == squash_before
        assert dirty.read_bytes() == b"rewritten receipt\n"
        return
    try:
        result = layer.rework(repo, folders["zone/b"], "main", "zone/b")
    except layer.JjError as error:
        result = error
    assert isinstance(result, layer.Squash), str(result)
    assert result.change_id == old_squash["change_id"] and result.conflicted is False
    assert git(repo, "git", "show", f"{result.commit_id}:{unit}O1.json") == (body("R1") + "a's run\n").strip()
    assert git(repo, "git", "show", f"{result.commit_id}:{root}zone-tests-validation/O2.json") == \
        (body("R2") + "a's validation run\n").strip()
    for name in ("Z1.json", "R1.json"):
        assert git(repo, "git", "ls-tree", "--name-only", result.commit_id, unit + name) == ""
    assert git(repo, "git", "show", f"{result.commit_id}:b/file") == "b work"
    after = git(repo, "git", "rev-parse", "zone/b")
    assert after != zone_before
    if paused:
        assert git(repo, "git", "merge-base", "--is-ancestor", "main", "zone/b") == ""
    else:
        changed = git(repo, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", f"{after}^", after).splitlines()
        assert changed and all(path.startswith("validation/jin/") for path in changed)
