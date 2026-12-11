# compile_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def compile_steps(team: Team, tree: str | Path, zones: Iterable[str]) -> list[tuple[str, str]]:
    steps = []
    check = team.c("check", None)
    if check != "":
        slot = check_slot_steps(team, tree, zones)
        if slot is not None:
            steps.extend(slot)
        else:
            check = default_check(team, tree) if check is None else check
            if check:
                steps.append(("type check", check))
    gates = team.c("gates", None)
    if gates is None and run(tree, "make", "-n", "check-gates", check=False).returncode == 0:
        gates = "make --no-print-directory check-gates BASE={integration}"
    if gates:
        steps.append(("repo gates", gates.replace("{integration}", team.integration).replace("{target}", team.integration)))
    return steps
