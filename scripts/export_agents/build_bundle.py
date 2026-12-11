"""build_bundle: every bundle file built in memory from the catalog and mapping.toml, nothing written."""
import json
import tomllib
from pathlib import Path

from export_agents.build_agents import build_agents
from export_agents.build_commands import build_commands
from export_agents.build_crew import build_crew
from export_agents.build_hooks import build_hooks
from export_agents.build_models import build_models
from export_agents.build_rules import build_rules
from export_agents.build_skills import build_skills
from export_agents.catalog_constants import catalog_constants
from export_agents.persona_map import persona_map
from export_agents.read_role import read_role
from export_agents.shipped_names import shipped_names

PRODUCT = "products/codeteam/product.toml"


def build_bundle(catalog: Path, mapping: dict, commit: str | None) -> tuple[dict[str, tuple[str, list[str]]], list[str]]:
    """Returns ({bundle path: (text, catalog-relative sources)}, drop notes) for every file but mapping.toml and
    manifest.json. The default agent set uses each role's -fixforward text when mapping [variants].default is
    "fix-forward"; [variants].fold roles go to variants/fold/agents/."""
    catalog = Path(catalog)
    constants = catalog_constants(catalog)
    personas = persona_map(catalog, mapping)
    names = shipped_names(mapping)
    fixforward = mapping["variants"]["default"] == "fix-forward"
    default = [read_role(catalog, r, fixforward) for r in names]
    fold = [read_role(catalog, r, fixforward) for r in mapping["variants"].get("fold", [])]
    models = build_models(default + fold, catalog, mapping, constants["MODEL"])
    files, notes = {}, []
    for built, found in (build_skills(catalog, mapping["skills"]["ship"], personas),
                         build_commands(catalog, mapping["commands"]["ship"], personas),
                         build_rules(catalog, personas),
                         build_crew(default, names, personas),
                         build_hooks(catalog, constants, {r["role"] for r in default + fold
                                                          if r["kind"] in ("session", "both")}, personas)):
        files.update(built)
        notes += found
    default_names = [name for role in default for _, name in role["names"]]
    product = tomllib.loads((catalog / PRODUCT).read_text()) if (catalog / PRODUCT).is_file() else {}
    ship = mapping["skills"]["ship"]
    ctx = {"personas": personas, "names": names, "models": models, "product": product,
           "skills": {s: files[f"skills/{s}/SKILL.md"][0] for s in ship},
           "skill_sources": {s: files[f"skills/{s}/SKILL.md"][1][0] for s in ship},
           "server": constants.get("MOOT_SERVER"),
           "generated": f"generated: agents-bundle, catalog {commit[:12] if commit else 'none'} "
                        "(edit the catalog, then run scripts/export-agents)"}
    for roles, agents, folder in ((default, set(default_names), "agents"),
                                  (fold, set(default_names) | {n for r in fold for _, n in r["names"]},
                                   "variants/fold/agents")):
        built, found = build_agents(roles, {**ctx, "agents": agents, "folder": folder})
        files.update(built)
        notes += found
    files["models.json"] = (json.dumps({n: models[n] for n in default_names}, indent=1) + "\n",
                            ["rosters/claude.csv", "generate.py"])
    return files, notes
