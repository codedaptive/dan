from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def landing_list(team: Team, folder: Path, base: str, position: str) -> list[str]:
    """Print what the landing changed for G7 and return the paths it reaches: the changed files, plus the files of
    their dependents when CodeGraph has an index in the integration folder."""
    files = [f for f in host.out(team.repo, "diff", "--name-only", base, position).splitlines() if f]
    blast = host.landing_blast(team, folder, base)
    if blast is None:
        print(f"no CodeGraph index in {folder}: changed files listed instead")
        for path in files:
            print(f"  {path}")
        return files
    lines, dependents = blast
    print("changed functions and their callers (codegraph blast):")
    for line in lines:
        print(line)
    return list(dict.fromkeys([*files, *dependents]))
