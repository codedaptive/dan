"""Runtime.backup: the team's branches pushed to the mirror's remote, then v1's branch sweep, in one job."""
from dan.model.errors import GitError
from dan.team.constants import CT_HOME
from dan.timefmt.stamp import Stamp, stamp


def _mirror_remote(t) -> str:
    """The manifest's mirror remote: "" (off) under local_only or mirror_remote = "", origin when mirror_remote
    is absent."""
    m = getattr(t, "m", None) or {}
    return "" if m.get("local_only") else m.get("mirror_remote", "origin")


def _pushable(self, t, remote: str) -> bool:
    """A named remote of the repo, or else a URL or path (it holds ':' or '/'), pushed as given. Any other name
    is not a remote: one log line, and no push."""
    try:
        named = self.ports.session_git.has_remote(str(t.repo), remote)
    except GitError:
        named = False
    if named or ":" in remote or "/" in remote:
        return True
    self.log(f"mirror: no remote named {remote}; nothing pushed")
    return False


def backup(self, st, now):
    """Every mirror_min (60), push the team's branches to the mirror's remote in one background push, so each
    coordinator's commits are off the machine within the hour even when no codeteam command moved them.
    The remote is the manifest's mirror_remote (origin when absent); none under local_only, mirror_remote = "",
    mirror_min 0 or a name the repo has no remote for. Force: the machine is the source of truth.
    Every branch goes to refs/backup/<branch> on the remote, never refs/heads: a remote's
    fetch refspec maps refs/heads/* only, so the push writes no remote-tracking ref into the team's
    folders (S-23). Restore with `git fetch <remote> 'refs/backup/*:refs/heads/restored/*'`.
    After the push, the same job runs v1's `sweep-branches`, which deletes landed branches here and on the remote.
    The loop sweeps for a v2 team in place of cron's `sweep`, so the job sweeps whether or not it pushes, hourly
    when the push is off."""
    every = getattr(self.team, "mirror_min", 0)
    t = getattr(self.team, "mirror", None)
    try:
        manifest = getattr(self.team, "manifest", None)
        sweep = bool(t and manifest)
        remote = _mirror_remote(t) if t else ""
        push = bool(t and every and remote)
        if not sweep and not push:
            return
        meta = st.setdefault("_backup", {})
        if now - (meta.get("at") or 0) < (every or 60) * 60:
            return
        meta["at"] = now
        push = push and _pushable(self, t, remote)
        branches = self.backup_branches() if push else []
        if not branches and not sweep:
            return
        then = ", then sweep-branches" if sweep else ""
        logf = self.team.dir / "backup.log"
        self.files.append(logf, f"{stamp(self.clock.now(), Stamp.LOG)} push {len(branches)} branch(es){then}\n")
        env = {**self.ports.child_env(), "CT_REPO": str(t.repo), "CT_REMOTE": remote if push else "",
               "CT_V1": str(CT_HOME / "bin" / "codeteam"),
               "CT_MANIFEST": str(self.team.manifest) if sweep else ""}
        refs = [f"refs/heads/{b}:refs/backup/{b}" for b in branches]
        self.ports.proc.spawn_detached(["/bin/sh", "-c", self.ports.mirror_script, "backup", *refs], env=env, log=str(logf))
        self.log(f"mirror: pushing {len(branches)} branch(es) to {remote}{then}, in the background "
                 f"(team/v2/backup.log)")
    except Exception as e:
        self.log(f"backup skipped: {type(e).__name__}: {e}")
