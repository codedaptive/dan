# restart_targets: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_program_modules.program_modules this file uses.
import codeteam_program_modules


def restart_targets(files: Iterable[str], root: Path = HERE.parent) -> dict[str, bool]:
    """What a promote that changed files must restart. The runners and the build queue restart when their program or a
    share/ module it imports changed, as root's own import lines say (D558: the hand-kept lists missed codeteam_tm,
    D552's codeteam_finding_holds and D555's build-queue modules). Import lines miss what is loaded by path, so those
    files are matched by prefix: bin/land_v55/, share/codeteam_jj_*, share/lane_walls* and share/lane_path_matches.py
    for the runners, bin/buildq/ for the queue, share/codeteam_launchd_* for the loops."""
    files = set(files)
    # bin/codeteam binds bin/land_v55/session/ at import, and the v2 loops load bin/codeteam. Once the shared lane's
    # split lands, share/codeteam_launchd.py is a facade over share/codeteam_launchd_* pieces, so a change to one piece
    # restarts the loops too; until then the prefix matches no file. The session doors import lane_walls only inside
    # `codeteam push-up`, a process of its own, so the loops never load it and share/lane_walls* is not a loops target.
    return {"loops": bool(files & {"bin/codeteam", "share/codeteam_launchd.py",
                                   "share/codeteam_detached_wo_branches.py"}) or
                     any(path.startswith(("v2/codeteam2/", "v2/bin/", "bin/land_v55/session/",
                                          "share/codeteam_launchd_")) for path in files),
            # bin/land_v55/ is loaded with importlib, and share/codeteam_jj.py loads its codeteam_jj_* pieces by path,
            # not by import lines. program_modules follows codeteam_* names only, so it also misses lane_walls (imported
            # at run time by core/docs_pass/guard_walls.py, which core/queue/outside_walls.py calls; it loads its
            # lane_walls_* pieces by path) and lane_path_matches (imported by the entry, in_scope and touches_zone).
            "runners": bool(files & codeteam_program_modules.program_modules(root, "bin/codeteam-land")) or
                       any(path.startswith(("bin/land_v55/", "share/codeteam_jj_", "share/lane_walls",
                                            "share/lane_path_matches.py")) for path in files),
            # bin/buildq/ holds bin/codeteam-buildq's package once the build queue's split lands; matched by prefix, as
            # bin/land_v55/ is above, since program_modules reads import lines only.
            "buildq": bool(files & codeteam_program_modules.program_modules(root, "bin/codeteam-buildq")) or
                      any(path.startswith("bin/buildq/") for path in files)}
