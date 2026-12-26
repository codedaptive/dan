"""Runtime.backup: v1's branch sweep, once an hour in a detached job."""
from dan.team.constants import CT_HOME
from dan.timefmt.stamp import Stamp, stamp


def backup(self, st, now):
    """Once an hour, start v1's `sweep-branches` for a team with a mirror and a manifest."""
    try:
        manifest = getattr(self.team, "manifest", None)
        if not (getattr(self.team, "mirror", None) and manifest):
            return
        meta = st.setdefault("_backup", {})
        if now - (meta.get("at") or 0) < 3600:
            return
        meta["at"] = now
        logf = self.team.dir / "backup.log"
        self.files.append(logf, f"{stamp(self.clock.now(), Stamp.LOG)} sweep-branches\n")
        env = {**self.ports.child_env(), "CT_V1": str(CT_HOME / "bin" / "codeteam"), "CT_MANIFEST": str(manifest)}
        self.ports.proc.spawn_detached(["/bin/sh", "-c", self.ports.mirror_script, "backup"], env=env, log=str(logf))
        self.log("sweep-branches started in the background (team/v2/backup.log)")
    except Exception as e:
        self.log(f"backup skipped: {type(e).__name__}: {e}")
