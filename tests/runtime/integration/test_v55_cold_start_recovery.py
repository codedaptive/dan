# codechi:test zit
from pathlib import Path
import re

import pytest


@pytest.mark.parametrize(
    "role_file, seat",
    [
        pytest.param("orc.md", "orc", id="orchestrator"),
        pytest.param("runtime.md", "runtime", id="lane"),
        pytest.param("helper.md", "helper", id="assistant-fallback"),
        pytest.param("Backporter.md", "Backporter", id="backporter"),
    ],
)
def test_render_roles_cold_start_recovery(role_file, seat, runtime_session, shared_files):
    shared_files.ensure_folder(Path("/configs"))
    shared_files.write_text(
        Path("/configs/dan2.toml"),
        'repo = "/work/repo"\n'
        'repo_name = "repo"\n'
        'base = "main"\n'
        'worktree_root = "/team"\n'
        '[[assistants]]\nname = "helper"\nhome = "/homes/helper"\n'
        '[[assistants]]\nname = "Backporter"\nrole = "backporter"\nhome = "/homes/backporter"\n'
        '[seats]\norchestrator = "Leader"\ncoordinator = "Coordinator"\n'
        '[land]\nenabled = true\n'
        '[v2]\n',
    )
    for template in ("orchestrator.md", "zone-v55.md", "assistant.md", "assistants/backporter.md"):
        path = runtime_session.ROLES_DIR / template
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, "`{{handoff}}`\n")

    team = runtime_session.Team("/configs/dan2.toml")
    runtime_session.render_roles(
        team,
        {"lanes": {"runtime": {"role": "zone", "path": "runtime", "job": "", "guide": "guide"}}},
    )
    text = shared_files.read_text(team.home / "roles" / role_file)

    assert "`/tools/v2/bin/codeteam2 handoff /configs/dan2.toml`" in text
    assert re.search(
        r"(?<![\w/])/tools/v2/bin/codeteam2 handoff /configs/dan2\.toml --read(?=$|[`\r\n]|[.,;)](?:\s|$))",
        text,
    )
    assert re.search(rf"(?<![\w/])/seat-resume {re.escape(seat)}(?![\w-])", text)
