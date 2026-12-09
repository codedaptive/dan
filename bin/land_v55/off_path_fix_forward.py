"""off_path_fix_forward: file each G7 failure no squash lies on as a fix-forward, in case 1 of SPEC v5.5 §11 "A G7
failure traced to no squash" (it fails on the base too and the landing publishes), and the placeless failures an
earlier send-back left owed to orc ("A failure that names no place, beside a send-back")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def off_path_fix_forward(team: Team, rec: dict, unowned: list[str]) -> None:
    """File each of unowned against rec, in order (g7_fix_forward): at its leading `<path>:<line>`, or with where None
    (to orc) when it names no place. Then each failure rec carries in "g7_placeless" that unowned does not hold, with
    where None; the key is popped, so a later call files none of them again."""
    for failure in unowned:
        where = host.re.match(r"[^\s:]+:\d+", failure)
        host.g7_fix_forward(team, rec, where and where.group(0), failure)
    for failure in rec.pop("g7_placeless", []):
        if failure not in unowned:
            host.g7_fix_forward(team, rec, None, failure)
