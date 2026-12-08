from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rebuild_landed_docs(team: Team, rec: dict, folder: Path, cfg: Path) -> None:
    """Run the [land.docs] after step in the integration folder (folder) before G7 judges the landed tip, so the
    generated files it rebuilds (moot's `make public-docs` twins in docs/_public) match the documents the landing
    changed. Only on a v5.5 team with [land.docs] enabled and `after` set, and not under history "ccwuji".

    After G6's land the folder's @ is an empty change on integration's tip (codeteam_jj.land ends with `jj new`), so
    the step's output sits in that working copy for G7 and nothing lands: integration's bookmark, the recorded
    positions and rec's positions do not move (SPEC v5.5 §8: G6 merges only the squashes, the jj docs stamp lands
    after G8; under ccwuji it is made in the landing, and this step does not run).
    The step is staged first, as the docs stamp's is, so an after step that works from tracked files sees
    every file. The paths @ then changes are kept, sorted, as rec["docs_rebuilt"] for land-verdict to restore
    (drop_docs_rebuild); nothing is set when it changes none. The caller saves rec.

    A failing after step prints `docs rebuild: [land.docs] after `<after>` exited <n>; G7 judges the tip as landed`
    and its output tail (stamp_step_output), and the paths it left changed are still kept. An OSError from the
    staging or the step's launch prints `docs rebuild: <error>; G7 judges the tip as landed` and the changed paths are
    still kept. A jj error, or an OSError, from the jj diff read prints one `docs rebuild: <error>` line and sets
    rec["docs_rebuilt"] to "all", so land-verdict restores the whole of @ (the step may have written files the failed
    read could not name). Neither a failing step, an OSError nor a jj error raises, except from the history read in
    the guard, which fails only on a manifest the landing has already read."""
    docs = team.cfg.get("docs") or {}
    after = docs.get("after")
    if not (team.v55 and docs.get("enabled") and after) or host.codeteam_jj.history() == "ccwuji":
        return
    try:
        host.git(folder, "add", "-A", check=False)
        done = host.subprocess.run(after, shell=True, cwd=folder, env=host.team_env(team), capture_output=True,
                                   text=True)
    except OSError as error:        # raised here, it would leave integration landed with no LANDING_FILE record
        print(f"docs rebuild: {error}; G7 judges the tip as landed")
    else:
        if done.returncode:
            print(f"docs rebuild: [land.docs] after `{after}` exited {done.returncode}; G7 judges the tip as landed")
            print(host.stamp_step_output(done))
    try:
        changed = host.codeteam_jj._jj(["diff", "-r", "@", "--name-only"], folder, cfg, None).stdout.split("\n")
    except (host.codeteam_jj.JjError, OSError) as error:
        print(f"docs rebuild: {error}")
        rec["docs_rebuilt"] = "all"
        return
    paths = sorted(path for path in changed if path)
    if paths:
        rec["docs_rebuilt"] = paths
