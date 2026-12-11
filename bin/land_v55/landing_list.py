from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def landing_list(team: Team, folder: Path, base: str, position: str) -> list[str]:
    """Print what the landing changed for G7, under one line naming the tool that answered or why none did, and
    return the paths it reaches: the changed files, plus, when landing_blast answers from the integration folder's
    ccting or CodeGraph index, the files of their dependents that are not
    test files (is_test_file with the team's test_globs), each path once in that order. A dependent test file is
    left out because by path a changed test file reaches only the zones that own it, every one on a tie (R-39; a
    file matching a [land.contracts] pattern also reaches that pattern's consumers), while reach already brings in
    the zones that call a changed package."""
    files = [f for f in host.out(team.repo, "diff", "--name-only", base, position).splitlines() if f]
    label, blast = host.landing_blast(team, folder, base)
    if blast is None:
        print(f"{label}: changed files listed instead")
        for path in files:
            print(f"  {path}")
        return files
    lines, dependents = blast
    print(f"changed functions and their callers ({label} blast):")
    for line in lines:
        print(line)
    globs = team.c("test_globs", [])
    return list(dict.fromkeys([*files, *(d for d in dependents if not host.is_test_file(d, globs))]))
