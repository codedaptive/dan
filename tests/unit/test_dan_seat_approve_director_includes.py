# codechi:test zut
import json
from pathlib import Path

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.seat.approve_director_includes import approve_director_includes


@pytest.mark.parametrize(
    "contents, initial, expected, approved, withheld, line_token",
    [
        pytest.param(
            ["@/teams/t/team/claude/rules/global.md"],
            '{"other": 1, "projects": {}}',
            {"other": 1, "projects": {"/homes/director": {"hasClaudeMdExternalIncludesApproved": True}}},
            ["/homes/director"], [], None, id="set",
        ),
        pytest.param(
            ["@/elsewhere/notes.md"],
            '{"other": 1, "projects": {"/homes/director": '
            '{"hasTrustDialogAccepted": true, "hasClaudeMdExternalIncludesApproved": true}, '
            '"/homes/other": {"keep": 2}}}',
            {"other": 1, "projects": {"/homes/director": {"hasTrustDialogAccepted": True},
                                       "/homes/other": {"keep": 2}}},
            [], ["/homes/director"], "director", id="withhold-and-clear",
        ),
        pytest.param(
            ["@/teams/t/team/claude/rules/global.md", "@/elsewhere/notes.md"],
            '{"projects": {}}',
            {"projects": {"/homes/director": {}}},
            [], ["/homes/director"], "director", id="restart-over-stale-flag",
        ),
        pytest.param(
            ["@/teams/t/team/claude/rules/global.md"], None,
            {"projects": {"/homes/director": {"hasClaudeMdExternalIncludesApproved": True}}},
            ["/homes/director"], [], "/config/claude.json", id="missing-config",
        ),
        pytest.param(
            ["@/teams/t/team/claude/rules/global.md"], "[1]", "[1]",
            ["/homes/director"], [], "/config/claude.json", id="not-a-json-object",
        ),
    ],
)
def test_approve_director_includes(contents, initial, expected, approved, withheld, line_token):
    clock = FakeClock()
    files = FakeFiles(Path("/"), clock=clock, home=Path("/teams/t"))
    files.ensure_folder(Path("/homes/director"))
    files.ensure_folder(Path("/teams/t/team/claude/rules"))
    files.ensure_folder(Path("/elsewhere"))
    files.write_text(Path("/teams/t/team/claude/rules/global.md"), "global")
    files.write_text(Path("/elsewhere/notes.md"), "notes")
    config = Path("/config/claude.json")
    files.ensure_folder(config.parent)
    if initial is not None:
        files.write_text(config, initial)

    for content in contents:
        files.write_text(Path("/homes/director/CLAUDE.md"), content)
        actual_approved, actual_withheld, lines = approve_director_includes(
            files, clock, Path("/teams/t"), {"director": {"agent": "director"}},
            lambda n: Path("/homes") / n, config,
        )
        if len(contents) == 2 and content == contents[0]:
            assert actual_approved == ["/homes/director"]
            assert actual_withheld == []
            assert lines == []
            assert json.loads(files.read_text(config)) == {
                "projects": {"/homes/director": {"hasClaudeMdExternalIncludesApproved": True}}
            }

    assert actual_approved == approved
    assert actual_withheld == withheld
    assert len(lines) == (1 if line_token else 0)
    if line_token:
        assert line_token in lines[0]
    assert files.exists(config)
    if isinstance(expected, str):
        assert files.read_text(config) == expected
    else:
        assert json.loads(files.read_text(config)) == expected
