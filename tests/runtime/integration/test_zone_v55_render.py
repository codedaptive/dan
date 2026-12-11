import ast
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[3]


def test_zone_role_renders_plan_check_and_docs_route():
    role = (ROOT / "roles/zone-v55.md").read_text()
    functions = [node for name in ("render", "common_values")
                 for node in ast.parse((ROOT / f"bin/land_v55/session/roles/{name}.py").read_text()).body
                 if isinstance(node, ast.FunctionDef) and node.name == name]
    # Both read bin/codeteam's names through `host` (bin/land_v55/session/__init__.py).
    namespace = {"host": SimpleNamespace(
        TOOL_DIR=Path("/tools"), MESSAGE_TYPES=(),
        land_cmd=lambda t: f"{namespace['host'].TOOL_DIR / 'bin' / 'codeteam-land'} {t.manifest}",
        deciders=lambda t: [], branch_rows=lambda t: "",
        landing_note=lambda t: "", landing=lambda t: False,
        landing_branch=lambda t: "", land_role_values=lambda t: {}, history_words=lambda t: {},
        PROCESS_RULE_CODETEAM="", PROCESS_RULE="{orc} {say}",
        process_owner=lambda t: None, PROCESS_RULE_NO_OWNER="{orc}", CCJIN="ccjin",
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
    cut_lines = [line for line in rendered.splitlines() if "wo-cut " in line]
    assert cut_lines
    for line in cut_lines:
        assert "--goal" in line
        assert "--done" in line
        assert line.index("--goal") < line.index("--done")
        if "--paths" in line:
            assert line.index("--paths") < line.index("--goal")
    assert "{{plan_check}}" not in rendered
    assert "CT plan-check M" in rendered
    docs_line = next(line for line in rendered.splitlines() if line.startswith("    - **Docs are written once per zone"))
    assert f"{values['land']} wo-cut " in docs_line
    assert f"{values['land']} join <wo>" in docs_line
    assert "Never commit docs in the zone folder" in docs_line
