"""Land-change, the comment detector and published records joined to real Git/jj.

These cases use the disposable team's reviewed-squash input boundary, not build
receipts or a queue daemon. The shared sandbox contains both tools' configuration
and checks that the real user's jj configuration is unchanged.
"""

import json

import pytest

from test_land_v55_real import TeamSandbox, pytestmark, repository_seed, sandbox


_PYTHON = '"""Original documentation."""\n\ndef answer():\n    # Original comment.\n    return 42\n'
_COMMENT = '"""Original documentation."""\n\ndef answer():\n    # Clarified comment.\n    return 42\n'
_DOCSTRING = '"""Revised documentation."""\n\ndef answer():\n    # Original comment.\n    return 42\n'
_NO_BUILD = "comment-only: no build, no tests"


def _seed_python(box: TeamSandbox) -> None:
    (box.repo / "app/answer.py").write_text(_PYTHON)
    box.git("add", "app/answer.py")
    box.git("commit", "-qm", "seed Python code and documentation")
    box.git("branch", "-f", "integration", "HEAD")
    box.git("branch", "-f", "landing", "HEAD")
    box.git("push", "-q", "origin", "main")


def _reviewed_squash(
    box: TeamSandbox, zone: str, name: str, path: str, contents: str,
) -> tuple[str, str]:
    result = box.land("wo-cut", zone, name)
    tree = box.team / "wo" / zone / name
    assert result.stdout == f"{tree}\n"
    (tree / path).write_text(contents)
    box.jj("commit", "-m", name, cwd=tree)
    box.land("join", name)
    # The join removes the request folder, so no request working copy is left
    # to defer the later Stage 6 zone move.
    assert not tree.exists()
    result = box.land("squash", zone, "-m", name)
    verb, change, commit = result.stdout.split()
    assert verb == "squash"
    assert box.commit_id(change) == commit
    box.land("approve", change, commit)
    return change, commit


def _assert_git_parent_diff(box: TeamSandbox, commit: str, path: str) -> None:
    assert box.git("diff", "--name-only", f"{commit}^", commit).stdout.splitlines() == [path]
    patch = box.git("diff", f"{commit}^", commit, "--", path).stdout
    assert f"diff --git a/{path} b/{path}\n" in patch
    assert "@@ " in patch


def _published(box: TeamSandbox) -> list[dict]:
    path = box.land_dir / "v55-published.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


@pytest.mark.parametrize(
    ("path", "contents", "skips_verdict"),
    [
        ("app/answer.py", _COMMENT, True),
        ("README.md", "Clarified project documentation.\n", True),
        ("app/answer.py", _DOCSTRING, False),
    ],
    ids=["python-comment", "markdown-only", "docstring-is-code"],
)
def test_land_change_joins_real_squash_detector_to_publish_or_wait(
    sandbox: TeamSandbox, path: str, contents: str, skips_verdict: bool,
) -> None:
    box = sandbox
    _seed_python(box)
    base = box.git("rev-parse", "main").stdout.strip()
    change, commit = _reviewed_squash(box, "app", "reviewed-edit", path, contents)
    _assert_git_parent_diff(box, commit, path)

    result = box.land("land-change", change)
    pending = box.land_dir / "v55-landing.json"
    if skips_verdict:
        assert _NO_BUILD in result.stdout.splitlines()
        assert not pending.exists()
        rows = _published(box)
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("change_id", "zone", "no_build")} == {
            "change_id": change, "zone": "app", "no_build": _NO_BUILD,
        }
        assert rows[0]["commit"] == box.git("rev-parse", "main").stdout.strip()
        assert rows[0]["commit"] != base
        assert box.git("show", f"main:{path}").stdout == contents
    else:
        assert _NO_BUILD not in result.stdout
        assert "published " not in result.stdout
        assert _published(box) == []
        assert box.git("rev-parse", "main").stdout.strip() == base
        record = json.loads(pending.read_text())
        assert {key: record[key] for key in ("change_id", "commit", "zone")} == {
            "change_id": change, "commit": commit, "zone": "app",
        }
        assert "no_build" not in record
        assert box.git("show", f"integration:{path}").stdout == contents


@pytest.mark.parametrize(
    ("contents", "skips_verdict"),
    [(_COMMENT, True), (_DOCSTRING, False)],
    ids=["old-parent-comment-publishes", "old-parent-code-waits"],
)
def test_land_change_joins_old_parent_squash_to_advanced_base_without_stage6_move(
    sandbox: TeamSandbox, contents: str, skips_verdict: bool,
) -> None:
    box = sandbox
    _seed_python(box)
    original_base = box.git("rev-parse", "main").stdout.strip()
    change, commit = _reviewed_squash(
        box, "app", "before-base-advance", "app/answer.py", contents,
    )

    # Move main outside the publisher, then accept its position through the public
    # boundary. Unlike publishing another zone, this does not Stage-6-move app.
    box.jj("new", original_base, "-m", "advance base independently")
    (box.repo / "lib/l.txt").write_text("new base dependency code\n")
    box.jj("commit", "-m", "new base dependency code")
    new_base = box.commit_id("@-")
    box.jj("bookmark", "set", "main", "-r", new_base)
    box.land("accept-positions")

    assert new_base != original_base
    assert box.git("rev-parse", f"{new_base}^").stdout.strip() == original_base
    assert box.git("rev-parse", "main").stdout.strip() == new_base
    assert box.commit_id(change) == commit
    assert box.git("rev-parse", f"{commit}^").stdout.strip() == original_base
    _assert_git_parent_diff(box, commit, "app/answer.py")
    # A detector based on main sees dependency code that this squash did not edit.
    assert set(box.git("diff", "--name-only", new_base, commit).stdout.splitlines()) == {
        "app/answer.py", "lib/l.txt",
    }

    result = box.land("land-change", change)
    assert box.git("show", "integration:lib/l.txt").stdout == "new base dependency code\n"
    assert box.git("show", "integration:app/answer.py").stdout == contents
    pending = box.land_dir / "v55-landing.json"
    if skips_verdict:
        assert _NO_BUILD in result.stdout.splitlines()
        assert f"published {change} to main at " in result.stdout
        assert not pending.exists()
        rows = _published(box)
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("change_id", "zone", "no_build")} == {
            "change_id": change, "zone": "app", "no_build": _NO_BUILD,
        }
        assert rows[0]["commit"] == box.git("rev-parse", "main").stdout.strip()
        assert rows[0]["commit"] != new_base
        assert box.git("show", "main:lib/l.txt").stdout == "new base dependency code\n"
        assert box.git("show", "main:app/answer.py").stdout == contents
    else:
        assert _NO_BUILD not in result.stdout
        assert "published " not in result.stdout
        assert _published(box) == []
        assert box.git("rev-parse", "main").stdout.strip() == new_base
        record = json.loads(pending.read_text())
        assert {key: record[key] for key in ("change_id", "commit", "zone", "base")} == {
            "change_id": change, "commit": commit, "zone": "app", "base": new_base,
        }
        assert "no_build" not in record


def test_stage6_move_joins_real_jj_squash_parent_diff_to_comment_only_publish(
    sandbox: TeamSandbox,
) -> None:
    box = sandbox
    _seed_python(box)
    original_base = box.git("rev-parse", "main").stdout.strip()
    change, original_commit = _reviewed_squash(
        box, "app", "outstanding-comment", "app/answer.py", _COMMENT,
    )
    _assert_git_parent_diff(box, original_commit, "app/answer.py")

    other_change, _ = _reviewed_squash(
        box, "lib", "dependency-edit", "lib/l.txt", "changed dependency\n",
    )
    box.land("land-change", other_change)
    box.land("land-verdict", other_change, "pass")
    moved_base = box.git("rev-parse", "main").stdout.strip()
    assert moved_base != original_base
    assert box.git("show", "main:lib/l.txt").stdout == "changed dependency\n"
    rows = _published(box)
    assert len(rows) == 1
    assert rows[0]["change_id"] == other_change
    assert "no_build" not in rows[0]

    # The real post-publish Stage 6 move changes the commit, not the change ID.
    moved_commit = box.commit_id(change)
    assert moved_commit != original_commit
    assert box.git("rev-parse", f"{moved_commit}^").stdout.strip() == moved_base
    _assert_git_parent_diff(box, moved_commit, "app/answer.py")
    # This compares the original base, not the detector's current-main alternative.
    assert set(box.git("diff", "--name-only", original_base, moved_commit).stdout.splitlines()) == {
        "app/answer.py", "lib/l.txt",
    }

    result = box.land("land-change", change)
    assert _NO_BUILD in result.stdout.splitlines()
    assert not (box.land_dir / "v55-landing.json").exists()
    rows = _published(box)
    assert len(rows) == 2
    assert {key: rows[1][key] for key in ("change_id", "zone", "no_build")} == {
        "change_id": change, "zone": "app", "no_build": _NO_BUILD,
    }
    assert rows[1]["commit"] == box.git("rev-parse", "main").stdout.strip()
    assert rows[1]["commit"] != moved_base
    assert box.git("show", "main:app/answer.py").stdout == _COMMENT
    assert box.git("show", "main:lib/l.txt").stdout == "changed dependency\n"
