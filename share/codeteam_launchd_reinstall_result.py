"""ReinstallResult: whether reinstall reloaded a job, and why not, for codeteam_launchd.ReinstallResult."""

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


@host.dataclass(frozen=True)
class ReinstallResult:
    installed: bool
    reason: str | None = None
