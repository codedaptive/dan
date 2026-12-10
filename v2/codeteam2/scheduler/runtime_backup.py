"""Runtime.backup: the team's branches pushed to GitHub, then v1's branch sweep, in one background job."""
import datetime as dt
import os


# The backup's one background job: the push (when there are branches), then v1's branch sweep (when CT_MANIFEST is
# set), whatever the push answered. $0 is a label; the refspecs are the arguments; CT_REPO, CT_V1 and CT_MANIFEST
# come in the environment. A branch gone since the list was made (a landing deleted it) is dropped first: one
# missing source refspec fails the whole push (moot, 2026-11-14 06:04: docs-stamp-5218f2eb2d, and none of 98 went).
# When the push of two or more branches fails, each is pushed on its own, so a branch the repo's pre-push hook
# refuses holds back only itself (moot, 2026-11-16 09:05-13:05: the hook refused one branch, and five hourly
# pushes of about 99 went nowhere). Each refused one is named in backup.log.
PUSH_THEN_SWEEP = ('n=$#; while [ "$n" -gt 0 ]; do r=$1; shift; n=$((n - 1)); '
                   'if git -C "$CT_REPO" rev-parse -q --verify "${r%%:*}" >/dev/null; then set -- "$@" "$r"; fi; '
                   'done; '
                   'if [ "$#" -gt 0 ] && ! git -C "$CT_REPO" push --force origin "$@" && [ "$#" -gt 1 ]; then '
                   'echo "backup: the push of $# branches failed; pushing each on its own"; '
                   'for r in "$@"; do git -C "$CT_REPO" push --force origin "$r" '
                   '|| echo "backup: not pushed: ${r%%:*}"; done; fi; '
                   'if [ -n "$CT_MANIFEST" ]; then exec "$CT_V1" sweep-branches "$CT_MANIFEST"; fi')


def backup(self, st, now):
    """Every backup_min (60), push the team's branches to GitHub in one background push, so each
    coordinator's commits are off the machine within the hour even when no codeteam command moved them
    (2026-10-27: 12 of moot's lane branches were 2 to 167 commits ahead of GitHub). v1's rules apply to the push:
    none when backup is off, backup_min is 0 or there is no origin; force (the machine is the source of truth).
    Under [land] v55 every branch goes to refs/backup/<branch> on the remote, never refs/heads: origin's
    fetch refspec maps refs/heads/* only, so the push writes no remote-tracking ref into the team's
    folders (S-23). Restore with `git fetch origin 'refs/backup/*:refs/heads/restored/*'`.
    After the push, the same job runs v1's `sweep-branches`, which deletes landed branches here and on GitHub.
    The loop can reach GitHub and cron cannot, so for a v2 team cron's `sweep` leaves branches to this job,
    and the job sweeps whether or not it pushes, hourly when the push is off: forge has backup = false,
    and cron's sweep would have skipped it while this job returned before its sweep (Orc-Codeteam-jj #4286).
    The job sweeps only when the manifest sits in the teams/ folder of the checkout running the loop
    (CT_HOME/teams, decided by the file's location); a loop run from another checkout leaves that team's branches
    to its own checkout's sweep."""
    every = getattr(self.team, "backup_min", 0)
    t = getattr(self.team, "t", None)
    try:
        from pathlib import Path
        from ..team import v1, CT_HOME
        manifest = getattr(self.team, "manifest", None)
        sweep = bool(t and manifest) and Path(manifest).parent == CT_HOME / "teams"
        push = bool(t and every and getattr(t, "backup", False))
        if not sweep and not push:
            return
        # S-23; a team record with no manifest (the job tests' fakes) is not v5.5.
        target = "refs/backup" if getattr(t, "m", None) and v1.land_v55(t) else "refs/heads"
        meta = st.setdefault("_backup", {})
        if now - (meta.get("at") or 0) < (every or 60) * 60:
            return
        meta["at"] = now
        if push and v1.git(str(t.repo), "remote", "get-url", "origin", check=False).returncode:
            push = False
        branches = self.backup_branches() if push else []
        if not branches and not sweep:
            return
        import subprocess
        then = ", then sweep-branches" if sweep else ""
        logf = open(self.team.dir / "backup.log", "a")
        logf.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} push {len(branches)} branch(es){then}\n")
        logf.flush()
        env = {**os.environ, "CT_REPO": str(t.repo), "CT_V1": str(CT_HOME / "bin" / "codeteam"),
               "CT_MANIFEST": str(self.team.manifest) if sweep else ""}
        subprocess.Popen(["/bin/sh", "-c", self.PUSH_THEN_SWEEP, "backup",
                          *[f"refs/heads/{b}:{target}/{b}" for b in branches]], env=env,
                         stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        self.log(f"backup: pushing {len(branches)} branch(es) to GitHub{then}, in the background "
                 f"(team/v2/backup.log)")
    except Exception as e:      # a backup must never stop the loop
        self.log(f"backup skipped: {type(e).__name__}: {e}")
