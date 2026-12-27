# codechi:test zut
import re

import pytest

from codeteam2.cli import main


@pytest.mark.parametrize("argv, arguments, token", [
    (["ensure-loop", "--help"], ("manifest",), "hc core"),
    (["status", "--help"], ("manifest",), "real state"),
    (["up", "--help"], ("manifest", "targets", "--no-loop"), "hc core"),
    (["down", "--help"], ("manifest", "--close"), "every session"),
    (["halt", "--help"], ("manifest", "--wait", "--grace"), "killed"),
    (["say", "--help"], ("manifest", "channel", "sender", "type", "to", "text"), "message"),
    (["status", "some.toml", "--help"], ("manifest",), "real state"),
    (["status", "--help", "some.toml"], ("manifest",), "real state"),
    (["decide", "--help"], ("manifest", "--scope"), "Record a decision"),
    (["decisions", "--help"], ("manifest", "--scope"), "List current decisions"),
    (["milestone-status", "--help"], ("manifest", "--scope"), "milestone status"),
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


@pytest.mark.parametrize("argv,scope", [
    (["decide", "m.toml", "s", "t"], "repo"),
    (["decisions", "m.toml"], "repo"),
    (["milestone-status", "m.toml"], "repo"),
    (["decisions", "m.toml", "--scope", "central"], "central"),
])
def test_parser_memory_scope(argv, scope):
    from codeteam2.parser import parser

    assert parser().parse_args(argv).scope == scope
