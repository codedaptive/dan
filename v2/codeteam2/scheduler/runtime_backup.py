"""Runtime.backup: the team's branches pushed to the mirror's remote, then v1's branch sweep, in one job."""
import datetime as dt
import os


# The mirror's one background job: the push (when there are branches), then v1's branch sweep (when CT_MANIFEST is
# set), whatever the push answered. $0 is a label; the refspecs are the arguments; CT_REPO, CT_REMOTE, CT_V1 and
# CT_MANIFEST come in the environment. A branch gone since the list was made (a landing deleted it) is dropped
# first: one missing source refspec fails the whole push (moot, 2026-11-14 06:04: docs-stamp-5218f2eb2d, and none of
# 98 went). When the push of two or more branches fails, each is pushed on its own, so a branch the repo's pre-push
# hook refuses holds back only itself (moot, 2026-11-16 09:05-13:05: the hook refused one branch, and five hourly
# pushes of about 99 went nowhere). Each refused one is named in backup.log.
PUSH_THEN_SWEEP = ('n=$#; while [ "$n" -gt 0 ]; do r=$1; shift; n=$((n - 1)); '
                   'if git -C "$CT_REPO" rev-parse -q --verify "${r%%:*}" >/dev/null; then set -- "$@" "$r"; fi; '
                   'done; '
                   'if [ "$#" -gt 0 ] && ! git -C "$CT_REPO" push --force "$CT_REMOTE" "$@" && [ "$#" -gt 1 ]; then '
                   'echo "backup: the push of $# branches failed; pushing each on its own"; '
                   'for r in "$@"; do git -C "$CT_REPO" push --force "$CT_REMOTE" "$r" '
                   '|| echo "backup: not pushed: ${r%%:*}"; done; fi; '
                   'if [ -n "$CT_MANIFEST" ]; then exec "$CT_V1" sweep-branches "$CT_MANIFEST"; fi')


def _mirror_remote(t) -> str:
    """The manifest's mirror remote: "" (off) under local_only or mirror_remote = "", origin when mirror_remote
    is absent."""
    m = getattr(t, "m", None) or {}
    return "" if m.get("local_only") else m.get("mirror_remote", "origin")


def _pushable(self, t, remote: str) -> bool:
    """A named remote of the repo, or else a URL or path (it holds ':' or '/'), pushed as given. Any other name
    is not a remote: one log line, and no push."""
    from ..team import v1
    named = v1.git(str(t.repo), "remote", "get-url", remote, check=False).returncode == 0
    if named or ":" in remote or "/" in remote:
        return True
    self.log(f"mirror: no remote named {remote}; nothing pushed")
    return False


def backup(self, st, now):
    """Every mirror_min (60), push the team's branches to the mirror's remote in one background push, so each
    coordinator's commits are off the machine within the hour even when no codeteam command moved them.
    The remote is the manifest's mirror_remote (origin when absent); none under local_only, mirror_remote = "",
    mirror_min 0 or a name the repo has no remote for. Force: the machine is the source of truth.
    Under [land] v55 every branch goes to refs/backup/<branch> on the remote, never refs/heads: a remote's
    fetch refspec maps refs/heads/* only, so the push writes no remote-tracking ref into the team's
    folders (S-23). Restore with `git fetch <remote> 'refs/backup/*:refs/heads/restored/*'`.
    After the push, the same job runs v1's `sweep-branches`, which deletes landed branches here and on the remote.
    The loop sweeps for a v2 team in place of cron's `sweep`, so the job sweeps whether or not it pushes, hourly
    when the push is off. It sweeps only when the manifest sits in the teams/ folder of the checkout running the
    loop (CT_HOME/teams, decided by the file's location); a loop run from another checkout leaves that team's
    branches to its own checkout's sweep."""
    every = getattr(self.team, "mirror_min", 0)
    t = getattr(self.team, "t", None)
    try:
        from pathlib import Path
        from ..team import v1, CT_HOME
        manifest = getattr(self.team, "manifest", None)
        sweep = bool(t and manifest) and Path(manifest).parent == CT_HOME / "teams"
        remote = _mirror_remote(t) if t else ""
        push = bool(t and every and remote)
        if not sweep and not push:
            return
        # S-23; a team record with no manifest (the job tests' fakes) is not v5.5.
        target = "refs/backup" if getattr(t, "m", None) and v1.land_v55(t) else "refs/heads"
        meta = st.setdefault("_backup", {})
        if now - (meta.get("at") or 0) < (every or 60) * 60:
            return
        meta["at"] = now
        push = push and _pushable(self, t, remote)
        branches = self.backup_branches() if push else []
        if not branches and not sweep:
            return
        import subprocess
        then = ", then sweep-branches" if sweep else ""
        logf = open(self.team.dir / "backup.log", "a")
        logf.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} push {len(branches)} branch(es){then}\n")
        logf.flush()
        env = {**os.environ, "CT_REPO": str(t.repo), "CT_REMOTE": remote if push else "",
               "CT_V1": str(CT_HOME / "bin" / "codeteam"),
               "CT_MANIFEST": str(self.team.manifest) if sweep else ""}
        subprocess.Popen(["/bin/sh", "-c", self.PUSH_THEN_SWEEP, "backup",
                          *[f"refs/heads/{b}:{target}/{b}" for b in branches]], env=env,
                         stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        self.log(f"mirror: pushing {len(branches)} branch(es) to {remote}{then}, in the background "
                 f"(team/v2/backup.log)")
    except Exception as e:      # a backup must never stop the loop
        self.log(f"backup skipped: {type(e).__name__}: {e}")
