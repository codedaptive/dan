import ast
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[3]


def test_plan_check_command_is_rendered_in_zone_role():
    role = (ROOT / "roles/zone-v55.md").read_text()
    functions = [node for name in ("render", "common_values")
                 for node in ast.parse((ROOT / f"bin/land_v55/session/roles/{name}.py").read_text()).body
                 if isinstance(node, ast.FunctionDef) and node.name == name]
    # Both read bin/codeteam's names through `host` (bin/land_v55/session/__init__.py).
    namespace = {"host": SimpleNamespace(
        TOOL_DIR=Path("/tools"), MESSAGE_TYPES=(),
        deciders=lambda t: [], branch_rows=lambda t: "",
        landing_note=lambda t: "", landing=lambda t: False,
        landing_branch=lambda t: "", land_role_values=lambda t: {},
        PROCESS_RULE_CODETEAM="", PROCESS_RULE="{orc} {say}",
        process_owner=lambda t: None, PROCESS_RULE_NO_OWNER="{orc}",
    )}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "codeteam", "exec"), namespace)
    t = SimpleNamespace(
        product="example", title="Title", manifest="manifest", base="main", exchange="exchange",
        integration="integration", general="general", root=Path("/team"), repo=Path("/repo"),
        lab=False, builder=None, guard=None, home=Path("/home"), target="target",
        backup=False, cmd=lambda name: f"CT {name} M", orc_name=lambda: "orc",
        int_wt=lambda: "/int", ex_wt=lambda: "/ex", spec_authors=lambda: [], designers=lambda: [],
    )
    values = namespace["common_values"](t)
    assert values.get("plan_check") == "CT plan-check M"
    rendered = namespace["render"](role, values)
    assert "{{plan_check}}" not in rendered
    assert "CT plan-check M" in rendered
