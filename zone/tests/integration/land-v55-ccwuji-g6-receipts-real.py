"""G6 receipt settlement through land and the installed ccwuji."""
import importlib
import os
import shutil
from pathlib import Path

import pytest

from conftest import CCWUJI, _ccwuji_version


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_g6_receipts_real", run=None)
version = _ccwuji_version(Path.cwd()) if CCWUJI else None
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only"),
    pytest.mark.skipif(not isinstance(version, tuple) or version < (0, 9, 3), reason="ccwuji 0.9.3 required"),
]


def _scene(tmp_path, monkeypatch, ccwuji_sandbox, mixed):
    cfg, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["a", "b"], ["integration", "zone/a", "zone/b"], remote="origin.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    receipts = repo / "validation/jin"
    receipts.mkdir(parents=True)
    (receipts / "r0.json").write_text("".join(f"line {i} of the receipt\n" for i in range(1, 31)))
    (receipts / "index.json").write_text('{"tip":"base"}\n')
    (repo / "shared.txt").write_text("shared\n")
    command(repo, "git", "add", ".")
    command(repo, "git", "commit", "-m", "seed receipts")
    base = command(repo, "git", "rev-parse", "main")
    for branch in ("integration", "zone/a", "zone/b"):
        command(repo, "git", "update-ref", f"refs/heads/{branch}", base)
    command(repo, "git", "push", "origin", "main")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--receipts", "validation/jin/**",
           "--actor", "test")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\n'
                        '[[lanes]]\nname = "b"\npath = "b"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    (team.dir / "ccwuji-setup.json").write_text("{}")
    squashes = {}
    for zone in ("a", "b"):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone,
               "validation/jin", "shared.txt", "--actor", "test")
        (request / zone / "file").write_text(f"{zone} work\n")
        command(request, "git", "mv", "validation/jin/r0.json", f"validation/jin/r_{zone}.json")
        renamed = request / f"validation/jin/r_{zone}.json"
        lines = renamed.read_text().splitlines(keepends=True)
        renamed.write_text(f"run by {zone}\n" + "".join(lines[1:]))
        (request / "validation/jin/index.json").write_text(f'{{"tip":"{zone}"}}\n')
        if mixed:
            (request / "shared.txt").write_text(f"{zone} edits shared\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
        squashes[zone] = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
    ccwuji(repo, "land", squashes["a"]["commit"], "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "codeteam-land")
    before = command(repo, "git", "rev-parse", "integration")
    cl.record_positions(team, {"refs/heads/main": before, "refs/heads/integration": before}, "test")
    b = squashes["b"]
    cl.save_approval(team, "b", b["commit"], "review", None)
    return cfg, command, repo, team, before, b


@pytest.mark.parametrize("scenario", ["settled", "lacking", "mixed"], ids=["settled", "lacking", "mixed"])
def test_land_batch_receipt_conflicts(ccwuji_sandbox, tmp_path, monkeypatch, capsys, scenario):
    cfg, command, repo, team, before, b = _scene(tmp_path, monkeypatch, ccwuji_sandbox, scenario == "mixed")
    approval = cl.approval_record(team, "b", b["commit"])
    conflicted = []
    capsys.readouterr()
    folder, record = cl.land_batch(team, [b["change_id"]], cfg, conflicted, {b["change_id"]: "b"})
    output = capsys.readouterr().out
    after = command(repo, "git", "rev-parse", "integration")
    if scenario == "mixed":
        assert conflicted == [b["change_id"]]
        assert (folder, record) == (None, None)
        assert after == before
        assert f"conflicted {b['change_id']}: back to zone/b" in output
        assert "shared.txt" in output
        assert "validation/jin/" not in output
        return
    assert conflicted == []
    assert record is not None
    assert record["position"] == after and after != before
    if scenario == "lacking":
        # Wuji SPEC-land 01: each settled file takes integration's version, or is removed where integration has none.
        assert "validation/jin/r_b.json" not in command(repo, "git", "ls-tree", "-r", "--name-only", "integration").splitlines()
        return
    assert command(repo, "git", "rev-parse", "refs/wuji/squash/b") == b["commit"]
    assert cl.approval_record(team, "b", b["commit"]) == approval
    assert approval["commit_id"] == b["commit"]
    assert command(repo, "git", "show", "integration:validation/jin/index.json") == '{"tip":"a"}'
    assert command(repo, "git", "show", "integration:validation/jin/r_a.json").startswith("run by a\n")
    assert command(repo, "git", "diff", "--name-only", before, after).splitlines() == ["b/file"]
