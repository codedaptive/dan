# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team_memory import FakeTeamMemory
from dan.model.question_record import QuestionRecord
from dan.plugin.cmd_questions import cmd_questions
from dan.testing import scheduler as loop
from dan.testing.commands import plugin_inputs


@pytest.mark.parametrize(
    ("questions", "down", "expected"),
    [
        pytest.param(
            [QuestionRecord("q1", "2026-12-01", "alpha", "First?"),
             QuestionRecord("q2", "2026-12-02", "beta", "Second?")],
            False, ["- q1 | 2026-12-01 alpha | First?", "- q2 | 2026-12-02 beta | Second?"], id="two"),
        pytest.param([], False, ["No open questions"], id="none"),
        pytest.param([], True, ["store down"], id="store-down"),
    ],
)
def test_cmd_questions(tmp_path, memory_verbs, questions, down, expected):
    manifest = tmp_path / "team.toml"
    config = tmp_path / "cfg"
    loop.files.write_text(manifest, 'product = "alpha"\n')
    loop.files.ensure_folder(config)
    loop.files.write_text(config / "teams.toml", f'[[team]]\nmanifest = "{manifest}"\n')
    loop.files.write_text(tmp_path / "questions.md", "obsolete questions\n")
    memory = memory_verbs(down=True).team.memory if down else FakeTeamMemory()
    for question in questions:
        memory.ask(question)
    output = []
    open_team = Mock(return_value=SimpleNamespace(home=tmp_path, memory=memory))
    ports = plugin_inputs(environ={"HERDR_PLUGIN_CONFIG_DIR": str(config), "HERDR_SESSION": "codeteam"},
                          open_team=open_team, out=output.append)

    cmd_questions(ports, None)

    assert all(any(text in line for line in output) for text in expected)
    assert not any("obsolete" in line for line in output)
    ports.prompt.assert_called_once_with("Enter closes.")
    open_team.assert_called_once_with(str(manifest))
    assert not loop.machine.proc.processes
