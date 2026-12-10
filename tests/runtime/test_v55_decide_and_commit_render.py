from pathlib import Path

import pytest


@pytest.mark.parametrize("role,designer,tokens,forbidden", [
    pytest.param("orchestrator", True, ("Chose: <what and why>",),
                 ("Only what no document settles goes further", "as a REQUEST on"), id="orc-designer"),
    pytest.param("orchestrator", False, ("Chose: <what and why>",),
                 ("Only what no document settles goes further", "as a REQUEST on"), id="orc-no-designer"),
    pytest.param("zone-v55", True, ("Chose: <what and why>", 'ccwuji save "<sentence> Chose: <what and why>"'),
                 (), id="zone"),
])
def test_render_decide_and_commit(runtime_codeteam, role_team, role, designer, tokens, forbidden):
    if not designer:
        role_team.designers = lambda: []
        role_team.spec_authors = lambda: []
    template = (Path(__file__).resolve().parents[2] / "roles" / f"{role}.md").read_text()
    text = runtime_codeteam.render(template, runtime_codeteam.common_values(role_team))
    for token in tokens:
        assert token in text
    for token in forbidden:
        assert token not in text
