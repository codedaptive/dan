# cmd_service: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_service(team: Team, a) -> None:
    """Install, remove or report the queue-run, recheck-run and validate-run launchd jobs.

    Install polls after each bootout and continues after reported failures, naming them and exiting non-zero. A job
    whose reinstall is refused or whose load fails has the plist this install wrote removed, so no new job is left.
    All restart on exit and idle while the team is halted; Stage 7 restart requests exit between whole stage jobs.
    """
    uid = os.getuid()
    failed = []
    for label, subcommand, path, log in service_jobs(team):
        if a.action == "install":
            path.write_text(service_plist(team, label, subcommand, log))
            reason = launchd_reinstall(label, path, uid)
            if reason:
                path.unlink()
                print(f"{label} not installed: {reason}", file=sys.stderr)
                failed.append(label)
                continue
            print(f"installed {label}: {subcommand} for {team.manifest.stem}, log {log}")
        elif a.action == "remove":
            subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
            path.unlink(missing_ok=True)
            print(f"removed {label}")
        else:
            r = subprocess.run(["launchctl", "print", f"gui/{uid}/{label}"], capture_output=True, text=True)
            state = next((l.strip() for l in r.stdout.splitlines() if l.strip().startswith("state =")), "not loaded")
            print(f"{label}: {state}{' (team halted: idle)' if halted(team) else ''}")
    if failed:
        die(f"service install: {len(failed)} job(s) not installed: {', '.join(failed)}", 1)
