# codechi:test zit
"""Tool selection, arguments and record ownership without a command interpreter."""
import json
from types import SimpleNamespace

import pytest
from dan.landing.checks.context import tool_check_base, tool_check_key
from dan.landing.checks.tools import cctao_check_run, check_command_run
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.shared.commands import tool_path
from dan.model.process import Result
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def team(ports):
    root = ports.files.home
    ports.files.ensure_folder(root / "land/wo")
    return SimpleNamespace(root=root, dir=root / "land")


@pytest.mark.parametrize("explicit,expected", [("chosen", "chosen"), ("", "first"), (None, "first")])
def test_first_matching_work_order(ports, team, explicit, expected):
    tree = team.root / "checkout"
    rows = ["{", {"tree": str(tree)}, {"wo": "no-tree"}, {"tree": "/elsewhere", "wo": "other"},
            {"tree": str(tree), "wo": "first", "zone_boundary": "base"},
            {"tree": str(tree), "wo": "second", "zone_boundary": "later"}]
    for index, row in enumerate(rows):
        ports.files.write_text(team.dir / f"wo/{index}.json", row if isinstance(row, str) else json.dumps(row))
    assert tool_check_key(ports, team, tree, explicit) == expected
    assert tool_check_key(ports, team, tree / "subfolder", None) == "subfolder"


@pytest.mark.parametrize("stored", [{"zone_boundary": "stale"}, {}], ids=["stale-boundary", "no-boundary"])
def test_work_order_check_base(ports, team, stored):
    from unittest.mock import Mock, call

    tree = team.root / "checkout"
    ports.files.write_text(team.dir / "wo/0.json", json.dumps({"tree": str(tree), "zone": "app", **stored}))
    ports.run_tool = Mock(side_effect=[
        SimpleNamespace(returncode=0, stdout="", stderr=""),
        SimpleNamespace(returncode=0, stdout="fork\n", stderr=""),
    ])
    assert tool_check_base(ports, team, tree) == "fork"
    assert ports.run_tool.call_args_list == [
        call(["git", "rev-list", "--merges", "HEAD", "--not", "zone/app"], cwd=tree),
        call(["git", "merge-base", "HEAD", "zone/app"], cwd=tree),
    ]


@pytest.mark.parametrize("text,expected", [
    (None, None), ("bad", None), ("[]", None), ('{"change_id":"single"}', "single"),
    ('{"batch":[{"change_id":"first"},{"change_id":"second"}]}', "first"),
])
def test_integration_uses_first_waiting_change(ports, team, text, expected):
    folder = team.root / INTEGRATION_FOLDER
    if text is not None:
        ports.files.write_text(team.dir / LANDING_FILE, text)
    ports.landing_members = lambda row: row.get("batch", [row])
    assert tool_check_key(ports, team, folder, None) == (expected or folder.name)


@pytest.mark.parametrize("tool", ["/tools/codeteam-slot", "/home/user/.local/bin/codeteam-slot"])
@pytest.mark.parametrize("paths", [[], ["sub/a.py", "b.py"]])
@pytest.mark.parametrize("added_lines", [False, True], ids=["compare", "added-lines"])
def test_tao_receives_relative_paths_and_preserves_failure(ports, team, paths, tool, added_lines):
    ports.find_tool = lambda name: (tool, []) if name == "codeteam-slot" else ("/tools/cctao", [])
    for program in (tool, "/tools/cctao"):
        ports.proc.programs[program] = lambda job: (0, Result(4, b"report", b"error"))
    repo = team.root / "repo"
    options = {"added_lines": True} if added_lines else {}
    result = cctao_check_run(ports, repo, [str(repo / path) for path in paths], "rules", "tip", **options)
    assert result.args == [tool, "cctao", "check", "--json", "--rules", "rules", "--base", "tip",
                           *(["--added-lines"] if added_lines else []), *paths]
    assert (result.returncode, result.stdout, result.stderr) == (4, "report", "error")
    process, = ports.proc.processes.values()
    assert process.invocation.cwd == str(repo)


@pytest.mark.parametrize("case", ["missing-slot", "unstartable", "check-command"])
def test_missing_and_unstartable_tools(ports, team, case):
    if case == "missing-slot":
        ports.find_tool = lambda name: (("/tools/cctao", []) if name == "cctao" else
                                        (None, ["PATH", "~/.local/bin (not searched: no home known)"]))
    else:
        ports.find_tool = lambda name: ("/missing", [])
    with pytest.raises(RuntimeError) as error:
        if case == "check-command":
            check_command_run(ports, team.root, ["missing"], "tip")
        else:
            cctao_check_run(ports, team.root, [], "rules", "tip")
    if case == "missing-slot":
        assert str(error.value) == "codeteam-slot is not on PATH nor in ~/.local/bin (not searched: no home known) (tool fault)"
    elif case == "unstartable":
        assert "cctao check did not finish" in str(error.value)
    else:
        assert "check_command did not finish" in str(error.value)
    assert not ports.proc.processes


@pytest.mark.parametrize("invalid", [[], [1], "", "shell"])
def test_command_requires_an_argument_list(ports, team, invalid):
    with pytest.raises(RuntimeError, match="non-empty list"):
        check_command_run(ports, team.root, invalid, "tip")
    assert not ports.proc.processes


def test_configured_check_expands_home_and_every_base(ports, team):
    tool = str(team.root / "check")
    ports.proc.programs[tool] = lambda job: (0, Result(0))
    got = check_command_run(ports, team.root, ["~/check", "--base", "{base}", "pre-{base}-{base}"], "tip")
    assert got.args == [tool, "--base", "tip", "pre-tip-tip"]


def test_landing_path_precedes_inherited_tools_once(ports, team):
    ports.here = team.root / "repo/bin"
    assert tool_path(ports, "/x/bin:/usr/bin").split(":") == [
        str(ports.here), str(team.root / "repo/v2/bin"), str(team.root / ".cargo/bin"),
        "/opt/homebrew/bin", str(team.root / ".local/bin"), "/x/bin", "/usr/bin", "/bin"]
    assert not ports.proc.processes


@pytest.mark.parametrize("v55,base", [(False, "integration"), (True, "develop")])
def test_zone_check_uses_its_version_base(ports, team, v55, base):
    from unittest.mock import Mock

    team.v55, team.integration, team.m = v55, "integration", {"base": "develop"}
    zone = team.root / "zwt/app"
    ports.run_tool = Mock(return_value=SimpleNamespace(returncode=0, stdout="fork\n"))
    assert tool_check_base(ports, team, zone) == "fork"
    ports.run_tool.assert_called_once_with(["git", "merge-base", "HEAD", base], cwd=zone)
