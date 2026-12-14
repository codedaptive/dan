# restart_targets: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_program_modules.program_modules this file uses.
import codeteam_program_modules


def buildq_restart_files(files, runs):
    """Names in diff order, including queue code outside the share import graph."""
    return [path for path in files if path in runs or path.startswith("bin/buildq/")
            or (path.startswith("lib/dan/buildq/") and path.endswith(".py"))]


def restart_targets(files: Iterable[str], root: Path = HERE.parent) -> dict[str, bool]:
    """What a promote that changed files must restart. The runners and the build queue restart when their program or a
    share/ module it imports changed, as root's own import lines say (D558: the hand-kept lists missed codeteam_tm,
    D552's codeteam_finding_holds and D555's build-queue modules). Import lines miss what is loaded by path, so those
    files are matched by prefix: bin/land_v55/ and share/codeteam_jj_* for the runners, bin/buildq/ for the queue,
    share/codeteam_launchd_* and share/codeteam_runner_jobs.py for the loops. The runners also match share/lane_* by
    prefix, since program_modules follows codeteam_* names only."""
    files = set(files)
    # All three long-lived programs share lib/dan. program_modules follows only the old share/ names.
    if any(path.startswith("lib/dan/") and path.endswith(".py")
           and not path.startswith(("lib/dan/testing/", "lib/dan/layers")) for path in files):
        return {"loops": True, "runners": True, "buildq": True}
    # bin/codeteam binds bin/land_v55/session/ at import, and the v2 loops load bin/codeteam. share/codeteam_launchd.py
    # is a facade over share/codeteam_launchd_* pieces, which the prefix matches, and it loads
    # share/codeteam_runner_jobs.py by path, so a change to either restarts the loops too. The session doors import
    # lane_walls only inside `codeteam push-up`, a process of its own, so the loops never load it and
    # share/lane_walls* is not a loops target.
    return {"loops": bool(files & {"bin/codeteam", "share/codeteam_launchd.py", "share/codeteam_runner_jobs.py",
                                   "share/codeteam_detached_wo_branches.py"}) or
                     any(path.startswith(("v2/codeteam2/", "v2/bin/", "bin/land_v55/session/",
                                          "share/codeteam_launchd_")) for path in files),
            # bin/land_v55/ is loaded with importlib, and share/codeteam_jj.py loads its codeteam_jj_* pieces by path,
            # not by import lines. program_modules follows codeteam_* names only, so it misses the share/lane_* modules
            # the runners load; they are matched by prefix.
            "runners": bool(files & codeteam_program_modules.program_modules(root, "bin/codeteam-land")) or
                       any(path.startswith(("bin/land_v55/", "share/codeteam_jj_", "share/lane_"))
                           for path in files),
            "buildq": bool(buildq_restart_files(
                files, codeteam_program_modules.program_modules(root, "bin/codeteam-buildq")))}
