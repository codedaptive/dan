# codechi:test zit
from pathlib import Path

import pytest

from seat_role_team import seat_role_team


@pytest.mark.parametrize("with_director", [True, False], ids=["with-director", "no-director"])
def test_render_director_seat(runtime_session, seat_role_team, shared_files, tmp_path, with_director):
    root = Path(__file__).resolve().parents[3] / "roles"
    for name in ("orchestrator.md", "docs.md", "assistants/designer.md", "assistants/director.md"):
        target = runtime_session.ROLES_DIR / name
        shared_files.ensure_folder(target.parent)
        shared_files.write_text(target, (root / name).read_text())

    seat_role_team.assistants = {"Docs": {"agent": "docs"}, "Designer-Q": {"role": "designer"}}
    seat_role_team.designers = lambda: ["Designer-Q"]
    if with_director:
        seat_role_team.assistants["Director-Q"] = {"agent": "director", "home": str(tmp_path / "dir-home")}
    runtime_session.render_roles(seat_role_team, {"lanes": {}})

    out = seat_role_team.home / "roles"
    orc = shared_files.read_text(out / "orc.md")
    designer = shared_files.read_text(out / "Designer-Q.md")
    assert "{{" not in orc
    assert "{{" not in designer
    if with_director:
        director = shared_files.read_text(out / "Director-Q.md")
        assert "{{" not in director
        assert "Director-Q" in director
        assert "Orc-Example" in director
        assert "more than 10 minutes -> send creator one REQUEST" in director
        assert "Director-Q" in orc
        assert "Director-Q" in designer
    else:
        assert "Director" not in orc
        assert "Director" not in designer
