# tier_host: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def tier_host(a: dict) -> str | None:
    """The prefix that runs a command inside the tier's host shell: `wsl.exe -d <distro> --` for shell = "wsl"
    (distro defaults to Ubuntu-24.04), None for a tier with no shell key. Any other shell value refuses, and so does
    a shell key on a local tier: its push would go through the shell while run_land_check runs natively."""
    if "shell" not in a:
        return None
    if a.get("local"):
        die(f"validation tier {a.get('host')}: a local tier takes no shell (shell {a['shell']!r})")
    if a["shell"] != "wsl":
        die(f"validation tier {a.get('host')}: unknown shell {a['shell']!r} (only \"wsl\" is known)")
    return f"wsl.exe -d {a.get('distro') or 'Ubuntu-24.04'} --"
