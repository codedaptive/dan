"""Bookkeeping for landing reviews."""
from functools import partial

from dan.manifest.landing import jin2
from dan.landing.comment_only.entries import entry_members
from dan.landing.docs_pass.assessment import docs_pass
from dan.landing.queue.followups import close_slow_followups, zone_session
from dan.landing.shared.commands import git, now
from dan.ports.landing import LandingPorts

from .features import after_landing
from .findings import close_named_fixes
from .records import feature_of


def cleanup_landing(team, rec: dict, tip: str, *, ports: LandingPorts) -> None:
    """Delete the landed member's branch only while it points at tip (the queued tip that landed), then its tree."""
    ports.lane_cleanup_landing(team, rec, tip, git=partial(git, ports), branch_head=ports.lane_branch_head, session_of=zone_session, now=partial(now, ports))


def record_landing_members(team, entry: dict, old: str, recs: dict[str, dict],
                           commits: list[tuple[str, str]], recheck: bool, *, ports: LandingPorts) -> list[dict]:
    rows = []
    tips = dict(entry_members(entry))
    whole = [wo for wo, _ in entry_members(entry)]
    for wo, commit in commits:
        rec = recs[wo]
        git(ports, team.repo, "update-ref", f"refs/landed/{wo}", tips[wo])
        if jin2(team.m):
            rec.pop("stage2", None)
            evidence = {"result_ids": rec.get("result_ids", [])}
        else:
            rec["stage2"] = ports.keep_stage2_records(team.dir, wo, rec.get("stage2", []))
            evidence = {"stage2": rec["stage2"]}
        cleanup_landing(team, rec, tips[wo], ports=ports)
        rec["landed_commit"] = commit
        row = {"time": now(ports), "wos": [wo], "zone": rec["zone"], "hash": commit, "range": f"{old}..{commit}",
               "base": entry["base"], "zones": entry["zones"], "recheck": recheck, "review": "before", **evidence,
               "feature": feature_of(rec), "fixes": rec.get("fixes") or []}
        if len(whole) > 1:
            row["set"] = whole              # only the set's last commit holds all of it (D368)
        if rec.get("no_build"):
            row["no_build"] = rec["no_build"]   # 'comment-only: no build, no tests' (D412)
        rec["landed_base"] = entry["base"]
        rec["landed_at"] = row["time"]
        team.save_wo(rec)
        ports.files.move_atomic(team.wo_file(wo), team.wo_file(wo).with_suffix(".landed.json"))
        team.log(row)
        rows.append(row)
        old = commit
        print(f"landed {wo} at {commit[:10]}" + (f" ({row['no_build']})" if row.get("no_build") else ""))
    return rows


def member_bookkeeping(team, rec: dict, row: dict, *, ports: LandingPorts) -> None:
    # A bookkeeping error is recorded, not a reason to undo code that has landed.
    if not (rec.get("made_by") == "codeteam-land" and rec["wo"].startswith("docs-stamp-")):
        try:
            docs_pass(ports, team, row, rec)
        except Exception as ex:  # noqa: BLE001 — retain the landed result and record any follow-up failure
            team.log({"time": now(ports), "wos": [rec["wo"]], "docs_pass_error": f"{type(ex).__name__}: {ex}"})
    if row["recheck"]:
        try:
            close_named_fixes(team, rec, ports=ports)
        except Exception as ex:  # noqa: BLE001 — retain the landed result and record any follow-up failure
            team.log({"time": now(ports), "after_landing_error": f"{type(ex).__name__}: {ex}"})
    try:
        close_slow_followups(team, rec, now(ports), ports=ports)
    except Exception as ex:  # noqa: BLE001 — retain the landed result and record any follow-up failure
        team.log({"time": now(ports), "wos": [rec["wo"]], "slow_tests_error": f"{type(ex).__name__}: {ex}"})


def landing_bookkeeping(team, recs: list[dict], rows: list[dict], *, ports: LandingPorts) -> None:
    for rec, row in zip(recs, rows):
        member_bookkeeping(team, rec, row, ports=ports)
    if not rows[0]["recheck"]:
        try:
            # Register every member before feature completion can start a review round.
            after_landing(team, recs, ports=ports)
        except Exception as ex:  # noqa: BLE001 — retain the landed result and record any follow-up failure
            team.log({"time": now(ports), "after_landing_error": f"{type(ex).__name__}: {ex}"})
