from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_g7_steps(team: Team, folder: Path, zones: list[str],
                   paths: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """G7's integration test step on a ccjin team (SPEC-tatertot-stage5 §2 G7), in place of zone_steps, chosen by
    which integration checks cover the batch, whatever form the reached zones' lanes take. The selectors are, with
    ccjin 0.4.0 or later, the batch's paths that exist as files in folder (0.4.0 exits 2 on a path git does not track,
    so a deleted file is dropped); else ["."], every root-declared integration check. With no selectors, or when
    ccjin_has_checks says no check covers them, nothing runs: a line is printed and every reached zone is returned as
    having no check. Otherwise one step, ("ccjin integration (<zones>)", `<ccjin> run --level integration
    <selectors...>`, each word shell-quoted; "ccjin" when it is not found, so the step fails when run), and no zone
    is returned. A status answer that cannot be read prints one line and keeps the step, which then fails at G7 on its
    own."""
    ccjin = host.find_tool("ccjin")[0]
    env = host.team_env(team, "integration")
    selectors = ([path for path in paths if (folder / path).is_file()]
                 if ccjin and _version(ccjin, folder, env) >= (0, 4, 0) else ["."])
    checks = bool(selectors) and (not ccjin or host.ccjin_has_checks(ccjin, "integration", selectors, folder, env))
    if checks is False:
        print("G7: no integration check covers this batch, nothing runs")
        return [], list(zones)
    if isinstance(checks, str):
        print(f"G7: {checks}; its ccjin step runs and fails on it")
    words = (ccjin or "ccjin", "run", "--level", "integration", *selectors)
    return [(f"ccjin integration ({', '.join(zones)})", " ".join(host.shlex.quote(word) for word in words))], []


def _version(ccjin: str, folder: Path, env: dict) -> tuple[int, ...]:
    """ccjin's version from the first line of `ccjin --version` (`ccjin <semver> (build <id>)`); (0,) when the
    answer cannot be read, which G7 treats as before 0.4.0."""
    answer = host.subprocess.run([ccjin, "--version"], cwd=folder, env=env, capture_output=True, text=True)
    found = host.re.match(r"ccjin (\d+)\.(\d+)\.(\d+)", answer.stdout.partition("\n")[0])
    return tuple(int(part) for part in found.groups()) if found else (0,)
