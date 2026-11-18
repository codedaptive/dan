import ast
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]


def test_plan_check_command_is_rendered_in_zone_role():
    source = (ROOT / "bin/codeteam").read_text()
    role = (ROOT / "roles/zone-v55.md").read_text()
    tree = ast.parse(source)
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in {"render", "common_values"}]
    namespace = {
        "TOOL_DIR": Path("/tools"), "MESSAGE_TYPES": (),
        "deciders": lambda t: [], "branch_rows": lambda t: "",
        "landing_note": lambda t: "", "landing": lambda t: False,
        "landing_branch": lambda t: "", "land_role_values": lambda t: {},
        "PROCESS_RULE_CODETEAM": "", "PROCESS_RULE": "{orc} {say}",
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), "codeteam", "exec"), namespace)
    t = SimpleNamespace(
        product="example", title="Title", manifest="manifest", base="main", exchange="exchange",
        integration="integration", general="general", root=Path("/team"), repo=Path("/repo"),
        lab=False, builder=None, guard=None, rulings="", home=Path("/home"), target="target",
        backup=False, cmd=lambda name: f"CT {name} M", orc_name=lambda: "orc",
        int_wt=lambda: "/int", ex_wt=lambda: "/ex", spec_authors=lambda: [], designers=lambda: [],
    )
    values = namespace["common_values"](t)
    assert values.get("plan_check") == "CT plan-check M"
    rendered = namespace["render"](role, values)
    assert "{{plan_check}}" not in rendered
    assert "CT plan-check M" in rendered
