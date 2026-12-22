# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.director_includes import director_includes


@pytest.mark.parametrize("agent, content, expected_folders, expected_approved, line_count", [
    ("director", "@/teams/t/team/claude/rules/global.md @../../teams/t/team/claude/rules/crew.md\n"
     "```\n@/elsewhere/ignored.md\n```\n", ["/homes/director"], ["/homes/director"], 0),
    ("director", "@/elsewhere/notes.md\n", ["/homes/director"], [], 1),
    ("director", "@/teams/t/team/claude/rules/global.md @/elsewhere/notes.md", ["/homes/director"], [], 1),
    ("director", "@/elsewhere/notes.md @/teams/t/team/claude/rules/global.md", ["/homes/director"], [], 1),
    ("helper", "@/elsewhere/notes.md\n", [], [], 0),
], ids=["approved", "outside", "inside-then-outside", "outside-first", "non-director"])
def test_director_includes(agent, content, expected_folders, expected_approved, line_count):
    files = FakeFiles(Path("/"), clock=FakeClock())
    files.ensure_folder(Path("/homes/director"))
    files.write_text(Path("/homes/director/CLAUDE.md"), content)
    t = SimpleNamespace(assistants={"director": {"agent": agent}},
                        assistant_cwd=lambda n: Path("/homes") / n, root=Path("/teams/t"))

    folders, approved, lines = director_includes(files, t)

    assert folders == expected_folders
    assert approved == expected_approved
    assert len(lines) == line_count
    if line_count:
        assert "/elsewhere/notes.md" in lines[0]
