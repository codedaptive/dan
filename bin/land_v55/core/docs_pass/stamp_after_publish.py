# stamp_after_publish: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_after_publish(team: Team, rec: dict, folder: Path, cfg: Path, target: str) -> str | None:
    """After G8 on a v5.5 team with [land.docs] enabled (SPEC v5.5 §8 step 4, the docs stamp): one stamp covering
    every published squash no stamp on the base covers (owed_published), so the first one after the switch catches
    up every squash since. Returns its name, docs-stamp-<target[:10]>, or None when there is no cut: not v5.5, docs
    off, a batch member before the last (rec's position is its own merge, not target; the last member's stamp covers
    it), nothing owed, or nothing to change. Owed rows with no governed document to stamp, or a stamp that changes
    nothing, are settled with commit null. A cut that lands appends its STAMPS_FILE record, {time, name, commit,
    made_by, covers}; one that fails raises (StampFailed, a JjError, ...) and records nothing, so the next G8 owes the
    same rows. publish_landing logs the failure and the publish stands. Under [land] history "ccwuji" StampFailed is
    raised before anything is written."""
    if not (team.v55 and (team.cfg.get("docs") or {}).get("enabled")):
        return None
    if rec.get("position") and rec["position"] != target:
        return None
    if codeteam_jj.history() == "ccwuji":
        raise StampFailed("docs stamp not built for history ccwuji")
    owed = owed_published(team, target)
    if not owed:
        return None
    name = f"docs-stamp-{target[:10]}"
    take = published_doc_rows(team, owed, target)
    commit = cut_publish_stamp(team, folder, cfg, target, name, take) if take else None
    with (team.dir / STAMPS_FILE).open("a") as log:
        log.write(json.dumps({"time": now(), "name": name, "commit": commit, "made_by": "codeteam-land",
                              "covers": [row["change_id"] for row in owed]}) + "\n")
    return name if commit else None
