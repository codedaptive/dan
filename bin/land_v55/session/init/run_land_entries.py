from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def run_land_entries(t) -> list[str]:
    """Run each of land_entries(t) through codeteam-land, in order, passing land's output through, and return the
    commands init could not run yet (the lines it prints after "still to run: "). CODETEAM_LAND names a program run
    with the manifest in place of land_cmd(t), so tests touch no real launchd, repo hook or alpha host. A verb land
    refuses as unknown (land on main lacks it) is returned and init carries on; any other failure stops init with
    land's message and the command."""
    override = host.os.environ.get("CODETEAM_LAND")
    command = [override, str(t.manifest)] if override else host.shlex.split(host.land_cmd(t))
    pending = []
    for verb in host.land_entries(t):
        argv = [*command, *verb]
        result = host.subprocess.run(argv, capture_output=True, text=True)
        for line in result.stdout.splitlines():
            print(line)
        if result.returncode == 0:
            continue
        if f"invalid choice: '{verb[0]}'" in result.stderr:
            pending.append(f"{host.land_cmd(t)} {' '.join(verb)}")
            continue
        message = (result.stderr or result.stdout).strip()
        host.sys.exit(f"{message}\n  from: {host.shlex.join(argv)} (exit {result.returncode})")
    return pending
