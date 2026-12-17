# codechi:test zut
"""The init CLI explains its arguments without requiring a manifest."""

import re

import pytest


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_v55_init_help(runtime_session, capsys, flag):
    runtime_session.ports.arguments = lambda: ["init", flag]
    with pytest.raises(SystemExit) as result:
        runtime_session.main()
    assert result.value.code == 0
    before, section, arguments = capsys.readouterr().out.partition("positional arguments:")
    assert section
    paragraphs = re.split(r"\n[ \t]*\n", before.strip())
    assert len(paragraphs) >= 2, "missing description between usage and arguments"
    description = " ".join(paragraphs[1:]).lower()
    assert "lanes" in description and "manifest" in description

    help_text = {}
    for argument in ("manifest", "--lanes", "--all-lanes", "--dry-run"):
        match = re.search(
            rf"^  {re.escape(argument)}(?:[ =][A-Z][A-Z0-9_-]*)?"
            r"(?: {2,}(\S[^\n]*)|[ \t]*\n {4,}(\S[^\n]*))",
            arguments, re.MULTILINE,
        )
        assert match, f"missing help text for {argument}"
        help_text[argument] = match.group(1) or match.group(2)
    assert "--all-lanes" in help_text["--lanes"] or "--lanes" in help_text["--all-lanes"]
