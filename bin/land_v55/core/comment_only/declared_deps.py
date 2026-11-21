# declared_deps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def declared_deps(team) -> dict:
    """{zone: [the zones it names]} for each lane that declares `deps`, a list of zone names (the key v5.5's
    lane_deps reads; an empty list counts). A list naming a zone that does not exist, or not a list of names, maps to
    None, as if nothing were declared."""
    out = {}
    for lane in team.m.get("lanes", []):
        if "glob" in lane or "deps" not in lane:
            continue
        name = lane.get("name") or os.path.basename(lane.get("path", ".").strip("/") or ".")
        deps = lane["deps"]
        ok = isinstance(deps, list) and all(isinstance(d, str) and d in team.zones for d in deps)
        out[name] = list(deps) if ok else None
    return out
