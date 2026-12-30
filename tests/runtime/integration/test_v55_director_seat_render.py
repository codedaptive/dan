# codechi:test zit
import re
import tomllib
from pathlib import Path

import pytest
from dan.runtime.team import Team

from seat_role_team import seat_role_team

REPORT_TOKENS = (
    "moot_file_memory",
    "moot_memory_get",
    "directors/<team>/reports/<slug>",
    "codeteam2 say <manifest> reports <Director-name> REPORT YYYY-MM-DD-topic.md",
)


@pytest.mark.parametrize("with_director", [True, False], ids=["with-director", "no-director"])
def test_render_director_seat(runtime_session, seat_role_team, shared_files, tmp_path, with_director):
    root = Path(__file__).resolve().parents[3] / "roles"
    for name in ("orchestrator.md", "docs.md", "assistants/designer.md", "assistants/director.md", "delivery-ownership.md"):
        target = runtime_session.ROLES_DIR / name
        shared_files.ensure_folder(target.parent)
        shared_files.write_text(target, (root / name).read_text())

    seat_role_team.assistants = {"Docs": {"agent": "docs"}, "Designer-Q": {"role": "designer"}}
    seat_role_team.designers = lambda: ["Designer-Q"]
    if with_director:
        seat_role_team.assistants["Director-Q"] = {"agent": "director", "home": str(tmp_path / "dir-home")}
    seat_role_team.staff = lambda: Team.staff(seat_role_team)
    runtime_session.render_roles(seat_role_team, {"lanes": {}})

    out = seat_role_team.home / "roles"
    orc = shared_files.read_text(out / "orc.md")
    designer = shared_files.read_text(out / "Designer-Q.md")
    names = ["orc", "Docs", "Designer-Q"] + (["Director-Q"] if with_director else [])
    for name in names:
        text = shared_files.read_text(out / f"{name}.md")
        assert text.count("\n## Cold-start recovery\n") == 1
        recovery = text.split("\n## Cold-start recovery\n", 1)[1].split("\n## ", 1)[0]
        assert recovery.count(str(seat_role_team.ledger(name) / "reports" / "handoff.md")) == 1
        for number, tokens in ((1, ("role", "handoff")), (2, ("moot", "journal")), (3, ("transcript",))):
            step = next(line.lower() for line in recovery.splitlines() if line.startswith(f"{number}. "))
            assert all(token in step for token in tokens)
        assert all(token in recovery.lower() for token in ("mail", "hold"))
    assert "{{" not in orc
    assert "{{" not in designer
    if with_director:
        director = shared_files.read_text(out / "Director-Q.md")
        assert "{{" not in director
        assert "Director-Q" in director
        assert "Orc-Example" in director
        assert "more than 10 minutes -> send creator one REQUEST" in director
        for token in REPORT_TOKENS:
            assert token in director
        assert "Director-Q" in orc
        assert "Director-Q" in designer
    else:
        assert "Director" not in orc
        assert "Director" not in designer


@pytest.mark.parametrize(
    "product,assistant",
    [
        pytest.param(manifest["product"], assistant, id=path.stem)
        for path in sorted((Path(__file__).resolve().parents[3] / "teams").glob("*.toml"))
        if path.is_file()
        for manifest in [tomllib.loads(path.read_text())]
        for assistant in manifest.get("assistants", [])
        if assistant.get("agent") == "director"
    ],
)
def test_director_milestone_commands(runtime_session, seat_role_team, shared_files, tmp_path, product, assistant):
    root = Path(__file__).resolve().parents[3] / "roles"
    for name in ("orchestrator.md", "docs.md", "assistants/designer.md", "assistants/director.md", "delivery-ownership.md"):
        target = runtime_session.ROLES_DIR / name
        shared_files.ensure_folder(target.parent)
        shared_files.write_text(target, (root / name).read_text())

    name = assistant["name"]
    seat_role_team.product = product
    seat_role_team.assistants = {"Docs": {"agent": "docs"}, name: {**assistant, "home": str(tmp_path / "director-home")}}
    runtime_session.render_roles(seat_role_team, {"lanes": {}})
    out = seat_role_team.home / "roles" / f"{name}.md"
    director = shared_files.read_text(out)
    commands = set(re.findall(r"`(codeteam milestone(?:\s+[^`]*)?)`", director))
    assert "codeteam milestone --read" in commands
    assert commands == {"codeteam milestone --read", "codeteam milestone <text>"}
    orc_bullets = re.findall(r"(?m)^- \*\*Orc-Example\*\*[^\n]*(?:\n[ \t]+[^\n]*)*", director)
    assert director.count("`codeteam milestone <text>`") == 1
    assert any("`codeteam milestone <text>`" in bullet for bullet in orc_bullets)
    assert "{{" not in director
    runtime_session.render_roles(seat_role_team, {"lanes": {}})
    rerendered = shared_files.read_text(out)
    assert rerendered == director
    for token in REPORT_TOKENS:
        assert token in rerendered


@pytest.mark.parametrize("assistant", [{"agent": "director"}], ids=["missing-director-template"])
def test_director_template_required(runtime_session, seat_role_team, shared_files, tmp_path, assistant):
    root = Path(__file__).resolve().parents[3] / "roles"
    for name in ("orchestrator.md", "docs.md", "assistant.md", "assistants/designer.md", "delivery-ownership.md"):
        target = runtime_session.ROLES_DIR / name
        shared_files.ensure_folder(target.parent)
        shared_files.write_text(target, (root / name).read_text())

    seat_role_team.assistants = {"Docs": {"agent": "docs"}, "Director-Q": {**assistant, "home": str(tmp_path / "director-home")}}
    refusal = f"assistant 'Director-Q': no role template {runtime_session.ROLES_DIR / 'assistants' / 'director.md'}"
    with pytest.raises(SystemExit, match=f"^{re.escape(refusal)}$"):
        runtime_session.render_roles(seat_role_team, {"lanes": {}})


@pytest.mark.parametrize("seat, with_designer, actions", [
    pytest.param("orc", True, ("list",), id="orc-delegates-with-designer"),
    pytest.param("orc", False, ("list", "answered", "withdraw"), id="orc-authorized-without-designer"),
    pytest.param("Designer-Q", True, ("list", "answered", "withdraw"), id="designer-authorized"),
    pytest.param("Director-Q", True, ("list", "answered", "withdraw"), id="director-authorized"),
])
def test_render_question_commands(runtime_session, seat_role_team, shared_files, tmp_path, seat, with_designer, actions):
    root = Path(__file__).resolve().parents[3] / "roles"
    for name in ("orchestrator.md", "docs.md", "assistants/designer.md", "assistants/director.md", "delivery-ownership.md"):
        target = runtime_session.ROLES_DIR / name
        shared_files.ensure_folder(target.parent)
        shared_files.write_text(target, (root / name).read_text())
    seat_role_team.assistants = {"Docs": {"agent": "docs"},
                                 "Director-Q": {"agent": "director", "home": str(tmp_path / "director")}}
    if with_designer:
        seat_role_team.assistants["Designer-Q"] = {"role": "designer"}
        seat_role_team.designers = lambda: ["Designer-Q"]
    runtime_session.render_roles(seat_role_team, {"lanes": {}})
    rendered = shared_files.read_text(seat_role_team.home / "roles" / f"{seat}.md")
    prefix = f"{runtime_session.TOOL_DIR / 'bin' / 'codeteam-question'} {seat_role_team.manifest}"
    commands = re.findall(r"`([^`]+)`", rendered)
    found = {
        match.group(1)
        for command in commands
        if (match := re.match(rf"^{re.escape(prefix)} (list|answered|withdraw)(?:\s|$)", command))
    }
    assert found == set(actions)
