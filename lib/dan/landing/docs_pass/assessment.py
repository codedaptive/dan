import json
import os
from pathlib import Path

from dan.landing.docs_pass.versions import (
    DOC_LEVEL,
    EXTERNAL_MARK,
    LEVELS,
    document_version,
    missing_file_refs,
)
from dan.landing.landing.roots import lane_rec
from dan.landing.reach.dependencies import reach
from dan.landing.shared.commands import git, now, out
from dan.landing.shared.records import open_records
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.ports import local_time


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


def docs_pass(ports: LandingPorts, team, row, rec):
    """After one landing (Bob, 2026-11-09: the changing lines leave the documents). Nothing is written to the repo here:
    the level each governed document needs is recorded in land/docs-pending.jsonl, and promotion (v5.4) stamps versions
    and dates and writes the changelog entries once (stamp_docs; v5.5 stamps from the published rows, in the landing
    (stamp_in_landing)). The level is the one the work order states
    (stated_levels); a document whose version the work order set by hand is left to it; otherwise the tool judges (judged_docs): MAJOR for removed or changed public
    declarations and MINOR for added ones on the zone's SPEC and INTERFACE, PATCH for a governed document that changed.
    A zone's SPEC and INTERFACE move together. Also here: dependency changes are recorded for dependent zones
    (tell_dependents), and missing Markdown file references are reported. Returns the row, or None."""
    landed, prev = row["hash"], row["range"].split("..")[0]
    files = [f for f in out(ports, team.repo, "diff", "--name-only", prev, landed).splitlines() if f]
    zd = zone_docs(ports, team, team.repo, rec["zone"])
    try:
        tell_dependents(ports, team, rec, landed, [f for f in zd if f in files])
    except OSError:
        pass
    cfg = team.cfg.get("docs") or {}
    if not cfg.get("enabled"):
        return None
    # broken file references it added to Markdown, not those already on a line it edited (file only, no line numbers)
    tracked = out(ports, team.repo, "ls-tree", "-r", "--name-only", landed).splitlines()
    names = {}
    for t_ in tracked:
        names.setdefault(os.path.basename(t_), []).append(t_)
    md_diff = out(ports, team.repo, "diff", "-U0", prev, landed, "--", "*.md").splitlines()
    added = [line[1:] for line in md_diff if line.startswith("+") and not line.startswith("+++")]
    removed = [line[1:] for line in md_diff if line.startswith("-") and not line.startswith("---")]
    broken = missing_file_refs(added, tracked, names, removed)
    if broken:
        team.notify(
            f"Coord-{rec['zone']}",
            "NOTE",
            f"{rec['wo']} landed with Markdown naming files that do not exist: "
            f"{', '.join(sorted(set(broken))[:12])}. A file name or path is enough; fix them in your next work order. A name "
            f"that is not this repository's (another repository's file, one inside a package) is right as written: "
            f"put {EXTERNAL_MARK} on its line and this check skips the line.",
        )

    api = rec.get("api") or {}
    per, general = stated_levels(ports, team, prev, rec.get("tip"), rec)
    docs, together = judged_docs(ports, team, prev, landed, files, zd, per, general, api)
    if not docs:
        return None
    own = (
        [
            x
            for x in out(ports, team.repo, "log", "--no-merges", "--format=%s", f"{prev}..{rec['tip']}").splitlines()
            if x.strip()
        ]
        if rec.get("tip")
        else []
    )
    api_txt = "; ".join(f"{k.capitalize()}: {', '.join(v)}" for k, v in api.items() if v and k != "error")
    entry = (own[-1] if own else rec["wo"]) + (f" ({api_txt})" if api_txt else "")
    pend = {
        "time": now(ports),
        "wo": rec["wo"],
        "zone": rec["zone"],
        "hash": landed,
        "docs": docs,
        "together": together,
        "entry": entry,
    }
    ports.files.append(team.dir / "docs-pending.jsonl", json.dumps(pend) + "\n")
    return pend


def tell_dependents(ports: LandingPorts, team, rec, landed, docs):
    """After a landing that changed a zone's SPEC or INTERFACE: every zone that depends on it and has no open work
    order (those are told when integration moves at promotion) gets one line in its ledger's reports/dependency-changes.md.
    A lab never promotes, so there every dependent zone gets the line, open work order or not (D468).
    No message; nothing is woken (Bob, 2026-11-09). Its coordinator reads the file at start-up and empties it.
    The dependents are what the zone's own owned folders and files reach (its globs left out), in the work order's
    tree while it is there, else the repo: a SPEC or INTERFACE under docs/ outside an owned documents-only entry
    (D589) is in no zone's scope and reaches nothing (D486), so the work order's recorded reach cannot name them. A
    zone that owns only globs uses that reach."""
    if not docs:
        return
    open_zones = set() if team.lab else {rec.get("zone") for _, rec in open_records(ports, team)}
    summary = (
        (out(ports, team.repo, "log", "--no-merges", "--format=%s", f"{landed}^..{rec['tip']}").splitlines() or [""])[
            -1
        ]
        if rec.get("tip")
        else ""
    )
    own = [p for p in team.zones.get(rec["zone"], []) if not any(ch in p for ch in "*?[")]
    tree = rec["tree"] if rec.get("tree") and ports.files.is_dir(Path(rec["tree"])) else team.repo
    for z in reach(ports, team, tree, own) if own else rec.get("reach", []):
        lane = team.root / "workcrews" / z
        if z == rec["zone"] or z in open_zones or not ports.files.is_dir(lane):
            continue
        f = lane / "ledger" / "reports" / "dependency-changes.md"
        ports.files.ensure_folder(f.parent)
        for d in docs:
            ports.files.append(
                f,
                f"- {local_time(ports.clock).date().isoformat()} {rec['zone']} changed {d} at {landed[:10]} ({rec['wo']}"
                f"{': ' + summary if summary else ''}). Diff: git -C {team.repo} show {landed} -- {d}\n",
            )
