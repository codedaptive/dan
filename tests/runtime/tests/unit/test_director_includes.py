# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.director_includes import director_includes


@pytest.mark.parametrize("agent, content, approved, withheld, outside", [
    ("director", "@/teams/t/team/claude/rules/global.md @../../teams/t/team/claude/rules/crew.md\n"
     "```\n@/elsewhere/ignored.md\n```\n", ["/homes/director"], [], None),
    ("director", "@/elsewhere/notes.md\n", [], ["/homes/director"], "/elsewhere/notes.md"),
    ("director", "@/teams/t/team/claude/rules/global.md @/elsewhere/notes.md", [],
     ["/homes/director"], "/elsewhere/notes.md"),
    ("director", "@/elsewhere/notes.md @/teams/t/team/claude/rules/global.md @/elsewhere/second.md", [],
     ["/homes/director"], "/elsewhere/notes.md"),
    ("helper", "@/elsewhere/notes.md\n", [], [], None),
    ("director", "@~/team/claude/rules/global.md", ["/homes/director"], [], None),
    ("director", None, ["/homes/director"], [], None),
], ids=["approved", "outside", "inside-then-outside", "outside-first", "non-director", "expanded-home", "no-claude-md"])
def test_director_includes(agent, content, approved, withheld, outside):
    files = FakeFiles(Path("/"), clock=FakeClock(), home=Path("/teams/t"))
    files.ensure_folder(Path("/homes/director"))
    if content is not None:
        files.write_text(Path("/homes/director/CLAUDE.md"), content)
    t = SimpleNamespace(assistants={"director": {"agent": agent}},
                        assistant_cwd=lambda n: Path("/homes") / n, root=Path("/teams/t"))

    actual_approved, actual_withheld, lines = director_includes(files, t)

    assert actual_approved == approved
    assert actual_withheld == withheld
    assert len(lines) == (1 if outside else 0)
    if outside:
        assert "director" in lines[0]
        assert outside in lines[0]
        assert "/elsewhere/second.md" not in lines[0]
