from functools import partial
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.git import FakeGit
from dan.landing.checks.layout_drift import cmd_layout


_LAYOUT = b'''top = ["layout.toml", "README.md", "src", "build"]

[[root]]
path = "src"
sources = ["*.py", "**/*.py"]

[[root]]
path = "."
output = ["build/**"]
'''


@pytest.mark.parametrize(
    ("declared", "tracked", "untracked", "all_files", "exit_code", "expected", "tokens"),
    [
        pytest.param(False, None, None, False, 0, "layout: no layout declared", (), id="no-layout"),
        pytest.param(True, None, None, False, 0, "layout: no drift", (), id="clean"),
        pytest.param(True, "src/notes.txt", None, False, 1, "drift: src/notes.txt: ", ("rule root", "*.py"),
                     id="tracked-outside"),
        pytest.param(True, "build/result.o", None, False, 1, "drift: build/result.o: ", ("is under an output glob",),
                     id="tracked-output"),
        pytest.param(True, None, "src/notes.txt", True, 1, "drift: land: src/notes.txt: ", ("rule root", "*.py"),
                     id="untracked-all"),
        pytest.param(True, None, "src/notes.txt", False, 0, "layout: no drift", (), id="untracked-without-all"),
    ],
)
def test_cmd_layout(declared, tracked, untracked, all_files, exit_code, expected, tokens):
    repo = "/repo"
    zone_folder = "/team/zwt/land"
    git = FakeGit(FakeClock(1_700_000_000))
    git.init(repo)
    working = git.working(repo)
    working.files["README.md"] = b"readme\n"
    working.files["src/app.py"] = b"pass\n"
    if declared:
        working.files["layout.toml"] = _LAYOUT
    if tracked:
        working.files[tracked] = b"file\n"
    git.stage(repo)
    git.commit(repo, "base tree")
    git.create_branch(repo, "develop-2.x", "HEAD")
    git.add_worktree(repo, zone_folder, "develop-2.x", detached=True)
    if untracked:
        git.working(zone_folder).files[untracked] = b"untracked\n"
    working.files["head-only.txt"] = b"not on base\n"
    git.stage(repo)
    git.commit(repo, "different head")

    stdout = StringIO()
    emit = partial(print, file=stdout)
    ports = SimpleNamespace(git_history=git, git_index=git, emit=emit, output=emit)
    team = SimpleNamespace(repo=Path(repo), root=Path("/team"), m={"base": "develop-2.x"}, zones={"land": ["src"]})

    with pytest.raises(SystemExit) as result:
        cmd_layout(ports, team, SimpleNamespace(all=all_files))

    assert result.value.code == exit_code
    lines = stdout.getvalue().splitlines()
    if exit_code:
        assert len(lines) == 1
        assert lines[0].startswith(expected)
        for token in tokens:
            assert token in lines[0][len(expected):]
    else:
        assert lines == [expected]
