# The recheck section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-5).
# Over 150 lines until land-5 splits it into one file per symbol: land-2 moved the section whole.

# ---------------------------------------------------------------- recheck overlapping landings


def pending_recheck(rows: list[dict]) -> int | None:
    return next((i for i, row in enumerate(rows) if "done" not in row), None)


def read_recheck(team: Team) -> list[dict]:
    path = team.dir / "recheck.jsonl"
    rows = []
    for line in path.read_text().splitlines() if path.exists() else []:
        try:
            rows.append(json.loads(line))
        except ValueError:
            rows.append({"bad": line, "done": "unreadable"})
    return rows


def _mark_recheck_done_unlocked(team: Team, index: int, when: str) -> None:
    """Write completion while the caller holds Lock(team), preserving rows appended by landing."""
    rows = read_recheck(team)
    rows[index]["done"] = when
    path = team.dir / "recheck.jsonl"
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text("".join(json.dumps(row) + "\n" for row in rows))
    os.replace(tmp, path)


def mark_recheck_done(team: Team, index: int, when: str) -> None:
    with Lock(team):
        _mark_recheck_done_unlocked(team, index, when)


class CheckoutFailed(Exception):
    def __init__(self, M: str, error: str) -> None:
        super().__init__(error)
        self.M = M
        self.error = error


def itest_checkout(team: Team, M: str) -> Path:
    tree = team.dir / "itest"
    if tree.exists():
        r = git(tree, "checkout", "-q", "--detach", M, check=False)
        if r.returncode:
            # Restore test-modified files and overwrite obstructions without cleaning away warm build output.
            r = git(tree, "checkout", "-q", "-f", "--detach", M, check=False)
    else:
        r = git(team.repo, "worktree", "add", "--detach", str(tree), M, check=False)
        if r.returncode and "already registered worktree" in (r.stderr or ""):
            # The folder was deleted and git still lists it (codeteam-jj #4022): -f reuses this path's entry alone.
            r = git(team.repo, "worktree", "add", "-f", "--detach", str(tree), M, check=False)
        if r.returncode == 0:
            codeteam_tm.exclude([tree])     # the landing tool's own tree and its builds: none of it is backed up (Q-58)
    if r.returncode:
        raise CheckoutFailed(M, r.stderr.strip())
    return tree


def recheck_steps(team: Team, tree: Path, zones: Iterable[str], files: Iterable[str] = ()) -> tuple[list, list]:
    # Repo gates compare to the moving integration branch, not this recheck's fixed M. files: what the landings changed
    # (the row's, written at Stage 4, or a batch's union of its rows'); the integration steps follow them as Stage 2's
    # do (share's zone_steps, called with the same arguments).
    zones = list(zones)
    return ([step for step in compile_steps(team, tree, zones) if step[0] != "repo gates"],
            zone_steps(team, tree, zones, files, in_scope=in_scope, zone_tests=zone_tests,
                       test_folders=test_folders, rit_roots=rit_roots, lane_rec=lane_rec, lane_test_key=lane_test_key,
                       repo_integration_steps=repo_integration_steps, zone_tool=str(HERE / "zone-tool"),
                       test_template=TEST_TEMPLATE))


def integration_result(row: dict, results: list[dict], when: str) -> dict:
    """One recheck's record; a step that did not pass keeps its last lines, its log and its failing tests. A step
    keeps its batch, "compile" or "integration", as "group" when the result has one (D486). A batched recheck's row
    carries "batch", its rows' work orders, and the record keeps it (D553)."""
    return {"time": when, "M": row["M"], "wo": row["wo"], "overlapping": row["overlapping"], "zones": row["zones"],
            **({"batch": row["batch"]} if "batch" in row else {}),
            "tests": [{"name": result["name"], "result": result["outcome"].lower(),
                       "seconds": round(result["seconds"], 1)} | queue_fields(result)
                      | ({"group": result["group"]} if "group" in result else {})
                      | ({key: result[key] for key in ("failing", "log", "tail") if result.get(key)}
                         if result["outcome"] != "PASS" else {}) for result in results]}


RECHECK_LOGS_KEPT = 60


def keep_recheck_logs(team: Team, M: str, results: list[dict]) -> None:
    """Save each failing step's whole output to land/recheck-logs/ and name its failing tests: zone-tool's records in
    land/itest are per scope and the next recheck overwrites them (moot #3934, 2026-11-12: a Mootx01-App failure at
    730921fee0 reached the finding with no test name and no log). Drops "text" from every result."""
    folder = team.dir / "recheck-logs"
    for result in results:
        text = result.pop("text", None)
        if result["outcome"] == "PASS" or text is None:
            continue
        result["failing"] = failing_test_names(text)[:20]
        try:
            folder.mkdir(exist_ok=True)
            path = folder / f"{M[:10]}-{re.sub(r'[^A-Za-z0-9._-]+', '-', result['name']).strip('-')}.log"
            path.write_text(text)
            result["log"] = str(path)
        except OSError as ex:  # A full disk must not lose the recheck's result.
            result["log_error"] = f"{type(ex).__name__}: {ex}"
    try:
        logs = sorted(folder.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in logs[RECHECK_LOGS_KEPT:]:
            old.unlink()
    except OSError:
        pass


def recheck_findings(tests: list[dict], open_fixes: list[dict]) -> dict:
    changes = {"open": [], "add": [], "close": []}
    for test in tests:
        fixes = [fix["id"] for fix in open_fixes if fix["test"] == test["name"]]
        if test["result"] == "pass":
            changes["close"].extend(fixes)
        elif fixes:
            changes["add"].extend(fixes)
        else:
            changes["open"].append(test["name"])
    return {key: list(dict.fromkeys(values)) for key, values in changes.items()}


def landing_fix_note(team: Team, commit: str) -> str:
    """The FIX-FORWARD line for a test failure at a landing commit. Bob, Q-48 (creator #3848, 2026-11-11): the fix
    work order stays cut from integration and merges the failing landing commit when the cause lives only there.
    Orc-Moot #3976 read Stage 4 step 3 ('the coder never merges landing', a Stage 4 conflict rule) as forbidding it.
    own_base keeps Stage 3 on the fix's own commits after such a merge. Under [land] v55 there is no landing branch:
    the fix is a request in the squash's zone, whose folder already holds the published squash, so no note."""
    if team.v55:
        return ""
    return (f" If the cause is on {team.landing} and not in integration, merge {commit[:10]} into the fix tree "
            f"(Bob, Q-48): Stage 3 reviews only the fix's own commits.")


def open_recheck_finding(team: Team, row: dict, rec: dict, test: dict, when: str) -> None:
    """Create and route one test finding while the caller holds FindingsLock."""
    feature = feature_of(rec)
    items = load_findings(team, feature)
    fid = f"{feature}#{len(items) + 1}"
    wos = [row["wo"], *row["overlapping"]]
    what = (f"{test['name']} {'hangs' if test['result'] == 'hung' else 'fails'} at M {row['M'][:10]} "
            f"after an overlapping landing; overlapping work orders: {', '.join(row['overlapping'])}")
    if test.get("failing"):
        what += f"; failing tests: {', '.join(test['failing'])}"
    if test.get("log"):
        what += f"; log: {test['log']}"
    items.append({"id": fid, "time": when, "by": "recheck", "also": [], "feature": feature, "wos": wos,
                  "zone": rec["zone"], "where": test["name"], "severity": 2, "kind": "test", "what": what,
                  "belongs": "", "state": "open", "fixed_by": None, "closed": None, "reason": None,
                  "test": test["name"], "Ms": [row["M"]]})
    save_findings(team, feature, items)
    team.notify(team.c("orchestrator", "orc") if rec["zone"] == "orc" else f"Coord-{rec['zone']}", "REQUEST",
                f"FIX-FORWARD {fid} | zone {rec['zone']} | test {test['name']} | M {row['M'][:10]} | "
                f"work orders {', '.join(wos)} | {what}. Route as a work order; it lands with "
                f"codeteam-land {team.manifest} land <wo> --fixes {fid}." + landing_fix_note(team, row["M"]))


def apply_recheck_findings(team: Team, row: dict, owner: Callable[[dict], tuple[dict, dict]], tests: list[dict],
                           when: str) -> None:
    """Open, add to and close test findings from one recheck's tests at row["M"]. owner(test) gives the row and the
    landed record a new finding for that failing test is opened against (recheck_owner)."""
    # The lookup and creation share the findings lock so another writer cannot allocate the same id.
    with FindingsLock(team):
        changes = recheck_findings(tests, open_test_findings(all_findings(team)))
        for name in changes["open"]:
            test = next(test for test in tests if test["name"] == name)
            open_recheck_finding(team, *owner(test), test, when)
        for fid in changes["add"]:
            feature = fid.rsplit("#", 1)[0]
            items = load_findings(team, feature)
            if add_recheck_commit(items, fid, row["M"]):
                save_findings(team, feature, items)
    # update_finding takes its own lock; do not nest it under FindingsLock.
    # Keep the closing M so Stage 7 can check whether a candidate includes the passing recheck.
    for fid in changes["close"]:
        update_finding(team, fid, state="closed", closed=when, fixed_by=None, closed_at=row["M"],
                       reason=f"passes at M {row['M'][:10]}")


def complete_recheck(team: Team, row: dict, when: str) -> None:
    try:
        with Lock(team):
            _mark_recheck_done_unlocked(team, read_recheck(team).index(row), when)
            if not row.get("move"):
                # Landing already closed --fixes; register the set for Nagatha only once its recheck is settled.
                after_landing(team, [{key: value for key, value in landed_rec(team, wo).items() if key != "fixes"}
                                     for wo in row.get("set") or [row["wo"]]])
    except Exception as ex:
        team.log({"time": now(), "wos": [row["wo"]], "recheck_bookkeeping_error": f"{type(ex).__name__}: {ex}"})


def recheck_checkout_notice(team: Team, row: dict, result: dict) -> bool:
    """Record a recheck's first failed checkout on the row it is given (the batch's newest) and tell the orchestrator,
    naming every work order of the result's "set"; False when it was told already."""
    with Lock(team):
        rows = read_recheck(team)
        if row not in rows:
            return False
        current = rows[rows.index(row)]
        if "checkout_failed" in current:
            return False
        current["checkout_failed"] = result["time"]
        path = team.dir / "recheck.jsonl"
        temporary = path.with_name(f".{path.name}.tmp")
        temporary.write_text("".join(json.dumps(item) + "\n" for item in rows))
        temporary.replace(path)
    team.notify(team.c("orchestrator", "orc"), "NOTE",
                f"Recheck checkout failed at M {row['M'][:10]} for work orders "
                f"{', '.join(result['set'])}: {' '.join(result['error'].splitlines())}; "
                "the recheck stays pending and is tried again each poll until the checkout works (git's error above "
                "names the cause); Stage 6 waits for it.")
    return True


def recheck_result(team: Team, tree: Path, row: dict) -> dict:
    """A recheck's result at its landing commit: the compile batch, then the integration tests only when every
    compile step passed; its logs kept; R-26's slow-tests flag on it when its test steps ran over the limit."""
    compile, tests = recheck_steps(team, tree, row["zones"], row.get("files", []))
    env = team_env(team, "integration")
    results = step_results(tree, compile, env, concurrent=False, keep_text=True, group="compile")
    if all(result["outcome"] == "PASS" for result in results):
        results.extend(step_results(tree, tests, env, keep_text=True, group="integration"))
    keep_recheck_logs(team, row["M"], results)
    result = integration_result(row, results, now())
    flag = slow_tests_flag(result["tests"])
    if flag:
        result["slow_tests"] = flag
    return result


def recheck_one(team: Team, rows: list[dict]) -> dict:
    """Recheck a batch of pending rows once, at the newest row's landing commit, running integration tests only after
    compilation passes. A pending move row comes alone and is rechecked as its own row; any other batch is rechecked
    as one row with the unions of its rows' zones, files, overlapping work orders and sets (batch_row, D553).

    A recheck whose checkout fails leaves every row pending and is tried again; its first failure is recorded on the
    newest row and told once (codeteam-jj #4022, D371: a recheck that ran nothing is not done). Move rechecks also
    stay pending on findings errors, so Stage 6 cannot bypass the move's outcome; ordinary rechecks complete on those.
    Test steps whose run intervals' union (waits excluded) is over the limit are flagged on the result, pass or fail;
    the flag opens a follow-up only when a work order the recheck covers had Stage 2 tests over the limit, else the
    orchestrator's NOTE says it was load (recheck_slow_report); the recheck goes on (R-26, D564, D566). Every row
    completes with the result's time.
    """
    row = rows[0] if rows[0].get("move") else batch_row(rows)
    result = recheck_at(itest_lock(team.dir), lambda: itest_checkout(team, row["M"]),
                        lambda tree: recheck_result(team, tree, row), CheckoutFailed,
                        lambda ex: integration_result(row, [], now()) | {"checkout": "failed", "error": ex.error,
                                                                         "set": row.get("set") or [row["wo"]]})
    if result.get("checkout") == "failed":
        if recheck_checkout_notice(team, rows[-1], result):
            with (team.dir / "integration-results.jsonl").open("a") as file:
                file.write(json.dumps(result) + "\n")
        return result
    with (team.dir / "integration-results.jsonl").open("a") as file:
        file.write(json.dumps(result) + "\n")
    recheck_slow_report(team, SimpleNamespace(**globals()), result.get("slow_tests"), row)
    owner = recheck_owner(rows, row, lambda name: step_zone(name, is_test_step, lambda n: step_owner(team, n)),
                          lambda wo: landed_rec(team, wo), lambda name: validation_zone(team, name))
    try:
        apply_recheck_findings(team, row, owner, result["tests"], result["time"])
    except Exception as ex:
        team.log({"time": now(), "wos": row.get("batch") or [row["wo"]],
                  "recheck_findings_error": f"{type(ex).__name__}: {ex}"})
        if row.get("move"):
            return result
    for each in rows:
        complete_recheck(team, each, result["time"])
    return result


def run_recheck_tick(team: Team, rows: list[dict]) -> tuple | None:
    name = f"{', '.join(row['wo'] for row in rows)} at M {rows[-1]['M'][:10]}"
    with stage_admit("Stage 5", f"recheck of {name}"):
        started = time.time()
        result = recheck_one(team, rows)
    if result.get("checkout") == "failed":
        return None                     # pending: the runner sleeps a poll before it tries again (D371)
    if rows[0].get("move") and any(row.get("move") and "done" not in row for row in read_recheck(team)):
        return None
    return started, lambda: f"Stage 5 recheck of {name}"


def recheck_ready(team: Team) -> list[dict] | None:
    """The rows the next recheck runs (recheck_batch: a pending move row alone, else every pending row at or behind
    the newest pending landing commit on git's history), or None when nothing is pending or the runner must wait."""
    if halted(team) or runner_unmoved(team, "recheck-run"):
        return None
    rows = read_recheck(team)
    if pending_recheck(rows) is None:
        return None
    batch = recheck_batch(rows, lambda newest, M: git(team.repo, "merge-base", "--is-ancestor", M, newest,
                                                      check=False).returncode == 0)
    return [rows[i] for i in batch] or None


def cmd_recheck_run(team: Team, a) -> None:
    line_buffered_stdout()
    with (team.dir / "recheck-run.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("a recheck runner is already running")
            return
        while True:
            if runner_restart(team, "recheck-run"):
                return
            job = None
            rows = recheck_ready(team)
            if rows is not None:
                if runner_restart(team, "recheck-run"):
                    return
                job = run_recheck_tick(team, rows)
            if runner_restart(team, "recheck-run", job):
                return
            if a.once:
                return
            if job is None:
                time.sleep(int(team.c("poll_s", 15)))


def queue_maintenance(team: Team, once: bool, last_house: float, last_clean: float) -> tuple[float, float]:
    if once or time.time() - last_house > 60:
        last_house = time.time()
        prune_queue(team)
        try:
            features_due_locked(team)
        except Exception as ex:
            print(f"features_due: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
    if not once and time.time() - last_clean > 3600:
        last_clean = time.time()
        try:
            clean_idle(team)
        except (Exception, SystemExit) as ex:      # housekeeping never stops landings (D497); git's die() exits
            print(f"clean_idle: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
    return last_house, last_clean


def advance_queue(team: Team) -> bool:
    """One step of queue-run, its identity retained for the runner's restart notice. The queue is taken in priority
    order (queue_priorities: land-next's entries first, then each class), then queue order, a stable sort (D575). A
    ready owed entry whose members' branches moved past their queued tips is held first (lane_hold_moved_owed), so it is
    not taken and the rest of its batch lands. The first ready entry queued without the owed integration step lands
    alone under Lock (ready_batch). Otherwise every ready entry that owes it goes to queue_batch as one batch, in that
    order: its integration step once, then Stage 4. On a failure, the entries whose diff holds code on the failure's
    path, from the run's record, go back to their zones and the rest land (rule 13, D554).
    queue_batch runs after Lock is released, since its tests run for a long time and it takes Lock itself to land.
    Lands nothing while a restart is pending or, under [land] v55, while integration or base is off its recorded
    position; under [land] v55 a pass that gets past those checks first retries the zones a publish put off or failed
    to move (§9.3): each listed zone that has a folder is tried onto base again (one put off or failed again stays
    listed), and a zone with no folder that holds a failure stays listed, unmoved, until its folder returns or a
    publish's zones omit it (a put-off one with no folder leaves the record)."""
    prune_queue(team)
    with Lock(team):
        if (team.dir / "restart" / "queue-run.json").exists():
            return False
        if positions_hold(team):
            return False
        retry_zone_moves(team)
        queued = {p: json.loads(p.read_text()) for p in entries(team)}
        lane_hold_moved_owed(queued, entry_current, lambda p, e: lane_hold_moved(team, p, e, entry_members(e),
                                                                                 zone_session, lane_branch_head))
        priorities = queue_priorities(team, queued)
        alone, batch = ready_batch(sorted(queued.items(), key=lambda item: priorities[item[0]]))
        if alone is not None:
            # land_entry consumes the queue file, so retain its contents until the boundary check.
            team._restart_job = (time.time(), lambda: f"Stage 4 landing of {queued[alone]['wo']}")
            return land_entry(team, alone) != REFUSED
        if not batch:
            return False
        team._restart_job = (time.time(), lambda: "Stage 2 integration step and Stage 4 landing of "
                                                  + ", ".join(queued[p]["wo"] for p in batch))
    # The module itself, as a namespace queue_batch reads the team-bound functions from at call time.
    return queue_batch(team, batch, SimpleNamespace(**globals()))


def queue_idle_poll(team: Team) -> float | None:
    if halted(team):
        return 30
    if runner_unmoved(team, "queue-run"):
        return int(team.c("poll_s", 15))
    return None


def cmd_queue_run(team, a):
    line_buffered_stdout()
    last_house = last_clean = 0
    while True:
        drive_buildq_restart(team)
        if runner_restart(team, "queue-run"):
            return
        pause = queue_idle_poll(team)
        if pause is not None:
            if a.once:
                return
            time.sleep(pause)
            continue
        last_house, last_clean = queue_maintenance(team, a.once, last_house, last_clean)
        if runner_restart(team, "queue-run"):
            return
        team._restart_job = None
        advanced = advance_queue(team)
        if runner_restart(team, "queue-run", team._restart_job):
            return
        if a.once:
            return
        if advanced:
            continue
        time.sleep(int(team.c("poll_s", 15)))


def cmd_land_one(team, a):
    if v54_unmoved(team):
        die(NOT_MOVED)
    if team.wo_file(a.wo).exists():
        refuse_request_folder(team.wo(a.wo), "land-one lands git work order trees only")
    # land_one takes Lock itself, so the v55 guard's look at the positions takes it first and releases it.
    with Lock(team):
        if positions_hold(team):
            die("the v55 guard holds the queue: integration or base is off its recorded position")
    sys.exit(land_one(team, a.wo, SimpleNamespace(**globals())))


def revert_args(parents: list[str]) -> list[str]:
    return ["revert", *(["-m", "1"] if len(parents) == 2 else []), "--no-edit"]


def cmd_revert(team, a):
    rows = [json.loads(l) for l in (team.dir / "landed.log").read_text().splitlines() if l.strip()]
    row = next((r for r in reversed(rows) if a.wo in r.get("wos", []) and r.get("hash")), None) or \
        die(f"{a.wo} has not landed")
    if git(team.repo, "merge-base", "--is-ancestor", row["hash"], team.integration, check=False).returncode:
        die(f"{a.wo} is not promoted: it cannot be reverted from a tree cut from integration")
    # Inspect before cutting the tree: a squash landing needs no mainline, a two-parent merge needs parent 1.
    args = revert_args(out(team.repo, "rev-list", "--parents", "-n1", row["hash"]).split()[1:])
    rwo = f"revert-{a.wo}"
    wo_cut_git(team, row.get("zone", "orc"), rwo)
    rec = team.wo(rwo)
    env = dict(os.environ, GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    git(rec["tree"], *args, row["hash"], env=env)
    # git's own body names the reverted commit id; keep its subject and name the work order instead.
    git(rec["tree"], "commit", "--amend", "-q", "-m",
        out(rec["tree"], "log", "-1", "--format=%B").splitlines()[0] + f"\n\nThis reverts {a.wo}.\n\n" + MADE_BY, env=env)
    rec["made_by"] = "codeteam-land"
    team.save_wo(rec)
    cmd_land(team, argparse_ns(wo=rwo, with_=[], untested=False))


def argparse_ns(**kw):
    import types
    return types.SimpleNamespace(**kw)
