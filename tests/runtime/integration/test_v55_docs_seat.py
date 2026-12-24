# codechi:test zit
import pytest

from seat_role_team import seat_role_render, seat_role_team  # noqa: F401


@pytest.mark.parametrize("name", [pytest.param("Docs", id="docs-assistant")])
def test_render_roles_docs(runtime_session, seat_role_team, seat_role_render, name):
    text = seat_role_render(f"{name}.md")
    land = runtime_session.land_cmd(seat_role_team)
    assert "{{" not in text and "}}" not in text
    assert f"{land} docs-next" in text
    assert f"{land} docs-done" in text
    assert f"{land} join" not in text
    for token in ("`SPEC*`", "`README*`", "llms.txt", "AI_START_HERE", "no trailer lines", "no line breaks"):
        assert token in text
    assert "`INTERFACE*`" not in text
    save = next(line for line in text.splitlines() if line.startswith("6. "))
    assert '`ccwuji save "<sentence>"`' in save
    assert "separated by semicolons" in save
    assert "one line per squash" not in save
    step = next(line for line in text.splitlines() if line.startswith("7. "))
    for token in (f"{land} docs-land <wo> --job <id>", "step 1's `docs-next`", "Exit 0", "Exit 5", "Exit 1", "BLOCKED"):
        assert token in step
    for token in ("Exit 3", "Exit 2", "tool-check"):
        assert token not in step
    assert text.index("ccwuji save") < text.index(f"{land} docs-land") < text.index(f"{land} docs-done")
