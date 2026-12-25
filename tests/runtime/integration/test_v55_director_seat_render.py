# codechi:test zit
from pathlib import Path
import re

import pytest


@pytest.mark.parametrize("case", ["with-director", "no-director", "regenerated"])
def test_render_director_seat(runtime_session, render_team, shared_files, tmp_path, case):
    roles = Path(__file__).resolve().parents[3] / "roles"
    for source in roles.rglob("*.md"):
        target = runtime_session.ROLES_DIR / source.relative_to(roles)
        shared_files.ensure_folder(target.parent)
        shared_files.write_text(target, source.read_text())

    t = render_team({"enabled": True})
    t.home = t.root = tmp_path / "team"
    t.manifest = t.root / "team.toml"
    t.assistants = {"Docs": {"agent": "docs"}, "Designer-Q": {"role": "designer"}}
    t.designers = lambda: ["Designer-Q"]
    if case != "no-director":
        t.assistants["Director-Q"] = {"agent": "director"}
    t.staff = lambda: ["orc", *t.assistants]
    out = t.home / "roles"
    if case == "regenerated":
        shared_files.ensure_folder(out)
        shared_files.write_text(out / "Director-Q.md", "Change nothing yourself.")

    runtime_session.render_roles(t, {"lanes": {}})

    orc = shared_files.read_text(out / "orc.md")
    designer = shared_files.read_text(out / "Designer-Q.md")
    common = runtime_session.common_values(t)
    assert "{{" not in orc
    assert "{{" not in designer
    assert common["milestone_cmd"] in orc
    if case == "no-director":
        assert "Director" not in orc
        assert "Director" not in designer
        assert common["director"] == ""
    else:
        director = shared_files.read_text(out / "Director-Q.md")
        assert not re.findall(r"\{\{\w+\}\}", director)
        assert common["orc"] in director
        assert "moot_file_memory" in director
        assert "moot_memory_get" in director
        assert f"directors/{common['product']}/reports/" in director
        assert f"`{common['handoff']}`" in director
        assert f"{common['link_say']} reports Director-Q REPORT" in director
        assert common["decisions_cmd"] in director
        assert common["milestone_cmd"] in director
        assert f"{runtime_session.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} decide {t.manifest}" in director
        assert "--list" not in director
        assert "Change nothing yourself." not in director
        assert common["director"].startswith("\n- ")
        for text in (orc, designer):
            assert common["director"] in text
