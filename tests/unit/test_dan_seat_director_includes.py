# codechi:test zut
from pathlib import Path

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.seat.director_includes import director_includes


@pytest.mark.parametrize("agent, content, approved, withheld, outside, links", [
    ("director", "@/teams/t/team/claude/rules/global.md @../../teams/t/team/claude/rules/crew.md\n"
     "```\n@/elsewhere/ignored.md\n```\n", ["/homes/director"], [], None, []),
    ("director", "@/elsewhere/notes.md\n", [], ["/homes/director"], "/elsewhere/notes.md", []),
    ("director", "@/teams/t/team/claude/rules/global.md @/elsewhere/notes.md", [],
     ["/homes/director"], "/elsewhere/notes.md", []),
    ("director", "@/elsewhere/notes.md @/teams/t/team/claude/rules/global.md @/elsewhere/second.md", [],
     ["/homes/director"], "/elsewhere/notes.md", []),
    ("helper", "@/elsewhere/notes.md\n", [], [], None, []),
    ("director", "@~/team/claude/rules/global.md", ["/homes/director"], [], None, []),
    ("director", None, ["/homes/director"], [], None, []),
    ("director", "@/teams/t/team/claude/rules/notes.md", [], ["/homes/director"],
     "/teams/t/team/claude/rules/notes.md", [("/teams/t/team/claude/rules/notes.md", "/elsewhere/notes.md")]),
    ("director", "@/store/rules/global.md", ["/homes/director"], [], None,
     [("/teams/t/team/claude/rules", "/store/rules")]),
    ("director", "~~~\n@/elsewhere/ignored.md\n~~~\n", ["/homes/director"], [], None, []),
    ("director", "~~~\n```\n~~~\n@/elsewhere/notes.md\n", [], ["/homes/director"],
     "/elsewhere/notes.md", []),
    ("director", "    ```\n@/elsewhere/notes.md\n    ```\n", [], ["/homes/director"],
     "/elsewhere/notes.md", []),
    ("director", "````\n```\n@/elsewhere/notes.md\n````\n", ["/homes/director"], [], None, []),
    ("director", "```\n~~~\n@/elsewhere/notes.md\n```\n", ["/homes/director"], [], None, []),
    ("director", "@loop.md", [], ["/homes/director"], "loop.md cannot be resolved",
     [("/homes/director/loop.md", "/homes/director/loop.md")]),
], ids=["approved", "outside", "inside-then-outside", "outside-first", "non-director", "expanded-home", "no-claude-md",
        "link-to-outside", "linked-rules-folder", "tilde-fence", "tilde-not-closed-by-backticks",
        "indented-is-not-fence", "longer-fence-not-closed-by-shorter", "backticks-not-closed-by-tilde",
        "unresolvable-import"])
def test_director_includes(agent, content, approved, withheld, outside, links):
    files = FakeFiles(Path("/"), clock=FakeClock(), home=Path("/teams/t"))
    files.ensure_folder(Path("/homes/director"))
    files.ensure_folder(Path("/elsewhere"))
    files.write_text(Path("/elsewhere/notes.md"), "notes")
    files.ensure_folder(Path("/store/rules"))
    for link, target in links:
        files.ensure_folder(Path(link).parent)
        files.symlink(Path(link), Path(target))
    rules = Path("/teams/t/team/claude/rules")
    if not files.is_link(rules):
        files.ensure_folder(rules)
    files.write_text(rules / "global.md", "global")
    files.write_text(rules / "crew.md", "crew")
    if content is not None:
        files.write_text(Path("/homes/director/CLAUDE.md"), content)

    actual_approved, actual_withheld, lines = director_includes(
        files, Path("/teams/t"), {"director": {"agent": agent}}, lambda n: Path("/homes") / n)

    assert actual_approved == approved
    assert actual_withheld == withheld
    assert len(lines) == (1 if outside else 0)
    if outside:
        assert "director" in lines[0]
        assert outside in lines[0]
        assert "/elsewhere/second.md" not in lines[0]


def test_director_includes_continues_to_second_director():
    files = FakeFiles(Path("/"), clock=FakeClock(), home=Path("/teams/t"))
    files.ensure_folder(Path("/homes/first"))
    files.ensure_folder(Path("/homes/second"))
    files.ensure_folder(Path("/teams/t/team/claude/rules"))
    files.ensure_folder(Path("/elsewhere"))
    files.write_text(Path("/homes/first/CLAUDE.md"), "@/elsewhere/notes.md")
    files.write_text(Path("/homes/second/CLAUDE.md"), "@/teams/t/team/claude/rules/global.md")
    files.write_text(Path("/elsewhere/notes.md"), "notes")
    files.write_text(Path("/teams/t/team/claude/rules/global.md"), "global")

    approved, withheld, lines = director_includes(
        files, Path("/teams/t"), {"first": {"agent": "director"}, "second": {"agent": "director"}},
        lambda n: Path("/homes") / n,
    )

    assert approved == ["/homes/second"]
    assert withheld == ["/homes/first"]
    assert len(lines) == 1
    assert "first" in lines[0]
