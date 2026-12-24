# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.patrol.layout_drift_report import layout_drift_report


LAYOUT = 'top = ["lib", "docs", "README.md"]\n\n[[root]]\npath = "lib/app"\nsources = ["*.py", "**/*.py"]\ntests = ["test_*.py"]\n'


@pytest.mark.parametrize(
    "text,tracked,untracked,plain,expected,report_text",
    [
        (None, ["stray.txt"], ["loose.tmp"], False, ["no layout declared"],
         "# Layout drift\n\n- no layout declared\n"),
        (LAYOUT, ["stray.txt"], ["loose.tmp"], False, [
            "stray.txt: tracked on develop, outside the layout (top); allowed: top: lib, docs, README.md",
            "loose.tmp: untracked in alpha, outside the layout (top); allowed: top: lib, docs, README.md",
        ], "# Layout drift\n\n"
           "- stray.txt: tracked on develop, outside the layout (top); allowed: top: lib, docs, README.md\n"
           "- loose.tmp: untracked in alpha, outside the layout (top); allowed: top: lib, docs, README.md\n"),
        (LAYOUT, ["lib/app/main.py"], ["lib/app/test_main.py"], False, [], "# Layout drift\n\nNo drift.\n"),
        (LAYOUT, [], ["loose.tmp"], True, [
            "loose.tmp: untracked in alpha, outside the layout (top); allowed: top: lib, docs, README.md",
        ], "# Layout drift\n\n"
           "- loose.tmp: untracked in alpha, outside the layout (top); allowed: top: lib, docs, README.md\n"),
    ],
    ids=["no-layout", "tracked-and-untracked", "no-drift", "plain-folder-skipped"],
)
def test_layout_drift_report(text, tracked, untracked, plain, expected, report_text):
    repo, worktree, report = Path("/repo"), Path("/lane"), Path("/ledger/reports/layout-drift.md")
    clock = FakeClock(1_800_000_000)
    files = FakeFiles(repo, worktree, report.parent, clock=clock)
    git = FakeGit(clock, files=files)
    git.init(str(repo))
    git.working(str(repo)).files.update({path: b"content" for path in tracked})
    git.stage(str(repo))
    git.commit(str(repo), "base", allow_empty=True)
    git.create_branch(str(repo), "develop", "HEAD")
    git.add_worktree(str(repo), str(worktree), "develop", detached=True)
    git.working(str(worktree)).files.update({path: b"content" for path in untracked})
    if text is not None:
        files.write_text(repo / "layout.toml", text)
    if plain:
        files.ensure_folder(Path("/plain"))
    files.write_text(report, "old report that must be replaced\n")

    lines = layout_drift_report(files, git, repo, "develop", {"plain": Path("/plain"), "alpha": worktree,
                                                              "absent": Path("/absent")}, report)

    assert lines == expected
    assert files.read_text(report) == report_text
