"""Bundle interface tests; the catalog fixture is kept here per the work order."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from export_agents.export_bundle import export_bundle


@pytest.fixture
def bundle(tmp_path):
    catalog = tmp_path / "catalog"
    out = tmp_path / "out"
    out.mkdir()
    files = {
        "generate.py": '''MODEL = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}
REQUIRED_HOOKS = [("PreToolUse", "Bash", "provenance.py")]
GUARD_HOOKS = [("Stop", None, "zone-guard.py stop")]
REQUIRED_ENV = {"CLAUDE_CODE_ENABLE_TODO_TOOLS": "1"}
''',
        "roles/lead.md": '''---
name: lead
persona: zork
crew: zork leads work
kind: session
description: zork directs the work.
tools: Read, Agent(coder-1, coder-2)
skills: [plain]
---

Base version.
''',
        "roles/lead-fixforward.md": '''---
name: lead-fixforward
persona: zork
crew: zork leads work
kind: session
description: zork directs the work.
tools: Read, Agent(coder-1, coder-2)
skills: [plain]
---

Fixforward marker.
''',
        "roles/lead-fold.md": '''---
name: lead-fold
persona: zork
crew: zork leads work
kind: session
description: zork directs the fold.
tools: Read
skills: [plain]
---

Fold marker.
''',
        "roles/coder.md": '''---
name: coder
persona: bliv
crew: bliv codes work
kind: subagent
description: bliv codes try {N}.
tools: Read
skills: [plain]
ladder: 2
---

Try {N}.
''',
        "roles/auditor.md": '''---
name: auditor
persona: quux
crew: quux checks work
kind: subagent
description: quux checks work.
tools: Read
skills: [plain]
---

Check work.
''',
        "rosters/claude.csv": '''sequence,role,try,alias,type,persona,primary,fallback
1,lead,,lead,Leader,zork,opus-5.5-medium,sonnet-5.5-high
2,coder,1,coder-1,Coder,bliv,sonnet-5.5-high,opus-5.5-medium
3,coder,2,coder-2,Coder,bliv,opus-5.5-low,sonnet-5.5-high
''',
        "effort/ladders.csv": "role,model,level,mode,text\nlead,opus,medium,steady,Direct work.\n",
        "products/codeteam/product.toml": 'roles = ["lead", "coder", "auditor"]\non_demand = []\n[skills]\n[tools]\n',
        "rules/global.md": "# Rules\n\n1. Work carefully.\n",
        "skills/plain/SKILL.md": "---\nname: plain\ndescription: Plain guidance.\n---\n\n# Plain\n\nWork carefully.\n",
        "commands/start.md": "---\ndescription: Start work.\n---\n\nStart work.\n",
    }
    for name, text in files.items():
        path = catalog / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    mapping = '''[seats]
leader = { name = "Leader", agent = "lead" }
[subagents]
coder = "Coder"
auditor = "Auditor"
[variants]
default = "fix-forward"
fold = ["lead-fold"]
[skills]
ship = ["plain"]
[commands]
ship = ["start"]
[models]
auditor = "haiku-high"
'''
    (out / "mapping.toml").write_text(mapping)
    terms = tmp_path / "terms.txt"
    terms.write_text("nevermatchthisword\n")
    return catalog, out, terms, mapping.encode()


@pytest.mark.parametrize(
    "case,path,expected",
    [
        ("text", "agents/lead.md", "Leader directs the work."),
        ("text", "agents/lead.md", "Fixforward marker."),
        ("text", "agents/coder-1.md", "Coder codes try 1."),
        ("text", "agents/coder-2.md", "Coder codes try 2."),
        ("text", "agents/coder-1.md", "Try 1."),
        ("text", "agents/coder-2.md", "Try 2."),
        ("text", "agents/auditor.md", "Auditor checks work."),
        ("text", "rules/crew.md", "| Leader | `lead` | session |"),
        ("text", "rules/crew.md", "| Coder | `coder-1..2` | subagent |"),
        ("text", "rules/crew.md", "| Auditor | `auditor` | subagent |"),
        ("text", "variants/fold/agents/lead-fold.md", "Fold marker."),
        ("model", "lead", ("claude-opus-5-5", "medium")),
        ("model", "coder-1", ("claude-sonnet-5-5", "high")),
        ("model", "coder-2", ("claude-opus-5-5", "low")),
        ("model", "auditor", ("claude-haiku-5-5", "high")),
        ("fold-model", "lead-fold", ("claude-opus-5-5", "medium")),
        ("manifest", "", None),
        ("gate", "", None),
        ("no-terms", "", None),
    ],
    ids=["lead-persona", "fixforward", "ladder-desc-1", "ladder-desc-2",
         "ladder-body-1", "ladder-body-2", "auditor-persona", "crew-lead",
         "crew-coder", "crew-auditor", "fold", "roster-lead", "roster-try-1",
         "roster-try-2", "mapping-model", "fold-model", "manifest", "gate", "no-terms"],
)
def test_export_bundle(bundle, monkeypatch, case, path, expected):
    catalog, out, terms, mapping = bundle
    if case in {"gate", "no-terms"}:
        (out / "sentinel").write_text("keep me\n")
        before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
        if case == "gate":
            terms.write_text("Fixforward marker\n")
        else:
            monkeypatch.delenv("EXPORT_PRIVATE_TERMS", raising=False)
            terms = None
        assert export_bundle(catalog, out, terms) == (1 if case == "gate" else 2)
        assert {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()} == before
        return

    assert export_bundle(catalog, out, terms) == 0
    assert (out / "mapping.toml").read_bytes() == mapping
    if case == "text":
        assert expected in (out / path).read_text()
    elif case in {"model", "fold-model"}:
        model, effort = expected
        agent_dir = "agents" if case == "model" else "variants/fold/agents"
        front = (out / agent_dir / f"{path}.md").read_text().split("---", 2)[1]
        assert f"model: {model}" in front
        assert f"effort: {effort}" in front
        if case == "model":
            assert json.loads((out / "models.json").read_text())[path] == {"model": model, "effort": effort}
    else:
        manifest = json.loads((out / "manifest.json").read_text())
        assert manifest["catalog_commit"] is None
        written = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
        assert set(manifest["files"]) == written - {"mapping.toml", "manifest.json"}
        for sources in manifest["files"].values():
            assert isinstance(sources, list)
            assert all((catalog / source).is_file() and not Path(source).is_absolute() for source in sources)
        for name, source in {
            "agents/lead.md": "roles/lead-fixforward.md",
            "agents/coder-1.md": "roles/coder.md",
            "agents/coder-2.md": "roles/coder.md",
            "agents/auditor.md": "roles/auditor.md",
            "variants/fold/agents/lead-fold.md": "roles/lead-fold.md",
            "skills/plain/SKILL.md": "skills/plain/SKILL.md",
            "rules/global.md": "rules/global.md",
            "commands/start.md": "commands/start.md",
            "hooks/effort-ladders.json": "effort/ladders.csv",
            "hooks/settings.json": "generate.py",
            "models.json": "rosters/claude.csv",
        }.items():
            assert source in manifest["files"][name]
