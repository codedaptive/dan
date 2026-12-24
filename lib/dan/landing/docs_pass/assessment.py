import os

from dan.landing.docs_pass.versions import DOC_LEVEL, LEVELS, document_version
from dan.landing.landing.roots import lane_rec
from dan.landing.shared.commands import git, out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def guard_walls(ports: LandingPorts, team, zone):
    """The zone guard's own walls for a zone (dan.hooks.zone_guard.ownership), so landing and the guard give a
    reference doc to the same zone (problem 26, 2026-11-08: ARIA_MCP_SERVER_SPEC.md was aria-mcp-server's to the guard
    and nobody's to landing). None when they cannot be read. A zone from a manifest glob (`apps/*`) has no lane record
    of its own, so its folder comes from team.zones, as the guard's CODETEAM_ZONE does (moot #3924, 2026-11-12: with
    an empty zone, zone-docs.json's INSTALLER -> apps/mootx01 matched nobody and landing refused mootx01's own doc)."""
    try:
        lane = lane_rec(team, zone)
        path = lane.get("path", "") if lane else next(iter(team.zones.get(zone) or []), "")
        return ports.load_walls(
            lane=zone,
            zone=path,
            owns=lane.get("owns") or [],
            team_json=team.root / "team" / "team.json",
            codeteam_home=ports.here.parent,
            manifest=team.manifest,
        )
    except Exception:
        return None


def zone_docs(ports: LandingPorts, team, tree, zone):
    """The zone's SPEC and INTERFACE outside docs/_public (the published copies the repo rebuilds): the guard's
    reference docs for the zone named *_SPEC.md or *_INTERFACE.md, and <ZONE>_SPEC.md / <ZONE>_INTERFACE.md anywhere."""
    walls = guard_walls(ports, team, zone)
    stem = zone.replace("-", "").upper()
    names = {f"{stem}_SPEC.md", f"{stem}_INTERFACE.md"}
    found = []
    for f in out(ports, tree, "ls-files").splitlines():
        if f.startswith("docs/_public/"):
            continue
        b = os.path.basename(f)
        if b in names or (walls and b.endswith(("_SPEC.md", "_INTERFACE.md")) and walls.owns_doc(f)):
            found.append(f)
    return found


def stated_levels(ports: LandingPorts, team, base, tip, rec=None):
    """What a work order says its documents' version level is (Bob, 2026-11-09, moot Q-40): `Doc-Level: major|minor|
    patch` in a commit of its own applies to every governed document it changed; `Doc-Level: <repo path> <level>` to
    that document only, and wins over the general line. `land --doc-level` records the same. The highest stated wins.
    Returns ({path: level}, general level or None)."""
    text = out(ports, team.repo, "log", "--no-merges", "--format=%B", f"{base}..{tip}") if base and tip else ""
    stated = [(m.group(1), m.group(2).lower()) for m in DOC_LEVEL.finditer(text)]
    stated += [(x.get("doc"), x["level"]) for x in (rec or {}).get("doc_level", [])]
    per, general = {}, None
    for path, level in stated:
        if path:
            per[path] = max(per.get(path, level), level, key=LEVELS.index)
        else:
            general = max(general or level, level, key=LEVELS.index)
    return per, general


def judged_docs(
    ports: LandingPorts,
    team: Team,
    prev: str,
    landed: str,
    files: list[str],
    pair_docs: list[str],
    per: dict,
    general: str | None,
    api: dict,
) -> tuple[dict, list[str]]:
    """v5.1 §7's judgement of one landing prev..landed: ({governed document: level}, the zone's SPEC and INTERFACE
    pair when it moves together, else []). files are the paths the landing changed, pair_docs the zone's SPEC and
    INTERFACE (zone_docs), per and general the stated levels (stated_levels), api the landing's api record ({} when
    it has none). A governed document is a Markdown file outside docs/_public/ versioned at prev and at landed; it
    takes its stated level, else "hand" when its version changed, else "patch". A level stated for a document the
    landing did not change applies when the document is versioned. A removed or changed declaration makes the pair
    MAJOR, an added one MINOR, unless one of them was set by hand. The pair carries one version: both move, at the
    higher level, or neither."""

    def ver(ref, f):
        return document_version(git(ports, team.repo, "show", f"{ref}:{f}", check=False).stdout)

    level_api = "major" if api.get("removed") or api.get("changed") else "minor" if api.get("added") else None
    docs = {}
    for f in files:
        if not f.endswith(".md") or f.startswith("docs/_public/"):
            continue
        old, new = ver(prev, f), ver(landed, f)
        if old and new:  # governed, and not new with this landing
            docs[f] = per.get(f) or general or ("hand" if old != new else "patch")
    for f, level in per.items():  # a level stated for a document the landing did not change
        if f not in docs and ver(landed, f):
            docs[f] = level
    pair = [f for f in pair_docs if ver(landed, f)]
    if level_api and not any(docs.get(f) == "hand" for f in pair):
        for f in pair:
            if f not in per and not (general and f in docs):
                docs[f] = max(docs.get(f, "patch"), level_api, key=LEVELS.index)
    if any(f in docs for f in pair):  # a zone's SPEC and INTERFACE carry one version: both move, or neither
        lv = [docs[f] for f in pair if docs.get(f) not in (None, "hand")]
        for f in pair:
            docs[f] = max(lv, key=LEVELS.index) if lv else "hand"
    return docs, pair if len(pair) > 1 and any(f in docs for f in pair) else []
