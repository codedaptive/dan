"""Stage 2's integration step once for every ready entry that owes it, then Stage 4 (rule 13; D554, creator #4628).
In the itest tree, under its lock: integration's tip with each entry's members merged in queue order (batch_tree), the
compile steps, then, only when all pass, the integration steps for the batch's zones and files (integration's tip:
every work order tree is cut from it, so no entry fails for landed code it did not write; Stage 5 tests landed work,
D553). A pass lands each entry still ready (land_entry); a failure bisects (bisect_batch); an entry failing alone goes
back. A failed checkout lands nothing and sends nothing back, one NOTE per episode (checkout_notice). `land`:
codeteam-land's names, the team-bound parts.
"""

import json
from contextlib import nullcontext
from pathlib import Path

from codeteam_batch_causes import batch_causes
from codeteam_checkout_notice import checkout_notice

CHECKOUT_MARKER = "queue-batch-checkout.json"     # an episode of failed checkouts, already told (checkout_notice)


def _union(items: list[tuple[Path, dict]], key: str) -> list[str]:
    return sorted({value for _, entry in items for value in entry.get(key, [])})


def _rows(land, results: list[dict]) -> list[dict]:
    return [row for result in results for row in land.stage2_record([result], result.get("group"))]


def _run_steps(team, land, tree: Path, items: list[tuple[Path, dict]], commit: str) -> list[dict]:
    """Compile steps, then integration steps only if all compiled; logs kept. The checkout worked: the episode ends."""
    (team.dir / CHECKOUT_MARKER).unlink(missing_ok=True)
    compile_steps, test_steps = land.recheck_steps(team, tree, _union(items, "zones"), _union(items, "files"))
    env = land.team_env(team, "integration")
    results = land.step_results(tree, compile_steps, env, concurrent=False, keep_text=True, group="compile")
    if all(result["outcome"] == "PASS" for result in results):
        results.extend(land.step_results(tree, test_steps, env, keep_text=True, group="integration"))
    land.keep_recheck_logs(team, commit, results)
    return results


def _still_ready(path: Path) -> bool:
    """Read under Lock: the entry is still queued, not held and reviewed "land"."""
    if not path.exists():
        return False
    entry = json.loads(path.read_text())
    return not entry.get("hold") and entry.get("review") == "land"


def _checkout_failed(team, land, kept: list[tuple[Path, dict]], run: dict) -> None:
    """Mark run so nothing more is tested, landed or sent back, and tell the orchestrator once per episode."""
    run["checkout_failed"] = True
    checkout_notice(team.dir / CHECKOUT_MARKER, [wo for _, entry in kept for wo, _ in land.entry_members(entry)],
                    run["commit"], run["results"].error, land.now(),
                    lambda text: team.notify(land.zone_session(team, "orc"), "NOTE", text))


def _tested(team, land, group: list[tuple[Path, dict]], run: dict) -> tuple[bool, list[tuple[Path, dict]]]:
    """Build the group's commit on integration's tip and test it, keeping base, commit and results in run."""
    entries = dict(group)
    member = {wo: (entry["base"], team.wo(wo)) for _, entry in group for wo, _ in land.entry_members(entry)}
    conflicted = set()

    def conflict(path: Path, files: list[str], wo: str) -> None:
        causes = batch_causes(group, path, files, conflicted, land.entry_members)
        conflicted.add(path)
        with land.Lock(team):
            landed = land.conflicting_landings(team, entries[path]["base"], run["base"], files)
            recs = [member[w][1] for w, _ in land.entry_members(entries[path])]
            land.landing_conflict(team, path, recs, files, wo, list(dict.fromkeys(landed + causes)))

    with land.itest_lock(team.dir):
        run["base"] = land.out(team.repo, "rev-parse", f"refs/heads/{team.integration}")
        commit, kept_paths = land.batch_tree(
            run["base"], [(path, land.entry_members(entry)) for path, entry in group],
            lambda cur, wo, tip: land.merge_landing_member(team, member[wo][0], cur, member[wo][1], tip), conflict)
        kept = [(path, entries[path]) for path in kept_paths]
        if not kept:
            return False, []
        run.update(commit=commit, results=land.recheck_at(
            nullcontext(), lambda: land.itest_checkout(team, commit),
            lambda tree: _run_steps(team, land, tree, kept, commit), land.CheckoutFailed, lambda ex: ex))
    if isinstance(run["results"], land.CheckoutFailed):
        _checkout_failed(team, land, kept, run)
        return False, []
    return all(result["outcome"] == "PASS" for result in run["results"]), kept


def _landed(team, land, items: list[tuple[Path, dict]], run: dict) -> bool:
    """Record the run on every member, land each entry still ready (_still_ready); False if land_entry refuses one."""
    rows = _rows(land, run["results"])
    for _, entry in items:
        for wo, _ in land.entry_members(entry):
            rec = team.wo(wo)
            rec.setdefault("stage2", []).extend(rows)
            team.save_wo(rec)
    with land.Lock(team):
        for path, _ in items:
            if _still_ready(path) and land.land_entry(team, path) not in (0, land.CONFLICT):
                return False
    return True


def _sent_back(team, land, item: tuple[Path, dict], run: dict) -> None:
    """Take an entry that failed alone out of the queue, record the run on its members and tell its zone."""
    path, entry = item
    rows = _rows(land, run["results"])
    with land.Lock(team):
        path.unlink(missing_ok=True)
        recs = [team.wo(wo) for wo, _ in land.entry_members(entry)]
        for rec in recs:
            rec.pop("queued", None)
            rec.setdefault("stage2", []).extend(rows)
            team.save_wo(rec)
    wos = [rec["wo"] for rec in recs]
    team.notify(land.zone_session(team, recs[0]["zone"]), "REQUEST",
                land.integration_send_back(wos, team.integration, run["commit"], run["results"]))
    team.log({"time": land.now(), "wos": wos, "result": "integration failed"})


def _report_first(team, land, items: list[tuple[Path, dict]], run: dict) -> None:
    """R-26: the whole batch's slow-tests flag, with the first entry's work order and zone and the batch's files."""
    first = items[0][1]
    land.report_slow_tests(team, land.slow_tests_flag(run["results"]),
                           ", ".join(wo for _, entry in items for wo, _ in land.entry_members(entry)), "Stage 2",
                           {"wo": first["wo"], "zone": team.wo(first["wo"])["zone"], "stage": 2,
                            "commit": run["commit"]}, _union(items, "files"))


def queue_batch(team, paths: list[Path], land) -> bool:
    """Run one batch of the ready queue files paths (queue order); False when a build-queue restart is pending, the
    itest checkout failed (untested entries stay queued) or land_entry refused an entry."""
    items = [(path, json.loads(path.read_text())) for path in paths]
    run = {}

    def test(group: list[tuple[Path, dict]]) -> tuple[bool, list[tuple[Path, dict]]]:
        if run.get("checkout_failed"):
            return False, []
        passed, kept = _tested(team, land, group, run)
        if kept and not run.get("reported"):
            run["reported"] = True
            _report_first(team, land, items, run)
        return passed, kept

    label = ", ".join(wo for _, entry in items for wo, _ in land.entry_members(entry))
    try:
        with land.stage_admit("Stage 2", f"integration step of {label}"):
            landed = land.bisect_batch(items, test, lambda kept: _landed(team, land, kept, run),
                                       lambda item: _sent_back(team, land, item, run))
            return landed and not run.get("checkout_failed")
    except land.RestartPending:
        return False
