# cut_publish_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cut_publish_stamp(team: Team, folder: Path, cfg: Path, target: str, name: str, take: list[dict]) -> str | None:
    """The docs stamp for the publish at target as a jj change landed on integration with G6's own land (SPEC v5.5 §8
    step 4); returns the stamp commit, or None when the stamp changes nothing. The stamp is written in a full jj
    folder of its own on integration, team.root/stamps/<name>, by the v5.4 writers, then the [land.docs] after step;
    folder is the integration folder the merge is made in. Its description ends with MADE_BY, as the tool's other cuts
    do, and no review is asked for it; the next G8 carries it to the base. Run under land's own Lock, as G6's land is.
    A failing after step or a merge that does not land raises StampFailed; any failure after the add and before landing
    abandons the stamp commit before the folder is removed. The stamp folder is always removed, also after a failed
    add."""
    tree = team.root / "stamps" / name
    tree.parent.mkdir(parents=True, exist_ok=True)      # jj makes the workspace folder, never its parent
    try:
        codeteam_jj.add_zone_folder(team.repo, tree, name, team.integration, ["."], config=cfg)
        try:
            commit = _stamp_commit(team, tree, cfg, target, take)
            if commit is None:
                return None
            landing = codeteam_jj.land(team.repo, folder, team.integration, commit, f"land {name} (docs stamp)",
                                       config=cfg)
            if not landing.landed:
                raise StampFailed(f"{name} did not land on {team.integration}: conflicts in "
                                  f"{', '.join(landing.conflicts)}")
        except BaseException:
            try:
                codeteam_jj._jj(["abandon", "@"], tree, cfg, None)
            except BaseException:       # the stamp's own failure is the one to report
                pass
            raise
        record_positions(team, {f"refs/heads/{team.integration}": landing.position}, "docs-stamp")
        print(f"docs stamp {name} on {team.integration} at {landing.position}")
        return commit
    finally:
        codeteam_jj.remove_folder(team.repo, name, config=cfg)


def _stamp_commit(team: Team, tree: Path, cfg: Path, target: str, take: list[dict]) -> str | None:
    """Write the stamp into tree, run the after step and describe the working-copy commit; its commit ID, or None
    when nothing changed."""
    levels, groups = stamp_levels(take)
    targets = document_targets(team, tree, levels, target)
    align_doc_targets(tree, targets, groups)
    logs = write_stamp_documents(tree, take, targets)
    write_stamp_changelogs(team, tree, logs)
    after = (team.cfg.get("docs") or {}).get("after")
    if after:
        # Staged first, as write_stamp_commit does: an after step that works from tracked files (moot's
        # `make public-docs`) must see the changelog files this stamp creates.
        git(tree, "add", "-A")
        done = subprocess.run(after, shell=True, cwd=tree, env=team_env(team), capture_output=True, text=True)
        if done.returncode:
            raise StampFailed(f"[land.docs] after `{after}` exited {done.returncode}:\n{stamp_step_output(done)}\n"
                              f"{stamp_sources(team, logs)}")
    if codeteam_jj._log(tree, "@", 'if(empty, "empty", "changed")', cfg, None).strip() == "empty":
        return None
    codeteam_jj._jj(["describe", "-m", f"docs: versions, dates and changelog entries for publish {target[:10]} "
                     f"({len(take)} squash{'es' if len(take) != 1 else ''})\n\n{MADE_BY}"], tree, cfg, None)
    return codeteam_jj._log(tree, "@", "commit_id", cfg, None).strip()
