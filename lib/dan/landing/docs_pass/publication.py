import json
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from dan.landing.api_delta.declarations import api_range_delta
from dan.landing.docs_pass.assessment import judged_docs, stated_levels, zone_docs
from dan.landing.docs_pass.changelogs import (
    write_stamp_changelogs,
    write_stamp_documents,
)
from dan.landing.docs_pass.targets import (
    align_doc_targets,
    document_targets,
    run_after,
    stamp_levels,
)
from dan.landing.land_files import STAMPS_FILE
from dan.landing.positions.guard import record_positions
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import MADE_BY, git, now, out
from dan.landing.shared.literal_git import literal_git
from dan.model.errors import GitError
from dan.paths.new_stored_names import NEW_STORED
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def owed_published(ports: LandingPorts, team: Team, target: str) -> list[dict]:
    """PUBLISHED_FILE's rows that no docs stamp on target covers, in file order. A STAMPS_FILE record covers the
    change IDs it lists when it settled them with no commit, or when its commit is in target's ancestry: a stamp that
    a reset dropped from integration never reached the base, so its rows are owed again. An ancestry git cannot
    answer (a pruned commit) counts as not on target."""
    path = team.dir / STAMPS_FILE
    records = (
        [json.loads(line) for line in ports.files.read_text(path).splitlines() if line.strip()]
        if is_file(path, ports=ports)
        else []
    )
    covered = {
        change
        for record in records
        if record["commit"] is None
        or git(ports, team.repo, "merge-base", "--is-ancestor", record["commit"], target, check=False).returncode == 0
        for change in record["covers"]
    }
    return [row for row in published_rows(ports, team) if row["change_id"] not in covered]


def published_doc_rows(ports: LandingPorts, team: Team, rows: list[dict], target: str) -> list[dict]:
    """The rows, shaped as docs-pending rows ({time, wo, zone, hash, docs, together, entry}), of the published rows
    whose squash owes governed documents, in rows' order. A row's squash commit is its `landed`; a row written before
    `landed` was recorded is found by the subject its land gave the merge (land_under_zit_lock) on target's
    first-parent history, and one not found owes nothing (one stderr line). The levels are the squash's Doc-Level lines
    (stated_levels over landed^1..landed), else v5.1 §7's judgement (judged_docs). The published row holds no api
    record, so the api level comes from the squash's own range (api_range_delta); a delta that cannot be read is
    empty with an "error" key and never stops the stamp. The entry is the squash's subject: a land puts the squash
    commit itself on integration (no merge), so it is landed's own."""
    merges, pairs, owed = None, {}, []
    for row in rows:
        landed = row.get("landed")
        if not landed:
            merges = _land_merges(ports, team, target) if merges is None else merges
            landed = merges.get(f"land {row['change_id']} (zone/{row['zone']})")
        if not landed:
            ports.emit(
                f"docs stamp: no land merge of {row['change_id']} on {target[:10]}; it owes no documents",
                file=ports.stderr(),
            )
            continue
        prev = out(ports, team.repo, "rev-parse", f"{landed}^1")
        files = [f for f in out(ports, team.repo, "diff", "--name-only", prev, landed).splitlines() if f]
        if row["zone"] not in pairs:
            pairs[row["zone"]] = zone_docs(ports, team, team.repo, row["zone"])
        per, general = stated_levels(ports, team, prev, landed)
        try:
            api = api_range_delta(ports, team, row["zone"], prev, landed)
        except Exception as e:  # informational, as queue_notices treats api_delta: never stops the stamp
            api = {"removed": [], "changed": [], "added": [], "error": f"{type(e).__name__}: {e}"}
        docs, together = judged_docs(ports, team, prev, landed, files, pairs[row["zone"]], per, general, api)
        if docs:
            owed.append(
                {
                    "time": row["time"],
                    "wo": row["change_id"],
                    "zone": row["zone"],
                    "hash": landed,
                    "docs": docs,
                    "together": together,
                    "entry": out(ports, team.repo, "log", "-1", "--format=%s", landed),
                }
            )
    return owed


def _land_merges(ports: LandingPorts, team: Team, target: str) -> dict:
    """{subject: commit} of the merges on target's first-parent history; the newest wins a repeated subject."""
    merges = {}
    for line in out(ports, team.repo, "log", "--first-parent", "--merges", "--format=%H %s", target).splitlines():
        commit, _, subject = line.partition(" ")
        merges.setdefault(subject, commit)
    return merges


def write_publish_stamp(
    ports: LandingPorts, team: Team, tree: Path, target: str, take: list[dict], stage: Callable[[], None]
) -> None:
    """Write the docs stamp for take into tree with the v5.4 writers, the documents' versions measured from target,
    then run the [land.docs] after step there. stage() runs first, so an after step that works from tracked files
    (moot's `make public-docs`) sees the changelog files this stamp creates; stamp_in_landing's stage() stages only
    the stamp's own paths. A failing after step raises StampFailed with its output and the stamp's
    sources."""
    levels, groups = stamp_levels(take)
    targets = document_targets(ports, team, tree, levels, target)
    align_doc_targets(ports, tree, targets, groups)
    logs = write_stamp_documents(ports, tree, take, targets)
    write_stamp_changelogs(ports, team, tree, logs)
    run_after(ports, team, tree, logs, stage)


_COVERS_KEY = "Docs-Stamp-Covers"  # the stamp commit's trailer: the change IDs it stamped


def stamp_in_landing(ports: LandingPorts, team: Team, rec: dict, folder: Path) -> str | None:
    """The docs stamp on a v5.5 team with [land.docs] enabled (SPEC v5.5 §8 step 4): made
    in the landing, after G6 has landed rec and before G7 or a publish without G7, so G7 tests it with the batch.
    One stamp, docs-stamp-<rec's position[:10]>, covers every published squash no stamp on rec's base covers
    (owed_published). It is written into folder, the integration folder, and only the paths it adds to folder's
    `git status` (build output already there stays out) are committed onto integration with `ccwuji commit-files`
    (ports.commit_files), message ending with a `Docs-Stamp-Covers:` trailer naming the owed change IDs, then
    MADE_BY; integration's new tip is recorded as this tool's position. Then the STAMPS_FILE record {time, name,
    commit, made_by, covers} is appended, commit null when nothing was taken or changed. Owed rows a covers trailer in
    rec's base's history names are not owed: a stamp that committed is never made again while its commit stays in
    the base's history, even when recording the position or appending its STAMPS row failed. No stamp is made when
    integration's history since rec's base already holds a commit with such a trailer: that is the landing's own
    stamp, and an add to the landed batch (§8, "Adding to a landed batch") makes none unless that stamp failed.
    Returns the name when a commit was made, else None; also None, running nothing, on a team not v5.5 or with docs off,
    and when nothing is owed. Any failure is never raised: the error is logged in team.log as `docs_stamp_error`
    and printed, and None is returned. A failure before the commit puts the stamp's paths back in folder, records
    nothing and leaves integration unmoved, so the next landing owes the same rows. A failure after it (recording
    the position, appending the STAMPS row) leaves the commit on integration, and its trailer covers those rows."""
    if not (team.v55 and (team.cfg.get("docs") or {}).get("enabled")):
        return None
    before = None
    try:
        if _stamped_on(ports, team, f"{rec['base']}..refs/heads/{team.integration}"):
            return None
        stamped = _stamped_on(ports, team, rec["base"])
        owed = [row for row in owed_published(ports, team, rec["base"]) if row["change_id"] not in stamped]
        if not owed:
            return None
        name = f"docs-stamp-{rec['position'][:10]}"
        take = published_doc_rows(ports, team, owed, rec["base"])
        before = _changed(ports, folder)
        covers = [row["change_id"] for row in owed]
        commit = _commit(ports, team, rec, folder, name, take, before, covers) if take else None
        ports.files.append(
            (team.dir / STAMPS_FILE),
            json.dumps(
                {"time": now(ports), "name": name, "commit": commit, "made_by": NEW_STORED.made_by, "covers": covers}
            )
            + "\n",
        )
    except (Exception, SystemExit) as e:  # git's die() exits; the landing goes on either way
        if before is not None:
            _put_back(ports, folder, _changed(ports, folder) - before)
        team.log(
            {"time": now(ports), "change_id": rec.get("change_id"), "docs_stamp_error": f"{type(e).__name__}: {e}"}
        )
        ports.emit(f"docs stamp: {e}")
        return None
    return name if commit else None


def _stamped_on(ports: LandingPorts, team: Team, revisions: str) -> set[str]:
    """The change IDs the Docs-Stamp-Covers trailers of the commits git log lists for revisions name."""
    return set(
        out(
            ports,
            team.repo,
            "log",
            "--fixed-strings",
            f"--grep={_COVERS_KEY}: ",
            f"--format=%(trailers:key={_COVERS_KEY},valueonly,unfold)",
            revisions,
        ).split()
    )


def _commit(
    ports: LandingPorts,
    team: Team,
    rec: dict,
    folder: Path,
    name: str,
    take: list[dict],
    before: set[str],
    covers: list[str],
) -> str | None:
    """Write the stamp, staging only its own paths before the after step, and commit the paths it changed; the new
    commit, or None when it changed nothing."""
    write_publish_stamp(
        ports, team, folder, rec["base"], take, lambda: _stage(ports, folder, _changed(ports, folder) - before)
    )
    paths = sorted(_changed(ports, folder) - before)
    if not paths:
        return None
    commit = ports.commit_files(
        folder,
        paths,
        f"docs: versions, dates and changelog entries for landing "
        f"{rec['position'][:10]} ({len(take)} squash{'es' if len(take) != 1 else ''})"
        f"\n\n{_COVERS_KEY}: {' '.join(covers)}\n{MADE_BY}",
    )
    position = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    record_positions(ports, team, {f"refs/heads/{team.integration}": position}, "docs-stamp")
    ports.emit(f"docs stamp {name} on {team.integration} at {position}")
    return commit


def _stage(ports: LandingPorts, folder: Path, paths: set[str]) -> None:
    """Stage paths, and nothing else in folder."""
    if paths:
        literal_git(ports, folder, "add", "-A", "--", *sorted(paths))


def _changed(ports: LandingPorts, folder: Path) -> set[str]:
    """The paths folder's `git status` names, untracked files one by one, rename sources included."""
    fields = git(ports, folder, "status", "--porcelain", "-z", "--untracked-files=all", check=False).stdout.split("\0")
    paths, renamed = set(), False
    for field in fields:
        if renamed:
            paths.add(field)
            renamed = False
        elif field:
            paths.add(field[3:])
            renamed = field[0] in "RC"
    return paths


def _put_back(ports: LandingPorts, folder: Path, paths: set[str]) -> None:
    """Return paths to HEAD: unstage them, restore those HEAD holds and delete the others, file by file.
    Paths are read literally. When HEAD's tree cannot be read nothing is touched; no GitError is raised."""
    if not paths:
        return
    try:
        tracked = paths & ports.git_index.tree(str(folder), "HEAD").keys()
    except GitError:
        return
    if tracked:
        with suppress(GitError):
            literal_git(ports, folder, "restore", "--source=HEAD", "--staged", "--worktree", "--", *sorted(tracked))
    new = sorted(paths - tracked)
    if new:
        with suppress(GitError):
            literal_git(ports, folder, "rm", "-q", "--cached", "--ignore-unmatch", "--", *new)
    for path in new:
        ports.files.remove(folder / path, missing_ok=True)
