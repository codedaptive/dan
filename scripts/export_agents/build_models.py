"""build_models: each shipped agent's model id and effort, from the Claude roster or mapping.toml [models] only."""
from pathlib import Path

from export_agents.export_failed import ExportFailed
from export_agents.load_roster import load_roster


def build_models(roles: list[dict], catalog: Path, mapping: dict, model_ids: dict[str, str]) -> dict[str, dict]:
    """Returns agent name -> {"model": id, "effort": e}. A role's level comes from rosters/claude.csv (a ladder's tries
    in order; a -fold role takes its base's), else from [models]; the id from generate.py's MODEL table. A role with
    no level, or a family MODEL lacks (a proxy model), fails the export."""
    roster = load_roster(catalog)
    extra = mapping.get("models", {})
    out = {}
    for role in roles:
        r, base = role["role"], role["base"]
        level = roster.get(r) or roster.get(base) or extra.get(r) or extra.get(base)
        if level is None:
            raise ExportFailed(f"{r}: no model in rosters/claude.csv or mapping.toml [models]")
        for i, name in role["names"]:
            family, effort = (level[i - 1] if isinstance(level, list) else level).split("-")
            if family not in model_ids:
                raise ExportFailed(f"{name}: model family {family} has no Claude model id")
            out[name] = {"model": model_ids[family], "effort": effort}
    return out
