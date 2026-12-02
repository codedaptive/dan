from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_g7_steps(team: Team, folder: Path, zones: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """G7's integration test steps on a ccjin team (SPEC-tatertot-stage5 §2 G7), in place of zone_steps: one
    ("ccjin integration <zone>", command) step per reached zone with an integration check, its command ccjin's path
    (find_tool; "ccjin" when it is not found, so the step fails when run) and ccjin_run_args at level integration, each
    word shell-quoted; a command two zones share runs once, under the first one's step. Returned with the reached zones
    that have no integration check, in zones' order: a zone named by ids with no jin_checks.integration ids, or a folder
    zone whose `ccjin status --level integration <path> --json` in folder lists no check and no problem
    (ccjin_has_checks). Such a zone runs nothing, with a line printed: `G7 <zone>: no integration check, nothing
    runs`. A status answer that cannot be read prints one line and keeps the step, which then fails at G7 on its own."""
    ccjin = host.find_tool("ccjin")[0]
    env = host.team_env(team, "integration")
    steps, no_checks = {}, []
    for zone in zones:
        args = host.ccjin_run_args(team, zone, "integration")
        checks = (host.ccjin_has_checks(ccjin, "integration", args[3], folder, env)
                  if ccjin and args[1:2] == ["--level"] else len(args) > 1)
        if checks is False:
            print(f"G7 {zone}: no integration check, nothing runs")
            no_checks.append(zone)
            continue
        if isinstance(checks, str):
            print(f"G7 {zone}: {checks}; its ccjin step runs and fails on it")
        command = " ".join(host.shlex.quote(word) for word in (ccjin or "ccjin", *args))
        steps.setdefault(command, (f"ccjin integration {zone}", command))
    return list(steps.values()), no_checks
