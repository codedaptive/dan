"""check_slot_command: the command a team's check slot runs, shared by check_slot_steps and g7_check_step."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_slot_command(team: Team, tree: str | Path) -> str | None:
    """The manifest's [env] ZONE_CHECK_CMD with {root} as the team root, {home} as its team/ folder and ~ expanded
    ("" for a make-only team); None when the team has no check slot: no ZONE_CHECK_CMD and no `check` target in
    tree's Makefile (a `make -n check` probe). It does not read [land] check; the callers decide
    whether the slot runs at all."""
    check_cmd = host.os.path.expanduser(str(team.m.get("env", {}).get("ZONE_CHECK_CMD", ""))
                                        .replace("{root}", str(team.root)).replace("{home}", str(team.root / "team")))
    dry = host.run(tree, "make", "-n", "--no-print-directory", "check", check=False)
    if not host.has_zone_check(check_cmd, host.make_has_check(dry.returncode, dry.stderr)):
        return None
    return check_cmd
