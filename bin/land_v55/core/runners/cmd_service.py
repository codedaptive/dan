# cmd_service: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_runner_jobs.LABEL_PREFIX and OLD_LABEL_PREFIX this file uses.
import codeteam_runner_jobs


def cmd_service(team: Team, a) -> None:
    """Install, remove or report the queue-run, recheck-run and validate-run launchd jobs.

    Install polls after each bootout and continues after reported failures, naming them and exiting non-zero. A job
    whose reinstall is refused or whose load fails has a plist this install created removed, and one it overwrote
    given its old bytes back, so no new job is left. Status and remove also find a job still under the old label
    prefix; status prefers the new one. All restart on exit and idle while the team is halted; Stage 7 restart
    requests exit between whole stage jobs.
    """
    uid = os.getuid()
    failed = []
    for label, subcommand, path, log in service_jobs(team):
        old_label = codeteam_runner_jobs.OLD_LABEL_PREFIX + label.removeprefix(codeteam_runner_jobs.LABEL_PREFIX)
        old_path = path.with_name(f"{old_label}.plist")
        if a.action == "install":
            before = path.read_bytes() if path.exists() else None
            path.write_text(service_plist(team, label, subcommand, log))
            reason = launchd_reinstall(label, path, uid)
            if reason:
                if before is None:
                    path.unlink()
                else:
                    path.write_bytes(before)
                print(f"{label} not installed: {reason}", file=sys.stderr)
                failed.append(label)
                continue
            print(f"installed {label}: {subcommand} for {team.manifest.stem}, log {log}")
        elif a.action == "remove":
            _launchd_remove(label, path, uid)
            if old_path.exists() or _launchd_print(old_label, uid).returncode == 0:
                _launchd_remove(old_label, old_path, uid)
        else:
            r = _launchd_print(label, uid)
            shown = label
            if r.returncode != 0:
                old = _launchd_print(old_label, uid)
                if old.returncode == 0:
                    r, shown = old, old_label
            state = next((l.strip() for l in r.stdout.splitlines() if l.strip().startswith("state =")), "not loaded")
            print(f"{shown}: {state}{' (team halted: idle)' if halted(team) else ''}")
    if failed:
        die(f"service install: {len(failed)} job(s) not installed: {', '.join(failed)}", 1)


def _launchd_print(label: str, uid: int) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", "print", f"gui/{uid}/{label}"], capture_output=True, text=True)


def _launchd_remove(label: str, path: Path, uid: int) -> None:
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
    path.unlink(missing_ok=True)
    print(f"removed {label}")
