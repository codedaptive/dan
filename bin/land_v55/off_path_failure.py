"""off_path_failure: a G7 fail where no member owns a failure (SPEC v5.5 §8 step 3, §11 "What a
publish runs": "A G7 failure traced to no squash", cases 1-3, and "Where these runs happen"); the failures no squash
lies on (the unowned ones) are filed to fix forward (off_path_fix_forward) only in case 1 on a path that publishes."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def off_path_failure(team: Team, rec: dict, folder: Path, cfg: Path, step: str, unowned: list[str]) -> None:
    """cmd_land_verdict has already refused a fail whose record names no failure, so rec["g7_failures"] is non-empty
    here. unowned are the failures no member matched and those that name no place (placed_failures). base_run says
    which of rec["g7_failures"] pass on the base.
    Case 1, none does (the landing adds no failure): it publishes with no_new_failure (_no_new_failure), and just
    before it publishes each unowned failure is filed to fix forward (off_path_fix_forward). Case 2, one does: one
    squash goes back to its zone (backed out first if base_run did not); a batch is searched one group out at a time
    (_one_out). Case 3, no group's removal clears them: the batch stays backed out, each member is held
    (hold_squash) and orc gets one REQUEST naming the failures and each one-out run's result; nothing publishes.
    Cases 2 and 3 file none of unowned. The placeless failures rec carries in "g7_placeless" (from an earlier
    send-back) ride on a landed record that waits for G7 again and are filed to orc everywhere else, once each."""
    passing, backed = host.base_run(team, rec, folder, cfg)
    if not passing:
        _no_new_failure(team, rec, folder, cfg, step, backed, unowned)
        return
    if "batch" not in rec:
        if not backed:
            host.reset_landing(team, rec, folder, cfg)
        _send_back(team, [rec], passing)
        host.off_path_fix_forward(team, rec, [])
        return
    runs = _one_out(team, rec, folder, cfg, step, passing, backed)
    if runs is None:
        return
    members = host.landing_members(rec)
    because = f"G7: {_named(passing)} fail with the batch and pass on the base"
    for member in members:
        host.hold_squash(team, member["change_id"], because)
    host.off_path_fix_forward(team, rec, [])
    ids = ", ".join(member["change_id"] for member in members)
    team.notify(host.zone_coordinator(team, "orc"), "REQUEST",
                f"G7 batch {ids}: {_named(passing)} fail with the batch and pass on the base, and no one squash's "
                f"removal makes them pass ({'; '.join(runs)}). The batch stays backed out and each member is held "
                f"until released: codeteam-land {team.manifest} land-hold <change> --release")
    print(f"held batch {ids}: no one squash's removal clears {_named(passing)}; orc told")


def _no_new_failure(team: Team, rec: dict, folder: Path, cfg: Path, step: str, backed: bool,
                    unowned: list[str]) -> None:
    """Case 1. Not backed out: publish as it stands. Backed out: the whole batch lands again in the same order; when
    every member landed and the new tip's tree is the one G7 tested, G7's receipts are committed again (_recommit)
    and it publishes; otherwise the landed record waits for a full G7 (wait_for_verdict). The unowned failures are
    filed to fix forward, against rec, only where it publishes; rec's "g7_placeless" ride on a landed record that waits for G7 again, else are filed."""
    if not backed:
        print(f"{step}: G7's failures fail on the base too; the landing adds none and publishes as it stands")
        host.off_path_fix_forward(team, rec, unowned)
        _publish(team, rec, folder, cfg, step)
        return
    members = host.landing_members(rec)
    folder, landed = _land(team, members, cfg)
    if landed is None:
        print(f"{step}: G7's failures fail on the base too, but no member landed again; nothing publishes")
        host.off_path_fix_forward(team, rec, [])
        return
    again = host.landing_members(landed)
    if [m["change_id"] for m in again] == [m["change_id"] for m in members] and _tree(team, landed) == _tree(team, rec):
        _recommit(team, rec, landed, folder, cfg)
        print(f"{step}: G7's failures fail on the base too; landed again on the tree G7 tested, it publishes")
        host.off_path_fix_forward(team, rec, unowned)
        _publish(team, landed, folder, cfg, step)
        return
    print(f"{step}: G7's failures fail on the base too; landed again on another tree, so G7 runs again")
    if carried := rec.pop("g7_placeless", []):
        landed["g7_placeless"] = carried
    host.wait_for_verdict(team, None if "batch" in landed else landed["change_id"], landed, folder, cfg, step)


def _one_out(team: Team, rec: dict, folder: Path, cfg: Path, step: str, passing: list[dict],
             backed: bool) -> list[str] | None:
    """Case 2 for a batch. In landing order, one group at a time (a member alone, or a landing set whole at its
    first member's turn, §17): back out if not yet, land the batch less the group, rerun the passing entries' steps
    there; when none fails again the group goes back and the landed rest, carrying rec's "g7_placeless", waits for a
    full G7 (None is returned), else it is backed out and the next group is tried. Returns each run's result when no
    group cleared them."""
    members = host.landing_members(rec)
    runs = []
    for group in _groups(members):
        if not backed:
            host.reset_landing(team, rec, folder, cfg)
            backed = True
        out = [member["change_id"] for member in group]
        where, landed = _land(team, [member for member in members if member["change_id"] not in out], cfg)
        if landed is None:
            runs.append(f"without {', '.join(out)}: nothing landed")
            continue
        again = host.failing_entries(passing, host.rerun_g7_steps(team, where, rec, passing))
        if not again:
            _send_back(team, group, passing)
            if carried := rec.pop("g7_placeless", []):
                landed["g7_placeless"] = carried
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


def _recommit(team: Team, rec: dict, landed: dict, folder: Path, cfg: Path) -> None:
    """Commit again the receipts rec's G7 receipts commit held under validation/jin/, read from git (a path the
    commit deleted, which git show cannot read, as None), as commit_g7_receipts records them; save landed."""
    if receipts := rec.get("g7_receipts"):
        commit = receipts["commit"]
        paths = host.out(team.repo, "diff", "--name-only", f"{commit}^", commit, "--", "validation/jin/").splitlines()
        shown = {path: host.subprocess.run(["git", "show", f"{commit}:{path}"], cwd=team.repo, capture_output=True)
                 for path in paths}
        new = host.commit_receipts(folder, "G7", {path: s.stdout if s.returncode == 0 else None
                                                  for path, s in shown.items()}, cfg)
        if new:
            host.record_positions(team, {f"refs/heads/{team.integration}": new}, "receipts: G7")
            landed["g7_receipts"] = {"commit": new, "held": receipts["held"]}
    host.save_record(team.dir / host.LANDING_FILE, landed)


def _land(team: Team, members: list[dict], cfg: Path) -> tuple[Path | None, dict | None]:
    return host.land_batch(team, [m["change_id"] for m in members], cfg, zones={m["change_id"]: m["zone"] for m in members})


def _tree(team: Team, rec: dict) -> str:
    return host.out(team.repo, "rev-parse", f"{host.landing_members(rec)[-1]['position']}^{{tree}}")


def _publish(team: Team, rec: dict, folder: Path, cfg: Path, step: str) -> None:
    if "batch" in rec:
        host.publish_batch(team, rec, folder, cfg, step, no_new_failure=True)
    else:
        host.publish_landing(team, rec["change_id"], rec, folder, cfg, step, no_new_failure=True)


def _named(entries: list[dict]) -> str:
    return "; ".join(", ".join(entry["tests"]) or entry["check"] or entry["step"] for entry in entries)
