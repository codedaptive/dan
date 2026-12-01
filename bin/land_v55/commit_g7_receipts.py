from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_g7_receipts(team: Team, rec: dict, folder: Path, cfg: Path) -> None:
    """G7's receipts commit on integration before G8 (SPEC-tatertot-stage5 §2 G7), at land-verdict pass on a ccjin
    team, under the landing lock, in place of land-verdict's own drop_docs_rebuild. First the integration folder's
    receipts are captured: each path under validation/jin/ that jj lists as changed in @, with its content on disk,
    or None when it is gone; and the paths outside validation/jin/ that @ changed, which stay out of the commit. The
    capture comes before drop_docs_rebuild, whose "all" restore would wipe the receipts from disk. Then G7's set is
    laid over the held G9 set (held_receipts; G7 wins on a path in both) and committed on integration as
    `receipts: G7` (commit_receipts, which puts the receipt paths of @ back first, so the change the folder leaves
    holds no receipt). A commit moves integration, so its new position is recorded (record_positions) for the next
    land-change's position guard, and the commit and the held paths it took go on rec under "g7_receipts", saved in
    LANDING_FILE: the publish drops the held set only when that record names held paths and only once base has moved
    (drop_taken_receipts), so a refused publish keeps it. Nothing to commit: no commit, no jj new and rec's
    "g7_receipts" left as it is. Each left-out path is printed, and a landed.log row names the landing's changes, the
    receipts commit (None without one) and the left-out paths."""
    receipts = _changed(folder, 'root:"validation/jin"', cfg)
    g7 = {path: (folder / path).read_bytes() if (folder / path).is_file() else None for path in receipts}
    left_out = _changed(folder, '~root:"validation/jin"', cfg)
    host.drop_docs_rebuild(rec, folder, cfg)
    held = host.held_receipts(team)
    commit = host.commit_receipts(folder, team.integration, "G7", {**held, **g7}, cfg)
    if commit:
        host.record_positions(team, {f"refs/heads/{team.integration}": commit}, "receipts: G7")
        rec["g7_receipts"] = {"commit": commit, "held": sorted(held)}
        host.save_record(team.dir / host.LANDING_FILE, rec)
        print(f"land-verdict: receipts: G7 {commit}")
    for path in left_out:
        print(f"land-verdict: left out of the receipts commit: {path}")
    team.log({"time": host.now(), "g7": [member["change_id"] for member in host.landing_members(rec)],
              "receipts": commit, "left_out": left_out})


def _changed(folder: Path, fileset: str, cfg: Path) -> list[str]:
    """The paths in fileset that the folder's @ changed, as jj lists them from the folder's root."""
    return host.codeteam_jj._jj(["diff", "-r", "@", "--name-only", fileset], folder, cfg, None).stdout.splitlines()
