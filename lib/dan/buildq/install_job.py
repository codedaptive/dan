"""Publish the new plist only after every superseded label has retired."""

from dan.buildq.retire_old_jobs import retire_old_jobs
from dan.model.errors import InstallFailed


def install_job(ports, label, program, data):
    plist = ports.home / "Library" / "LaunchAgents" / f"{label}.plist"
    # SPEC-launchd-labels 3.2: the old-prefix job of this label is booted out whatever it runs, and every other
    # old-prefix job whose plist runs this checkout's runner, whatever its suffix; another checkout's suffixed job is
    # left alone. While any of them stays loaded the install is refused before any plist is written, so a plist
    # already in place (the running job's) is left as it is.
    loaded = retire_old_jobs(label, program, plist.parent, ports.launchd)
    if loaded is not None:
        raise InstallFailed(f"{label} not installed: {loaded} is still loaded after its bootout")
    # A new home has no LaunchAgents folder yet, and a new checkout no run folder; launchd cannot open a log in a
    # folder that does not exist, so the job would never start.
    ports.files.ensure_folder(plist.parent)
    ports.files.ensure_folder(ports.root / "run")
    ports.files.write_atomic(plist, data)
    # On a reason the new plist goes too, since RunAtLoad would load it at login (SPEC-launchd-labels 3.2).
    reason = ports.launchd.reinstall(label, plist).reason
    if reason is not None:
        ports.files.remove(plist, missing_ok=True)
        raise InstallFailed(f"{label} not installed: {reason}")
    return f"installed {label}"
