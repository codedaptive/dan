# zone_check_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def zone_check_steps(zone_dirs: dict[str, list[str]], zones: Iterable[str], zone_tool: str,
                     check_cmd: str) -> list[tuple[str, str]]:
    steps, emitted = [], set()
    for zone in zones:
        for folder in zone_dirs.get(zone, []):
            if folder in emitted:
                continue
            emitted.add(folder)
            # Enable checks despite team_env's test default and pin the command so inherited values cannot select it.
            steps.append((f"compile {zone} ({folder})",
                          f"ZONE_CHECK=1 ZONE_CHECK_CMD={shlex.quote(check_cmd)} "
                          f"{shlex.quote(zone_tool)} check {shlex.quote(folder)}"))
    return steps
