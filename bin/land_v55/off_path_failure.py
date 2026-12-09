"""off_path_failure: a G7 fail where no member owns a failure (SPEC v5.5 §8 step 3, §11 "What a
publish runs": "A G7 failure traced to no squash", cases 1-3, and "Where these runs happen"); the failures no squash
lies on (the unowned ones) are filed to fix forward only in case 1, and the placeless ones, already owed, are filed
to orc once by the next filing ("A failure that names no place, beside a send-back")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def off_path_failure(team: Team, rec: dict, folder: Path, cfg: Path, step: str, unowned: list[str],
                     placeless: list[str]) -> None:
    """cmd_land_verdict has already refused a fail whose record names no failure, so rec["g7_failures"] is non-empty
    here. unowned are the failures no member matched; placeless are the verdict's placeless failures rec did not
    already carry, which fail_landing or fail_batch has already owed in OWED_FILE. base_run says which of
    rec["g7_failures"] pass on the base.
    Case 1, none does (the landing adds no failure): off_path_no_new_failure. Case 2, one does: one squash goes back
    to its zone (backed out first if base_run did not), then what is owed is filed (file_placeless: a failed filing is
    one stderr line and leaves it owed); a batch is searched one group out at a time (_one_out), and when a group's
    removal clears them nothing is filed: what is owed waits for the next filing, the landed rest's publish or a
    send-back, hold or refusal. Case 3, no group's removal clears them: the batch stays backed out, each member is
    held (hold_squash), what is owed is filed as in case 2, and orc gets one REQUEST naming the failures, each
    one-out run's result and each of placeless; nothing publishes. Cases 2 and 3 file none of unowned."""
    passing, backed = host.base_run(team, rec, folder, cfg)
    if not passing:
        host.off_path_no_new_failure(team, rec, folder, cfg, step, backed, unowned)
        return
    if "batch" not in rec:
        if not backed:
            host.reset_landing(team, rec, folder, cfg)
        _send_back(team, [rec], passing)
        host.file_placeless(team, rec)
        return
    runs = _one_out(team, rec, folder, cfg, step, passing, backed)
    if runs is None:
        return
    members = host.landing_members(rec)
    because = f"G7: {_named(passing)} fail with the batch and pass on the base"
    for member in members:
        host.hold_squash(team, member["change_id"], because)
    host.file_placeless(team, rec)
    ids = ", ".join(member["change_id"] for member in members)
    named = f" These name no place and go to orc to fix forward: {'; '.join(placeless)}." if placeless else ""
    team.notify(host.zone_coordinator(team, "orc"), "REQUEST",
                f"G7 batch {ids}: {_named(passing)} fail with the batch and pass on the base, and no one squash's "
                f"removal makes them pass ({'; '.join(runs)}). The batch stays backed out and each member is held "
                f"until released: codeteam-land {team.manifest} land-hold <change> --release.{named}")
    print(f"held batch {ids}: no one squash's removal clears {_named(passing)}; orc told")


def _one_out(team: Team, rec: dict, folder: Path, cfg: Path, step: str, passing: list[dict],
             backed: bool) -> list[str] | None:
    """Case 2 for a batch. In landing order, one group at a time (a member alone, or a landing set whole at its
    first member's turn, §17): back out if not yet, land the batch less the group, rerun the passing entries' steps
    there; when none fails again the group goes back and the landed rest waits for a full G7 (None is returned),
    else it is backed out and the next group is tried. Returns each run's result when no group cleared them."""
    members = host.landing_members(rec)
    runs = []
    for group in _groups(members):
        if not backed:
            host.reset_landing(team, rec, folder, cfg)
            backed = True
        out = [member["change_id"] for member in group]
        rest = [member for member in members if member["change_id"] not in out]
        where, landed = host.land_batch(team, [m["change_id"] for m in rest], cfg,
                                        zones={m["change_id"]: m["zone"] for m in rest})
        if landed is None:
            runs.append(f"without {', '.join(out)}: nothing landed")
            continue
        again = host.failing_entries(passing, host.rerun_g7_steps(team, where, rec, passing))
        if not again:
            _send_back(team, group, passing)
            host.wait_for_verdict(team, None if "batch" in landed else landed["change_id"], landed, where, cfg, step)
            return None
        host.reset_landing(team, landed, where, cfg)
        runs.append(f"without {', '.join(out)}: {_named(again)} still fail")
    return runs


def _groups(members: list[dict]) -> list[list[dict]]:
    groups = []
    for member in members:
        name = member.get("v55_set")
        if name is None:
            groups.append([member])
        elif all(group[0].get("v55_set") != name for group in groups):
            groups.append([other for other in members if other.get("v55_set") == name])
    return groups


def _send_back(team: Team, group: list[dict], passing: list[dict]) -> None:
    """Each member of group goes back as a traced squash does: its approval dropped, its zone told."""
    for member in group:
        host.drop_approval(team, member["zone"], member["commit"])
        team.notify(host.zone_coordinator(team, member["zone"]), "REQUEST",
                    f"{member['change_id']} failed at G7 off the traced path: {_named(passing)} fail with it and pass "
                    "without it; it comes back to the zone with the same change ID to fix and squash again")
        print(f"failed {member['change_id']}: {_named(passing)} pass without it; back to zone/{member['zone']}")


def _named(entries: list[dict]) -> str:
    return "; ".join(", ".join(entry["tests"]) or entry["check"] or entry["step"] for entry in entries)
