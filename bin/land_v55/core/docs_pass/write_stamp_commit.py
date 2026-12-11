# write_stamp_commit: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def write_stamp_commit(team: Team, wo: str, h: str, take: list[dict], base_hash: str) -> str | None:
    rec = team.wo(wo)
    rec["made_by"] = "codeteam-land"
    team.save_wo(rec)
    tree = Path(rec["tree"])
    levels, groups = stamp_levels(take)
    targets = document_targets(team, tree, levels, base_hash, published_stamps(team, base_hash, h))
    align_doc_targets(tree, targets, groups)
    logs = write_stamp_documents(tree, take, targets)
    write_stamp_changelogs(team, tree, logs)
    rec["stamp_docs"] = sorted({*targets, *logs})
    team.save_wo(rec)
    after = (team.cfg.get("docs") or {}).get("after")
    if after:
        # Stage first: an after step that works from tracked files (moot's `make public-docs`) must see the
        # changelog files this stamp creates (Orc-Moot #3857: three new *_CHANGELOG.md had no docs/_public copy).
        git(tree, "add", "-A")
        done = subprocess.run(after, shell=True, cwd=tree, env=team_env(team), capture_output=True, text=True)
        if done.returncode:
            # Its refusal is the cause; the commit hook that would refuse next says less (moot #3882).
            raise StampFailed(f"[land.docs] after `{after}` exited {done.returncode}:\n{stamp_step_output(done)}\n"
                              f"{stamp_sources(team, logs)}")
    git(tree, "add", "-A")
    if not out(tree, "status", "--porcelain"):
        cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="nothing to stamp"))
        return None
    env = dict(os.environ, GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    done = git(tree, "commit", "-q", "-m", f"docs: versions, dates and changelog entries for promotion "
               f"{wo.removeprefix('docs-stamp-')} ({len(take)} work order{'s' if len(take) != 1 else ''})\n\n{MADE_BY}",
               env=env, check=False)
    if done.returncode:
        raise StampFailed(f"the stamp commit was refused (exit {done.returncode}):\n{stamp_step_output(done)}")
    return out(tree, "rev-parse", "HEAD")
