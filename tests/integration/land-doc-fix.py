#!/usr/bin/env python3
"""Doc-fix CLI joined to real Git/index snapshots, review/queue records and landing.

The ten original inputs keep one shared team and their original order; distinct
success/stale-entry sequences stay separate, equal-setup refusal inputs are rows.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest


def test_doc_fix_updates_review_and_lands(doc_fix):
    name = "docs"
    tree = doc_fix.cut_and_queue(name)
    (tree / "A/src/lib.rs").write_text(doc_fix.LIB.replace("    1 // value", "    2 // updated value"))
    (tree / "A/README.md").write_text("# Updated documentation\n")
    (tree / "A/new.md").write_text("# New documentation\n")
    rec0, row0 = (doc_fix.record(name), doc_fix.review(name))
    entry_path = doc_fix.queued(name)
    entry0 = json.loads(entry_path.read_text())
    old = doc_fix.git(tree, "rev-parse", "HEAD").strip()
    gates0, jobs0 = (doc_fix.gate_lines(), doc_fix.files_under(doc_fix.BUILD_QUEUE))
    result = doc_fix.land("doc-fix", name, "-m", "Correct documentation", session="Kong")
    output = result.stdout + result.stderr
    assert result.returncode == 0, ("doc-fix accepts comments and existing and new Markdown", output)
    assert doc_fix.gate_lines() == gates0, ("doc-fix runs no test step", (gates0, doc_fix.gate_lines()))
    assert doc_fix.files_under(doc_fix.BUILD_QUEUE) == jobs0 == {}, (
        "doc-fix adds no build-queue job",
        (jobs0, doc_fix.files_under(doc_fix.BUILD_QUEUE)),
    )
    new = doc_fix.git(tree, "rev-parse", "HEAD").strip()
    assert new != old and doc_fix.git(tree, "rev-list", "--parents", "-n", "1", new).split() == [new, old], (
        "new commit has the old tip as its only parent",
    )
    assert (
        doc_fix.git(tree, "show", "-s", "--format=%B", new).rstrip("\n")
        == "Correct documentation\n\nMade-By: codeteam-land doc-fix\nDoc-fix-by: Kong"
    ), ("commit has exactly the requested message and trailers",)
    rec1, row1 = (doc_fix.record(name), doc_fix.review(name))
    entry1 = json.loads(doc_fix.queued(name).read_text())
    assert (
        rec1.get("tip") == new
        and rec1.get("doc_fixes") == [new]
        and (set(rec1["files"]) == set(rec0["files"]) | {"A/README.md", "A/new.md"})
    ), ("record moves tip, records doc-fix and adds the new file", rec1)
    assert {k: v for k, v in rec1.items() if k not in ("tip", "files", "doc_fixes")} == {
        k: v for k, v in rec0.items() if k not in ("tip", "files", "doc_fixes")
    }, ("Stage 2, zones, reach and other record fields stand",)
    assert (
        entry0.get("integration") == "owed" and doc_fix.queued(name) == entry_path and (entry1 == dict(entry0, tip=new))
    ), ("queue keeps its place, zones and owed integration with the new tip", (entry0, entry1))
    assert row1 == dict(row0, tip=new) and row1["reviewers"] == {"Kong": "pending"}, (
        "review moves to new tip and remains pending for Kong",
        row1,
    )
    assert f"git -C {tree} show {new}" in output and f"codeteam-land {doc_fix.MANIFEST} reviewed {name}" in output, (
        "output gives the exact show and reviewed commands",
        output,
    )
    verdict = doc_fix.land("reviewed", name, session="Kong")
    assert verdict.returncode == 0, ("Kong can approve the new tip", verdict.stdout + verdict.stderr)
    run = doc_fix.land("queue-run", "--once")
    landed_ref = subprocess.run(
        ["git", "-C", str(doc_fix.REPO), "rev-parse", f"refs/landed/{name}"], capture_output=True, text=True
    )
    assert run.returncode == 0 and landed_ref.returncode == 0 and (landed_ref.stdout.strip() == new), (
        "queue-run lands the new tip",
        run.stdout + run.stderr + landed_ref.stderr,
    )


@pytest.mark.parametrize(
    "name,path,content",
    [
        ("rust-code", "A/src/lib.rs", "// Library.\npub fn read() -> u32 {\n    3 // value\n}\n"),
        ("docstring", "A/tool.py", '"""Changed documentation."""\ndef run():\n    return 1\n'),
        ("new-code", "A/src/new.rs", "pub fn new() {}\n"),
    ],
)
def test_doc_fix_refuses_code_without_mutation(name, path, content, doc_fix):
    tree = doc_fix.cut_and_queue(name)
    (tree / "A/README.md").write_text("# Staged documentation\n")
    doc_fix.git(tree, "add", "A/README.md")
    (tree / path).write_text(content)
    before = doc_fix.snapshot(tree)
    result = doc_fix.land("doc-fix", name, "-m", "Try code", session="Kong")
    output = result.stdout + result.stderr
    assert result.returncode != 0 and "code" in output.lower() and (path in output), (
        f"{name}: code is refused and its path named",
        output,
    )
    assert doc_fix.snapshot(tree) == before, (f"{name}: files, real index and HEAD stay unchanged",)


@pytest.mark.parametrize(
    "name,wording,state",
    [
        ("head-ahead", "not its reviewed tip", "ahead"),
        ("tree-detached", "not on its branch", "detached"),
        ("outside-zone", "outside its zone", "outside"),
    ],
)
def test_doc_fix_refuses_git_state_without_mutation(name, wording, state, doc_fix):
    tree = doc_fix.cut_and_queue(name)
    branch = f"refs/heads/{doc_fix.record(name)['branch']}"
    if state == "ahead":
        (tree / "A/README.md").write_text("# Committed after review\n")
        doc_fix.git(tree, "add", "A/README.md")
        doc_fix.git(tree, "commit", "-qm", "Commit after review")
    elif state == "detached":
        doc_fix.git(tree, "checkout", "--detach")
    (tree / "A/README.md").write_text("# Staged documentation\n")
    doc_fix.git(tree, "add", "A/README.md")
    if state == "outside":
        (tree / "B/x.md").write_text("# Outside the zone\n")
    else:
        (tree / "A/README.md").write_text("# Unstaged documentation\n")
    before = (doc_fix.snapshot(tree), doc_fix.git(tree, "rev-parse", branch))
    result = doc_fix.land("doc-fix", name, "-m", "Fix documentation", session="Kong")
    output = result.stdout + result.stderr
    assert result.returncode != 0 and wording in output and (state != "outside" or "B/x.md" in output), (
        f"{name}: refusal explains {wording}",
        output,
    )
    assert (doc_fix.snapshot(tree), doc_fix.git(tree, "rev-parse", branch)) == before, (
        f"{name}: files, real index, HEAD and branch stay unchanged",
    )


def test_doc_fix_refuses_stale_queue_entry_without_mutation(doc_fix):
    name = "stale-entry"
    tree = doc_fix.cut_and_queue(name)
    entry_path = doc_fix.queued(name)
    entry = json.loads(entry_path.read_text())
    entry_path.write_text(json.dumps(dict(entry, tip="0" * 40), indent=1) + "\n")
    (tree / "A/README.md").write_text("# Documentation fix\n")
    branch = f"refs/heads/{doc_fix.record(name)['branch']}"
    before = (doc_fix.snapshot(tree), doc_fix.git(tree, "rev-parse", branch))
    result = doc_fix.land("doc-fix", name, "-m", "Fix documentation", session="Kong")
    output = result.stdout + result.stderr
    assert result.returncode != 0, (f"{name}: a queue entry not at the tip is refused", output)
    assert (doc_fix.snapshot(tree), doc_fix.git(tree, "rev-parse", branch)) == before, (
        f"{name}: files, real index, HEAD and branch stay unchanged",
    )


@pytest.mark.parametrize(
    "name,session,approve_first", [("wrong-reviewer", "Coord-A", False), ("no-review", "Kong", True)]
)
def test_doc_fix_refuses_wrong_or_finished_reviewer(name, session, approve_first, doc_fix):
    tree = doc_fix.cut_and_queue(name)
    if approve_first:
        doc_fix.must_land("reviewed", name, session="Kong")
        if doc_fix.review(name).get("state") == "pending":
            raise RuntimeError(f"{name}: review is still pending")
    (tree / "A/README.md").write_text("# Reviewer edit\n")
    before = doc_fix.snapshot(tree)
    result = doc_fix.land("doc-fix", name, "-m", "Reviewer edit", session=session)
    output = result.stdout + result.stderr
    reason = "no pending" if approve_first else "Coord-A"
    assert result.returncode != 0 and reason.lower() in output.lower() and ("review" in output.lower()), (
        f"{name}: reviewer restriction is explained",
        output,
    )
    assert doc_fix.snapshot(tree) == before, (f"{name}: files, real index and HEAD stay unchanged",)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
