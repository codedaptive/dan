from __future__ import annotations

import json
from pathlib import Path

from dan.landing.folders.reviews import hold_reviews, read_reviews
from dan.landing.shared.cache import generated_cache
from dan.landing.shared.commands import die, now
from dan.landing.shared.findings import raise_security_findings
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import children


def retire_request(ports: LandingPorts, team: Team, rec: dict, by: str, *, quiet: bool = False) -> None:
    """Keep a removed request folder's record as <wo>.retired.json, naming the command that removed it, and print
    "removed request folder ..." unless quiet (join's output is its own one line).

    A live record always replaces an existing <wo>.retired.json, since it is the request's current state.
    With no live record and a <wo>.retired.json already there, the request was retired before: nothing is
    written, rec is left as it came, and the kept file is named. A live record that vanishes after the
    save is still retired; any other error removing it is raised.
    """
    live = team.wo_file(rec["wo"])
    retired = live.with_suffix(".retired.json")
    # Not atomic: a retire that lands between this check and save_record still writes, and the last
    # writer's retired and removed_by stand.
    if not ports.files.exists(live) and ports.files.exists(retired):
        print(f"request folder {rec['wo']} already retired: kept {retired.name}")
        return
    rec["retired"] = now(ports)
    rec["removed_by"] = by
    save_record(ports, retired, rec)
    ports.files.remove(live, missing_ok=True)
    if not quiet:
        print(f"removed request folder {rec['wo']} ({rec['workspace']})")


def retired_folder_record(ports: LandingPorts, team: Team, wo: str) -> tuple[dict, Path | None]:
    """The record folder-remove works from, and the path of <wo>.retired.json when that is where it came from (None
    for a live record). With no live record, a retired record is read instead. Refused for a record with no
    workspace, and for a retired record whose folder was already removed."""
    live = team.wo_file(wo)
    retired = live.with_suffix(".retired.json")
    from_retired = not ports.files.exists(live) and ports.files.exists(retired)
    rec = json.loads(ports.files.read_text(retired)) if from_retired else team.wo(wo)
    if "workspace" not in rec:
        die(ports, f"{wo} is not a request folder: remove its tree with git worktree remove")
    if "removed_by" in rec and from_retired:
        die(ports, f"{wo} was already removed by {rec['removed_by']}")
    return rec, retired if from_retired else None


def gone_workspace(ports: LandingPorts, tree: Path) -> bool:
    """Whether tree is a folder whose request work tree is gone: a real directory (not a symlink) with no .git entry,
    so git cannot remove it."""
    marker = tree / ".git"
    return (ports.files.is_dir(tree) and not ports.files.is_link(tree)
            and not ports.files.is_link(marker) and not ports.files.exists(marker))


def retire_gone_workspace(ports: LandingPorts, team: Team, rec: dict, retired: Path | None) -> None:
    """Retire the record of a request whose folder rec["tree"] is gone_workspace's (no git work tree): folder-remove's
    route for a folder git can no longer remove. It dies, changing nothing, for a folder outside the team's wo/
    folder, and when the folder's guard file cannot be read for its security findings or failed reviews
    (security_findings, review_fails). It deletes the
    folder only when every top-level entry is generated (generated_cache: a real `.pytest_cache`, `__pycache__` or
    `.codegraph` directory, a real directory of the build output clean_dirs names, or a regular `.test-record*`
    file), and keeps it otherwise. A deleted folder's live record is retired by
    retire_request (removed_by "folder-remove"), and a retired record (retired, its path) gains removed_by and
    folder_removed. A kept folder's live record becomes <wo>.retired.json with retired and a retired_reason naming the
    folder and its other entries, and no removed_by, so a folder-remove once the folder is cleared deletes it through
    the retired record; a kept folder's retired record is left as it is. A joined record's findings are held for the
    zone's next publish (hold_security_findings) around the delete and the record step; an unjoined record's are
    raised only, each NOTE saying it was retired without a join and whether its folder was deleted or kept. The
    failed reviews, joined or not, are carried to <team.dir>/reviews/<zone>.jsonl (carry_review_fails) around the same
    steps, for findings-count's G2 count; a step that raises or dies takes back both. It prints
    one line saying whether the folder was deleted or kept, and why, then raises the findings
    (raise_security_findings)."""
    tree = Path(rec["tree"])
    wo_root = ports.files.resolve(team.root / "wo")
    if wo_root not in ports.files.resolve(tree).parents:
        die(ports, f"{rec['wo']}: {tree} is not inside {wo_root}; not removed")
    findings, fails = read_reviews(ports, rec, tree)
    kept = ", ".join(sorted(entry.name for entry in children(tree, ports=ports) if not generated_cache(ports, entry))[:10])
    joined = "joined" in rec
    with hold_reviews(ports, team, rec, findings, fails) as states:
        if not kept:
            ports.files.remove_tree(tree)
        _retire(ports, team, rec, retired, tree, kept)
    fate = "kept" if kept else "deleted"
    if not joined:
        states = [f"Held nothing: {rec['wo']} was retired without a join and its folder {tree} was {fate}, so no "
                  "publish files it; it is raised only."] * len(findings)
    print(f"retired request {rec['wo']} ({rec['workspace']}): {tree} {fate}: not a git work tree, "
          f"{f'holds {kept}' if kept else 'held only generated caches'}")
    raise_security_findings(team, rec, findings, states)


def _retire(ports: LandingPorts, team: Team, rec: dict, retired: Path | None, tree: Path, kept: str) -> None:
    """Record the retirement: removed_by "folder-remove" when the folder was deleted; for a kept folder, a live record
    moves to <wo>.retired.json with no removed_by, and a retired record stays as it is."""
    if retired is None and not kept:
        retire_request(ports, team, rec, "folder-remove", quiet=True)
    elif retired is None:
        live = team.wo_file(rec["wo"])
        rec["retired"] = now(ports)
        rec["retired_reason"] = f"folder {tree} kept: not a git work tree, holds more than generated caches: {kept}"
        save_record(ports, live.with_suffix(".retired.json"), rec)
        ports.files.remove(live, missing_ok=True)
    elif not kept:
        mark_removed(ports, rec, retired)


def mark_removed(ports: LandingPorts, rec: dict, retired: Path) -> None:
    """Keep the original retirement time and reason when removing its folder later."""
    rec["removed_by"] = "folder-remove"
    rec["folder_removed"] = now(ports)
    save_record(ports, retired, rec)
