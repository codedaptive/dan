# codechi:test zut
import re

import pytest

from codeteam2.cli import main


@pytest.mark.parametrize("argv, arguments, token", [
    (["ensure-loop", "--help"], ("manifest",), "herdr's server"),
    (["status", "--help"], ("manifest",), "real state"),
    (["up", "--help"], ("manifest", "targets", "--no-loop"), "workspace"),
    (["down", "--help"], ("manifest", "--close"), "every session"),
    (["say", "--help"], ("manifest", "channel", "sender", "type", "to", "text"), "message"),
    (["status", "some.toml", "--help"], ("manifest",), "real state"),
    (["status", "--help", "some.toml"], ("manifest",), "real state"),
])
def test_main_verb_help(argv, arguments, token, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(argv)
    assert exit_info.value.code == 0
    head, separator, sections = capsys.readouterr().out.partition("positional arguments:")
    assert separator
    assert token in head.partition("\n\n")[2]
    for argument in arguments:
        entry = re.search(rf"(?m)^  {re.escape(argument)}(?=\s|,|$)([^\n]*(?:\n {{4,}}\S[^\n]*)*)", sections)
        assert entry and entry.group(1).strip(), argument
