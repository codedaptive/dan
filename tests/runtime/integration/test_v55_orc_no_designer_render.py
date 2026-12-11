import pytest


@pytest.mark.parametrize("manifest,tokens,forbidden", [pytest.param(
    {"land": {"enabled": True, "v55": True}},
    ('/fixture/tools/bin/codeteam-question /fixture/team.toml ask --id <ID> --problem "<the problem>"', '`--detail`',
     'is entered for the user as a question', 'from the user as specs and REQUEST lines on General',
     'yours, written only with', 'problem is one plain sentence', 'a problem ending in the question',
     "your own work and Nagatha's (docs", "The orc zone's `zit`", 'Chose: <what and why>'),
    ("add one line to", "goes to the designer", "send a question to the designer",
     "Only what no document settles goes further",
     "the designer's", "The designer cuts", "Design arrives from the user and Orc-Example", "codegraph", "CodeGraph"),
    id="orc-no-designer-v55",
), pytest.param(
    {"land": {"enabled": True}},
    ("/fixture/tools/bin/codeteam-land /fixture/team.toml queue-run", "/fixture/tools/bin/codeteam-land /fixture/team.toml promote [HASH]",
     "Your own edits (docs, rulings, specs) land like any change"),
    ("codegraph", "CodeGraph", "and the designer's (docs"),
    id="orc-no-designer-v54",
)])
def test_rendered_role_tokens_no_designer(runtime_codeteam, role_team, manifest, tokens, forbidden):
    role_team.m = manifest
    role_team.designers = lambda: []
    role_team.spec_authors = lambda: []
    role_team.assistants = {}
    role_team.staff = lambda: ["orc"]
    runtime_codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / "orc.md").read_text()
    for token in tokens:
        assert token in text
    for token in forbidden:
        assert token not in text
    assert "{{" not in text
    assert "}}" not in text
