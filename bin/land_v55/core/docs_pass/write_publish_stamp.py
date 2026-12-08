# write_publish_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def write_publish_stamp(team: Team, tree: Path, target: str, take: list[dict], stage: Callable[[], None]) -> None:
    """Write the docs stamp for take into tree with the v5.4 writers, the documents' versions measured from target,
    then run the [land.docs] after step there. stage() runs first, so an after step that works from tracked files
    (moot's `make public-docs`) sees the changelog files this stamp creates; the jj stamp stages everything, the
    ccwuji stamp only its own paths. A failing after step raises StampFailed with its output and the stamp's
    sources."""
    levels, groups = stamp_levels(take)
    targets = document_targets(team, tree, levels, target)
    align_doc_targets(tree, targets, groups)
    logs = write_stamp_documents(tree, take, targets)
    write_stamp_changelogs(team, tree, logs)
    after = (team.cfg.get("docs") or {}).get("after")
    if not after:
        return
    stage()
    done = subprocess.run(after, shell=True, cwd=tree, env=team_env(team), capture_output=True, text=True)
    if done.returncode:
        raise StampFailed(f"[land.docs] after `{after}` exited {done.returncode}:\n{stamp_step_output(done)}\n"
                          f"{stamp_sources(team, logs)}")
