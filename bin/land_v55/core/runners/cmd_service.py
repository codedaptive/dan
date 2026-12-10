# cmd_service: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports these too; the lines here let scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_runner_jobs.LABEL_PREFIX and OLD_LABEL_PREFIX and the codeteam_launchd helpers this file uses.
import codeteam_launchd
import codeteam_runner_jobs


def cmd_service(team: Team, a) -> None:
    """Install, remove or report the queue-run, recheck-run and validate-run launchd jobs.

    Install polls after each bootout and continues after reported failures, naming them and exiting non-zero. A job
    whose reinstall is refused or whose load fails has a plist this install created removed, and one it overwrote
    given its old bytes back, so no new job is left. Status and remove also find a job still under the old label
    prefix; status prefers the com.codeteam job when it is installed, and remove finds the old job by its plist's
    Label as install does. All restart on exit and idle while the team is halted; Stage 7 restart requests exit
    between whole stage jobs.
    """
    uid = os.getuid()
    failed = []
    for label, subcommand, path, log in service_jobs(team):
        if a.action == "install":
            if not _install_job(team, label, subcommand, path, log, uid):
                failed.append(label)
        elif a.action == "remove":
            _remove_job(label, path, uid)
        else:
            _job_status(team, label, path, uid)
    if failed:
        die(f"service install: {len(failed)} job(s) not installed: {', '.join(failed)}", 1)


def _old_label(label: str) -> str:
    return codeteam_runner_jobs.OLD_LABEL_PREFIX + label.removeprefix(codeteam_runner_jobs.LABEL_PREFIX)


def _install_job(team: Team, label: str, subcommand: str, path: Path, log: Path, uid: int) -> bool:
    before = path.read_bytes() if path.exists() else None
    path.write_text(service_plist(team, label, subcommand, log))
    reason = launchd_reinstall(label, path, uid)
    if reason:
        if before is None:
            path.unlink()
        else:
            path.write_bytes(before)
        print(f"{label} not installed: {reason}", file=sys.stderr)
        return False
    print(f"installed {label}: {subcommand} for {team.manifest.stem}, log {log}")
    return True


def _remove_job(label: str, path: Path, uid: int) -> None:
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
    path.unlink(missing_ok=True)
    print(f"removed {label}")
    old = _old_label(label)
    agents = path.parent
    labelled = codeteam_launchd.old_prefix_labels(codeteam_runner_jobs.OLD_LABEL_PREFIX, agents)
    if not ((agents / f"{old}.plist").exists() or any(found == old for found, _ in labelled)
            or _launchd_print(old, uid).returncode == 0):
        return
    if codeteam_launchd.retire_old_label(label, agents, uid):
        print(f"removed {old}")
    else:
        print(f"{old} not removed: still loaded", file=sys.stderr)


def _job_status(team: Team, label: str, path: Path, uid: int) -> None:
    r = _launchd_print(label, uid)
    shown = label
    if not path.exists() and r.returncode != 0:
        old = _old_label(label)
        old_r = _launchd_print(old, uid)
        if old_r.returncode == 0:
            r, shown = old_r, old
    state = next((l.strip() for l in r.stdout.splitlines() if l.strip().startswith("state =")), "not loaded")
    print(f"{shown}: {state}{' (team halted: idle)' if halted(team) else ''}")


def _launchd_print(label: str, uid: int) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", "print", f"gui/{uid}/{label}"], capture_output=True, text=True)
