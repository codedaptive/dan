from __future__ import annotations

import sys
from pathlib import Path

from dan.landing.folders.partner_advisories import partner_advisories
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.folders.zones import ccwuji_folder_retry, ensure_zone_folder
from dan.landing.landing.workspace import prepare
from dan.landing.shared.commands import now, out
from dan.runtime.provision import link_team_skills
from dan.landing.folders.ting_index import index_folder_later
from dan.landing.wo_trees.links import root_links
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def wo_cut_folder(ports: LandingPorts, team: Team, zone: str, wo: str, paths: list[str] | None,
                  partners: list[str] | None = None, goal: str | None = None, done: str | None = None, *,
                  feature: dict | None = None, sides: list[str] | None = None) -> Path:
    """A request folder from the zone's folder, and its record. It starts with an APFS clone (clonefile) of whichever
    of the zone folder's DerivedData and cargo-target exist, so that build output takes no new space until written;
    where the volume cannot clone, it starts without them. After a clone, the files unchanged from the zone folder take
    its mtimes, so, where the zone folder's build is current, the cloned build output is no longer older than them
    (slow#31 cause 2); other causes can still rebuild crates. No index at creation (the index is seeded lazily:
    SPEC §3); the manifest's [land] prepare runs in it. The record also keeps cut_paths, the paths as given (None: the
    whole zone), beside its expanded paths, so a widen re-expands them; the folder is added with
    them. With partners (ZONE or ZONE/REQUEST words, SPEC v5.5 §17 step 2) the folder sits on a merge of the zone's tip
    with each partner's side, and the record keeps the words under "partners", a landing set's member zones resolved
    to the set's own members (set_partners); a partner ccwuji refuses for a conflict raises JjError and makes no
    folder. Any exception from the add that leaves no folder puts the record back
    as it was before the cut, byte for byte and whole (_put_back), or leaves none, and is raised again.
    A goal and a done given are kept, as given, under "goal" and "done" (SPEC v5.5 §4 step 1). A ZONE/REQUEST word
    reaches ccwuji as ZONE/rwt-REQUEST (wuji_partner). The zone folder's add or widen and the request folder's add are
    each refused at once while ccwuji's folders lock is held, and after ccwuji's own ~10 s wait while its op-log lock
    is (wait=False), and called again with no deadline
    (ccwuji_folder_retry), so a cut beside another folder op waits for it, holding no codeteam lock, instead of
    failing. A retry finding the request folder already made (an earlier try's `folder request` ran and a later
    `need` met the lock) widens it to the record's paths instead of adding it again. Partners arrive resolved
    and checked; record the partner merge as both base and zone boundary. A feature child (SPEC v5.5 §17A step 2)
    gives its record's parent, dependencies and partners as feature, and its producers' ZONE@COMMIT words as sides: the
    folder sits on the merge of those commits, and its record gets no partner advisory."""
    ensure_ccwuji_repo(ports, team)
    zone_folder, bookmark = ensure_zone_folder(ports, team, zone, wait=True)
    path = team.root / "wo" / zone / wo
    ports.files.ensure_folder(path.parent)
    root_links(ports, team, path)
    base = out(ports, team.repo, "rev-parse", bookmark)
    rec = {"wo": wo, "zone": zone, "tree": str(path), "workspace": f"rwt-{wo}", "zone_folder": str(zone_folder),
           "bookmark": bookmark, "paths": zone_folder_paths(ports, team, zone, paths),
           "cut_paths": paths,
           "cut": now(ports), "base": base, "zone_boundary": base}
    if partners:
        rec["partners"] = partners
        if advisories := partner_advisories(ports, team, zone, wo, partners):
            rec["partner_advisories"] = advisories
    rec.update(feature or {})
    rec.update({key: value for key, value in (("goal", goal), ("done", done)) if value is not None})
    record = team.wo_file(wo)
    prior = ports.files.read_bytes(record) if ports.files.exists(record) else None
    team.save_wo(rec)
    merged = sides or [ports.wuji_partner(word) for word in partners or []]
    revisions = [bookmark, *merged] if merged else bookmark

    def attempt() -> None:
        if ports.files.exists(path):
            ports.history.widen_folder(path, rec["paths"], wait=False)
        else:
            ports.history.add_request_folder(team.repo, zone_folder, path, rec["workspace"], revisions, rec["paths"],
                                             wait=False)

    try:
        ccwuji_folder_retry(ports, attempt, f"wo-cut {wo}")
    except BaseException:
        if not ports.files.exists(path):
            _put_back(ports, record, prior)
        raise
    for line in rec.get("partner_advisories", []):
        ports.emit(f"wo-cut {wo}: {line}", file=ports.stderr())
    if merged and (merge := ports.wuji_base(path)):
        rec["base"] = rec["zone_boundary"] = merge
        team.save_wo(rec)
    clone_build_output(ports, zone_folder, path)
    prepare(ports, team, path)
    index_folder_later(ports, path)
    ports.exclude(ports.build_dirs(path))
    _, refused = link_team_skills(ports, path, team.root / "team" / "claude" / "skills")
    if refused:
        print(f"team skills not linked (the repo's .gitignore would show them): {', '.join(refused)}", file=sys.stderr)
    return path


def _put_back(ports: LandingPorts, record: Path, prior: bytes | None) -> None:
    """The record as it was before the cut: with prior bytes, written whole as save_record writes (a temporary file of
    this writer's own beside it, flushed to disk, then moved into place), so a reader finds the cut's record or the
    prior one; with none, the cut's record removed."""
    if prior is None:
        ports.files.remove(record, missing_ok=True)
        return
    ports.files.write_atomic(record, prior, durable=True)


# Where codeteam's tools build at a tree's root: swift-test-xcode's DerivedData; cargo-target, which codeteam-slot
# sets as CARGO_TARGET_DIR only in a CODETEAM_CARGO_TARGET=1 team.
CLONED_DIRS = ("DerivedData", "cargo-target")


def clone_build_output(ports: LandingPorts, zone_folder: Path, folder: Path) -> None:
    """Clone each of CLONED_DIRS that is a folder in zone_folder and absent in folder, with clonefile(2).

    clonefile never copies: it fails across volumes or where the volume cannot clone, which `cp -c` would answer with
    a full copy (man cp). So a folder's build output takes no new space until written, or the folder starts without
    it. A clone that fails is removed, quietly; without libc's clonefile nothing is cloned. When a clone succeeds,
    byte-identical files in folder (outside the build-output, VCS and node_modules folders source_mtimes skips) then
    take zone_folder's mtimes, so where zone_folder's own build is current, the cloned output is not older than them.
    """
    cloned = False
    for name in CLONED_DIRS:
        src, dst = zone_folder / name, folder / name
        if not ports.files.is_dir(src) or ports.files.exists(dst):
            continue
        if ports.files.clone_tree(src, dst):
            cloned = True
    if cloned:
        ports.source_mtimes(zone_folder, folder)
