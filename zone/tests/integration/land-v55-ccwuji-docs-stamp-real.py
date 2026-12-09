"""A deferred docs stamp in a real ccwuji landing."""
import importlib
import json
import os
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_docs_stamp", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


def landing(ccwuji_sandbox, tmp_path, after_fails, catch_up=False):
    """A ccwuji team whose main holds a published squash of zone a (governed document A_SPEC.md, Doc-Level minor) no
    stamp covers, and whose integration has since landed a squash of zone b, checked out in an integration folder.
    catch_up first publishes an earlier squash of zone a that sets A_SPEC.md's version by hand (a hand row)."""
    cfg, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    (repo / "a/A_SPEC.md").write_text("---\nversion: 1.0.0\n---\n# A\n")
    command(repo, "git", "add", "a/A_SPEC.md")
    command(repo, "git", "commit", "-m", "governed document")
    for branch in ("integration", "zone/a", "zone/b"):
        command(repo, "git", "branch", "-f", branch, "main")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    published = []
    if catch_up:
        request_hand = tmp_path / "request-hand"
        ccwuji(repo, "folder", "request", "a", "hand", str(request_hand), "--paths", "a", "--actor", "test")
        (request_hand / "a/A_SPEC.md").write_text("---\nversion: 1.4.0\n---\n# A\n")
        ccwuji(request_hand, "save", "hand-set version")
        ccwuji(request_hand, "join")
        hand = ccwuji(repo, "squash", "a", "--message=hand-set version", "--actor", "test")
        ccwuji(repo, "land", hand["commit"], "--actor", "test")
        ccwuji(repo, "publish", "--no-push", "--actor", "codeteam-land")
        published.append({"change_id": hand["change_id"], "zone": "a", "time": "2026-01-01T00:00:00Z",
                          "commit": command(repo, "git", "rev-parse", "main"), "landed": hand["commit"]})
        ccwuji(repo, "after-publish", "a", "--actor", "test")
    request_a = tmp_path / "request-a"
    ccwuji(repo, "folder", "request", "a", "r1", str(request_a), "--paths", "a", "--actor", "test")
    with (request_a / "a/A_SPEC.md").open("a") as doc:
        doc.write("change A\n")
    ccwuji(request_a, "save", "change A")
    ccwuji(request_a, "join")
    first = ccwuji(repo, "squash", "a", "--message=change A\n\nDoc-Level: minor", "--actor", "test")
    ccwuji(repo, "land", first["commit"], "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "codeteam-land")
    base = command(repo, "git", "rev-parse", "main")

    request_b = tmp_path / "request-b"
    ccwuji(repo, "folder", "request", "b", "r2", str(request_b), "--paths", "b", "--actor", "test")
    (request_b / "b/file").write_text("change B\n")
    ccwuji(request_b, "save", "change B")
    ccwuji(request_b, "join")
    second = ccwuji(repo, "squash", "b", "--message=change B", "--actor", "test")
    ccwuji(repo, "land", second["commit"], "--actor", "test")
    position = command(repo, "git", "rev-parse", "integration")
    folder = tmp_path / "integration"
    command(repo, "git", "worktree", "add", str(folder), "integration")

    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\n[[lanes]]\nname = "b"\npath = "b"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\n[land.docs]\nenabled = true\n'
                        + ('after = "exit 1"\n' if after_fails else ""))
    team = cl.Team(manifest, create=True)
    published.append({"change_id": first["change_id"], "zone": "a", "time": "2026-01-01T00:00:00Z",
                      "commit": base, "landed": first["commit"]})
    (team.dir / cl.PUBLISHED_FILE).write_text("".join(json.dumps(row) + "\n" for row in published))
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": position}, "test")
    rec = {"change_id": second["change_id"], "commit": second["commit"], "zone": "b", "position": position,
           "base": base, "changed": ["b/file"], "time": "2026-01-02T00:00:00Z"}
    return SimpleNamespace(cfg=cfg, command=command, ccwuji=ccwuji, repo=repo, folder=folder, team=team, rec=rec,
                           first=first, position=position, published=published)


def test_stamp_in_landing_catches_up_after_hand_version(ccwuji_sandbox, tmp_path):
    s = landing(ccwuji_sandbox, tmp_path, False, catch_up=True)
    covers = [row["change_id"] for row in s.published]

    result = cl.stamp_in_landing(s.team, s.rec, s.folder, s.cfg)

    assert result is not None and result.startswith("docs-stamp-")
    tip = s.command(s.repo, "git", "rev-parse", "integration")
    assert s.command(s.repo, "git", "rev-list", "--parents", "-n", "1", tip).split() == [tip, s.position]
    message = s.command(s.repo, "git", "show", "-s", "--format=%B", tip).splitlines()
    trailers = [line for line in message if line.startswith("Docs-Stamp-Covers: ")]
    assert len(trailers) == 1
    assert trailers[0].removeprefix("Docs-Stamp-Covers: ").split() == covers
    rows = [json.loads(line) for line in (s.team.dir / cl.STAMPS_FILE).read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["commit"] == tip and rows[0]["covers"] == covers
    assert "version: 1.5.0" in s.command(s.repo, "git", "show", f"{tip}:a/A_SPEC.md").splitlines()


def fail_to_record(*args):
    raise RuntimeError("position not recorded")


def break_after_commit(s, monkeypatch, case):
    """Make the step after the stamp's commit fail: recording the position, or appending the STAMPS row."""
    if case == "position-fails":
        monkeypatch.setattr(cl, "record_positions", fail_to_record)
    if case == "stamps-fails":
        (s.team.dir / cl.STAMPS_FILE).mkdir()


def assert_not_stamped_again(s, monkeypatch, tip):
    """The next landing, after main took the stamp, finds the stamp in its base's history and stamps nothing."""
    s.ccwuji(s.repo, "publish", "--no-push", "--actor", "codeteam-land")
    main = s.command(s.repo, "git", "rev-parse", "main")
    assert main == tip
    monkeypatch.setattr(cl.codeteam_jj, "commit_files", lambda *a, **kw: pytest.fail("stamped twice"))
    rec2 = dict(s.rec, change_id="next-landing", base=main, position=tip)
    assert cl.stamp_in_landing(s.team, rec2, s.folder, s.cfg) is None
    assert s.command(s.repo, "git", "rev-parse", "integration") == tip


@pytest.mark.parametrize("case", ["stamped", "after-fails", "position-fails", "stamps-fails"])
def test_stamp_in_landing(ccwuji_sandbox, tmp_path, monkeypatch, case):
    s = landing(ccwuji_sandbox, tmp_path, case == "after-fails")
    command, position, first = s.command, s.position, s.first
    before_status = command(s.folder, "git", "status", "--porcelain")
    break_after_commit(s, monkeypatch, case)

    result = cl.stamp_in_landing(s.team, s.rec, s.folder, s.cfg)

    tip = command(s.repo, "git", "rev-parse", "integration")
    recorded = cl.recorded_positions(s.team.dir / cl.POSITIONS_FILE)
    if case == "after-fails":
        assert result is None
        assert tip == position and recorded["refs/heads/integration"] == position
        assert not (s.team.dir / cl.STAMPS_FILE).exists()
        assert command(s.folder, "git", "status", "--porcelain") == before_status
        return
    assert command(s.repo, "git", "rev-list", "--parents", "-n", "1", tip).split() == [tip, position]
    if case != "stamped":
        assert_not_stamped_again(s, monkeypatch, tip)
        return
    assert result.startswith("docs-stamp-")
    message = command(s.repo, "git", "show", "-s", "--format=%B", tip).splitlines()
    assert message[0].startswith("docs:") and "Made-By: codeteam-land" in message
    assert f"Docs-Stamp-Covers: {first['change_id']}" in message
    assert set(command(s.repo, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", tip).splitlines()) == {
        "a/A_SPEC.md", "a/A_CHANGELOG.md"}
    assert "version: 1.1.0" in command(s.repo, "git", "show", f"{tip}:a/A_SPEC.md").splitlines()
    changelog = command(s.repo, "git", "show", f"{tip}:a/A_CHANGELOG.md").splitlines()
    assert any(line.startswith(f'- {first["change_id"]}:') for line in changelog)
    assert recorded["refs/heads/integration"] == tip
    rows = [json.loads(line) for line in (s.team.dir / cl.STAMPS_FILE).read_text().splitlines()]
    assert len(rows) == 1
    assert (rows[0]["commit"], rows[0]["made_by"], rows[0]["covers"]) == (tip, "codeteam-land", [first["change_id"]])
