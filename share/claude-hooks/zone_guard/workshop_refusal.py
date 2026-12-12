"""The refusal of a write to a workshop file: a path under or destructively above an entry of the manifest's top-level workshop_files (SPEC
v5.5 §23). Every floor seat is refused it, whatever orchestrator_owns or lane_shared say; only the designer's own
session (designer_seat) and the docs seat (docs_seat, §23 step 2), and their subagents with the same environment,
write there. No key, nothing is refused.
"""
from pathlib import Path

import zone_guard.config  # noqa: F401  (before lane_path_matches: importing config puts share/ on sys.path)
from lane_path_matches import path_matches
from zone_guard.designer_seat import designer_seat
from zone_guard.docs_seat import docs_seat
from zone_guard.manifest_table import manifest_table
from zone_guard.repo_rel import repo_rel


def _matches(rel, entry, destructive, repo_root):
    return path_matches(rel, entry) or (destructive and (repo_root or path_matches(entry, rel)))


def workshop_refusal(p: str, destructive: bool = False) -> str | None:
    """The one-line refusal naming p and the designer when p (a resolved absolute path) is, or with destructive
    contains, a workshop file and this session is neither the designer's nor the docs seat, else None. Entries are
    normalised as lane_walls normalises orchestrator_owns and matched as Walls.orchestrator_owned matches, case exact or
    both sides case-folded. The seats are read only
    for a matching path, so an ordinary write reads the manifest once."""
    rel = repo_rel(p)
    if rel is None:
        return None
    raw = manifest_table().get("workshop_files")
    entries = [e for e in (str(x).strip().strip("/") for x in raw) if e] if isinstance(raw, list) else []
    repo_root = destructive and rel == "" and (Path(p) / ".git").exists()
    if not any(_matches(rel, e, destructive, repo_root)
               or _matches(rel.casefold(), e.casefold(), destructive, repo_root)
               for e in entries):
        return None
    if designer_seat() or docs_seat():
        return None
    return (f"`{p}` is a workshop file (the manifest's workshop_files): only the designer writes it; "
            f"send the change to the designer")
