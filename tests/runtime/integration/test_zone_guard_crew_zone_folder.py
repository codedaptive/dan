# codechi:test zit
import shlex

import pytest


@pytest.mark.parametrize("case,exit_code,folder", [
    pytest.param("crew-write-request-cwd", 2, "request", id="crew-write-request-cwd"),
    pytest.param("crew-write-zone-cwd", 2, "requests", id="crew-write-zone-cwd"),
    pytest.param("crew-redirect-zone", 2, "requests", id="crew-redirect-zone"),
    pytest.param("crew-copy-request-to-zone", 2, "request", id="crew-copy-request-to-zone"),
    pytest.param("crew-git-add-zone", 2, "requests", id="crew-git-add-zone"),
    pytest.param("crew-write-request", 0, None, id="crew-write-request"),
    pytest.param("crew-redirect-request", 0, None, id="crew-redirect-request"),
    pytest.param("coordinator-write-zone", 0, None, id="coordinator-write-zone"),
    pytest.param("coordinator-redirect-zone", 0, None, id="coordinator-redirect-zone"),
    pytest.param("crew-git-add-all-zone", 2, "requests", id="crew-git-add-all-zone"),
])
def test_pretool_crew_zone_folder(request_tree, case, exit_code, folder):
    tree = request_tree
    tree.env["TEAM_ROOT"] = str(tree.team)
    zone_file = tree.zone_folder / "zone/schema.json"
    request_file = tree.root / "zone/schema.json"
    target = request_file if case in {"crew-write-request", "crew-redirect-request"} else zone_file
    cwd = tree.root if case == "crew-write-request-cwd" else tree.zone_folder
    payload = {"tool_name": "Write", "tool_input": {"file_path": str(target)}, "cwd": str(cwd)}
    if case.startswith("crew-"):
        payload["agent_id"] = "agent-1"
    if "redirect" in case:
        payload.update(tool_name="Bash", tool_input={"command": f"echo x > {shlex.quote(str(target))}"})
    elif case == "crew-copy-request-to-zone":
        payload.update(tool_name="Bash", tool_input={"command":
                       f"cp {shlex.quote(str(request_file))} {shlex.quote(str(zone_file))}"})
    elif case == "crew-git-add-zone":
        payload.update(tool_name="Bash", tool_input={"command": "git add zone/schema.json"})
    elif case == "crew-git-add-all-zone":
        payload.update(tool_name="Bash", tool_input={"command": "git add -A"})

    result = tree.event("pretool", payload)
    assert result.returncode == exit_code
    if folder == "request":
        assert str(tree.root) in result.stderr
    elif folder == "requests":
        assert str(tree.team / "wo/zone") in result.stderr
        assert "request-one" in result.stderr
        assert str(tree.root) not in result.stderr
