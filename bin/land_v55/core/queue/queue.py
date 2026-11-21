# The queue section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-3).
# Over 150 lines until land-3 splits it into one file per symbol: land-2 moved the section whole.

# ---------------------------------------------------------------- queue

def entries(team):
    return sorted(p for p in (team.dir / "queue").iterdir() if p.suffix == ".json")


def queue_priorities(team, queued: dict[Path, dict]) -> dict[Path, int]:
    """Each queued entry's priority (entry_priority, D575), from one read of the findings: land-next's "0-" entries
    get -1, ahead of every class. A work order record that cannot be read, or is not an object, fixes nothing."""
    severity = {f["id"]: f["severity"] for f in all_findings(team)
                if f.get("id") and isinstance(f.get("severity"), int)}
    priorities = {}
    for path, entry in queued.items():
        recs = []
        for w in entry.get("wos") or []:
            try:
                rec = json.loads((team.dir / "wo" / f"{w}.json").read_text())
            except (OSError, ValueError, TypeError):
                continue
            if isinstance(rec, dict):
                recs.append(rec)
        priorities[path] = -1 if path.name.startswith("0-") else entry_priority(recs, severity)
    return priorities


def entry_current(e: dict) -> bool:
    """Check for the fields queue_entry writes after Stage 2 and Stage 3 needs; this checks presence, not values."""
    return all(key in e for key in ("wo", "tip", "base", "zones", "review"))


def set_aside_entry(team: Team, p: Path) -> bool:
    """Try to move an entry to queue-stale; return False if the filesystem operation fails."""
    try:
        stale = team.dir / "queue-stale"
        stale.mkdir(exist_ok=True)
        p.rename(stale / p.name)
        return True
    except OSError:
        return False


def prune_entry(team: Team, p: Path) -> list[str]:
    """Prune one entry; return work orders of an unchecked entry only if it was moved aside."""
    try:
        entry = json.loads(p.read_text())
        wos = entry["wos"]
        if all(team.wo_file(w).exists() for w in wos):
            if entry_current(entry):
                return []
            if set_aside_entry(team, p):
                return wos
            return []
        if all((team.dir / "wo" / f"{w}.landed.json").exists() for w in wos):
            p.unlink(missing_ok=True)
            return []
    except (OSError, ValueError, KeyError, TypeError):
        wos = ["(unreadable entry)"]
    if set_aside_entry(team, p):
        try:
            team.notify(team.c("orchestrator", "orc"), "NOTE",
                        f"A landing queue entry named work orders with no record ({', '.join(map(str, wos))}); it is moved "
                        f"to {team.dir / 'queue-stale' / p.name} and the queue goes on. Queue the work order again with land if it is real.")
        except OSError:
            pass
    return []


def prune_queue(team):
    """Try to remove landed-only entries and set aside entries with missing records or unchecked tips.
    A copy left when land-next renames an entry during landing can otherwise stop queue-run on every pass.
    Try to notify the orchestrator about missing records and send one note for unchecked entries moved aside.
    If an unchecked entry cannot be moved and is the first ready entry (not held, reviewed "land") in queue-run's
    take order (D575), queue-run refuses it on every pass; the queue stops behind it until it is moved, held, or
    corrected."""
    unchecked = []
    for p in entries(team):
        unchecked.extend(prune_entry(team, p))
    if unchecked:
        try:
            team.notify(team.c("orchestrator", "orc"), "NOTE",
                        f"Work orders {', '.join(map(str, unchecked))} must each run `land` again because Stage 2 or Stage 3 "
                        f"has no current record for their entries. The entries were moved to {team.dir / 'queue-stale'}.")
        except Exception:
            pass


def entry_path(team, wo):
    for p in entries(team):
        if wo in json.loads(p.read_text())["wos"]:
            return p
    return None


def check_work_order(team: Team, rec: dict) -> list[str]:
    """Refuse edits outside the zone before spending a build slot or merging integration. The zone guard's own
    exceptions hold here too (R-3): the zone's reference docs, and a lock file anywhere unless the manifest's
    orchestrator_owns names it, so a work order can commit the lock its build regenerates (D431; Orc-Moot #4568, D540)."""
    if out(rec["tree"], "status", "--porcelain", "--untracked-files=no"):
        die(f"{rec['wo']}: the tree has uncommitted changes; commit them first")
    files = work_order_files(team, rec)
    if not files and not declares_doc_level(team, rec):
        die(f"{rec['wo']}: nothing to land: no change against {team.integration}. A work order that only states a "
            "document's level lands with `Doc-Level: <repo path> <level>` in its own commit.")
    outside = outside_walls(team, rec, files)
    if outside:
        die(f"{rec['wo']}: changes files outside zone {rec['zone']} (walls):\n  " + "\n  ".join(outside) +
            "\nThose go to their zone as a work order of its own.")
    return files


def outside_walls(team: Team, rec: dict, files: list[str]) -> list[str]:
    """Of files, those outside the work order's zone: not in it, not its reference docs, and not a doc or lock file
    the zone guard lets it edit (check_work_order's rule; doc-fix's too, D574). Nothing for an orc work order."""
    if rec["zone"] == "orc":
        return []
    own_docs = set(zone_docs(team, rec["tree"], rec["zone"]))
    walls = guard_walls(team, rec["zone"])
    return [f for f in files if not in_zone(team, f, rec["zone"]) and f not in own_docs
            and not (walls and (walls.owns_doc(f) or walls.lockfile(f)))]


def declares_doc_level(team: Team, rec: dict) -> bool:
    """Its own commits (or a land --doc-level --doc already recorded) state a level for a named document that exists on integration (a
    fix-forward for a missing Doc-Level line: moot #3882). Such a work order changes no file and lands as docs only;
    docs_pass records the level for the next stamp."""
    text = out(rec["tree"], "log", "--no-merges", "--format=%B", f"{team.integration}..HEAD")
    named = [m.group(1) for m in DOC_LEVEL.finditer(text) if m.group(1)]
    named += [x["doc"] for x in rec.get("doc_level", []) if x.get("doc")]
    return any(git(team.repo, "cat-file", "-e", f"{team.integration}:{path}", check=False).returncode == 0
               for path in named)


def work_order_files(team: Team, rec: dict) -> list[str]:
    own = set(review_files(team, review_range(team, out(rec["tree"], "rev-parse", "HEAD"), [])))
    return [file for file in changed_files(rec["tree"], team.integration) if file in own]


def lane_test_key(zone: str, group: str) -> str:
    """The record key of a lane's own test command. A group other than unit adds zone.mk's ` test-group=<group>`
    word (ZONE_TEST_GROUP_KEY), so an integration run is a group record that never counts as unit evidence."""
    return f"lane {zone}" + (f" test-group={group}" if group != "unit" else "")


def lane_owns_join(team: Team, zone: str) -> str:
    """The lane's owns as the manifest gives them now, joined by ":" as a session's CODETEAM_OWNS is (bin/codeteam's
    launch script). unit_step_keys asks make for the key with it and the refusal's commands carry it, so both name the
    same owns."""
    return ":".join(lane_rec(team, zone).get("owns", []))


def unit_step_keys(team: Team, tree: Path, zone: str, files: Iterable[str] = ()) -> list[str] | None:
    if lane_rec(team, zone).get("test"):
        return [lane_test_key(zone, "unit")]
    keys = []
    env = team_env(team, "unit")
    if kinds_by_name(getattr(team, "m", {}).get("env", {})):
        # The lead's record key carries zone.mk's owns=$(CODETEAM_OWNS), which a lane's session exports as this join
        # and the landing runner lacks; with the switch on Stage 2 takes that record, so the key must match (D495).
        env["CODETEAM_OWNS"] = lane_owns_join(team, zone)
    for folder in unit_folders(team, tree, zone, files):
        # Ask make for its expanded key, including repo overrides. A stdin makefile works with macOS make 3.81.
        result = subprocess.run(
            ["make", "--no-print-directory", "-s",
             *next((["-f", name] for name in ("GNUmakefile", "makefile", "Makefile") if (tree / name).is_file()), []),
             "-f", "-", f"DIR={folder}", "codeteam-unit-key"], cwd=tree, capture_output=True, text=True,
            input="codeteam-unit-key:\n\t@$(info CODETEAM-UNIT-KEY=$(strip $(ZONE_TEST_ONE_KEY))):\n",
            env=env)
        key = next((line.removeprefix("CODETEAM-UNIT-KEY=") for line in result.stdout.splitlines()
                    if line.startswith("CODETEAM-UNIT-KEY=")), "")
        if result.returncode or not key:
            return None                 # no known key can establish evidence; run the zone's unit steps
        keys.append(key)
    return keys


def unit_folders(team: Team, tree: Path, zone: str, files: Iterable[str] = ()) -> list[str]:
    """The DIRs whose clean unit records prove zone's units: its test roots that files reach (test_folders). With
    CODETEAM_KINDS_BY_NAME=1, a lane that owns test files in none of its roots (codeteam-jj's tests/unit/land-*.py;
    Orc-Codeteam-jj #4441, D507) proves its units with its root run alone: `zone-test-one DIR=.` runs every owned
    test once (zone-tool test-one), the roots' tests included. Off, the roots: Stage 2 runs tests/unit itself."""
    roots = test_folders(team, tree, zone, "unit", files)
    if kinds_by_name(getattr(team, "m", {}).get("env", {})) and loose_owned_tests(
            Path(tree), team.zones.get(zone, []), test_folders(team, tree, zone, "unit"), unit_plan()):
        return ["."]
    return roots


def unit_plan() -> Callable[[Path, str], list]:
    """zone-tool's runs for an owned file in a unit run with the switch on (D507): empty when the file is no test."""
    zt = zone_tool()
    return lambda path, rel: zt._test_one_plan(path, rel, True, "unit", True)[0]


def unit_record_steps(team: Team, tree: Path, zone: str, files: Iterable[str], cls: str) -> list[tuple[str, str]]:
    """The steps that make the records unit_step_keys looks for (D495): the root run when that is the evidence (D507),
    else the zone's unit steps, at class cls. The switch-on refusal prints their commands at class dev, one per line;
    a set member with no record at its own tip runs them on the set's merged tips at class land (D547). Each carries
    CODETEAM_KINDS_BY_NAME=1: a session started before the switch lacks it and would make a record under another key
    (Orc-Moot #4475, D514); a queued job takes the submitter's environment. They carry CODETEAM_OWNS too: a session
    keeps the owns it was launched with, and after a manifest owns change its record would name the old ones
    (Orc-Codeteam-jj #4499, D519)."""
    files = list(files)
    if not lane_rec(team, zone).get("test") and unit_folders(team, tree, zone, files) == ["."]:
        steps = [(f"tests {zone} (.)", team.c("test", TEST_TEMPLATE).replace("{dir}", ".")
                  .replace("{zone}", shlex.quote(zone)).replace("{cls}", cls))]
    else:
        steps = zone_tests(team, tree, zone, cls, files=files)
    owns = shlex.quote(lane_owns_join(team, zone))
    return [(name, f"CODETEAM_KINDS_BY_NAME=1 CODETEAM_OWNS={owns} {cmd}") for name, cmd in steps]


def commit_record(tree: str | Path, commit: str, key: str) -> int:
    """Ask zone-tool for the newest clean unit evidence at this exact commit and key."""
    return subprocess.run([HERE / "zone-tool", "commit-record", commit, "--key", key],
                          cwd=tree, capture_output=True, text=True).returncode


def current_units(team: Team, tree: Path, zone: str, files: Iterable[str] = ()) -> bool:
    keys = unit_step_keys(team, tree, zone, files)
    if keys is None:
        return False
    commit = out(tree, "rev-parse", "HEAD")
    return units_pass(commit_record(tree, commit, key) for key in keys)


def test_units(team: Team, rec: dict, zone: str | None = None, files: Iterable[str] = ()) -> None:
    """The units of zone (default the record's own) in rec's tree; the results are saved in rec, whose zone stays
    its own. A set tests each member's zone in the first member's tree (Orc-Moot #4053, D382: a copy of the first
    record carrying another member's zone was saved over the first one's record). files: what the landing changed,
    for the packages below a plain owned folder (D460, D527); each caller passes them."""
    if not stage2_steps(team, rec, zone_tests(team, rec["tree"], zone or rec["zone"], "land", files=files), "unit"):
        sys.exit(GATE)


def stage2_record(results: list[dict], group: str | None = None) -> list[dict]:
    """A step the machine stopped is recorded by what stopped it, "disk" or "cache", not "fail" (Orc-Moot #4108 and
    #4125, D402 and D406). A step that waited for the build queue carries that wait as "queued", which its
    "seconds" include (D433), and a step whose zone-tool output gives its run carries it as "ran" (R-26) and the
    build within that run as "build" (D585); its "start" and "end" place that run on the clock (D564). Each row
    carries its batch as "group" ("compile", "unit" or "integration") when one is given, so a zone's unit run and
    its integration run of the same folders read as two batches, not one step run twice (D486). A step whose output
    named test records carries their paths as "records", which the landing copies into land/ (keep_stage2_records,
    D554)."""
    return [{"step": result["name"], "result": result.get("stopped_by") or result["outcome"].lower(),
             "seconds": round(result["seconds"], 1)} | queue_fields(result)
            | ({"records": result["records"]} if result.get("records") else {})
            | ({"group": group} if group is not None else {}) for result in results]


def queue_fields(result: dict) -> dict:
    """A step result's "queued" (its build-queue wait, D433), "ran" (zone-tool's run, R-26), "build" (the build
    within that run, D585), and "start" and "end" (epoch seconds, D564), each only when the result has it; a value
    of 0 is kept. Stage 2 rows (stage2_record) and recheck rows (integration_result) carry them all."""
    return {key: result[key] for key in ("queued", "ran", "build", "start", "end") if result.get(key) is not None}


SLOW_TESTS_LIMIT_S = 900        # R-26: a landing's tests may run 15 minutes, waits excluded


def step_run_seconds(row: dict) -> float:
    """A step's run time (R-26): its own run as zone-tool gave it ("ran"), else its seconds less its build-queue
    wait; less its build either way, never below 0. A row without "build" counts its whole run (D585)."""
    build = row.get("build") or 0
    if "ran" in row:
        return max(0.0, row["ran"] - build)
    return max(0.0, row["seconds"] - (row.get("queued") or 0) - build)


ZONE_TEST_PREFIXES = ("tests ", "rits ")     # a zone's test step; a calling zone's RIT step (codeteam_rit_steps)


def is_test_step(name: str) -> bool:
    """True for a zone's test step ("tests <zone> (...)"), a calling zone's RIT step ("rits <zone> (...)", D491) or
    a repo test folder ("unit tests (tests/unit)") (R-26; RIT steps since Orc-Codeteam-jj #4501, D521)."""
    return name.startswith(ZONE_TEST_PREFIXES) or re.fullmatch(r"\S+ tests \(.+\)", name) is not None


def step_owner(team, name: str) -> str:
    """The zone whose tests a test step ran: the zone it names, or the zone owning its folder, else "orc" (R-26)."""
    if name.startswith(ZONE_TEST_PREFIXES):
        return name.split(" ", 1)[1].split(" (", 1)[0]
    return zone_of_file(team, name.split(" (", 1)[1][:-1]) or "orc"


def slow_tests_flag(rows: list[dict]) -> dict | None:
    """The flag when the test steps ran over SLOW_TESTS_LIMIT_S, with every test step slowest first; else None
    (R-26). Their run time is the union of their run intervals (test_run_s, D564): steps side by side count once and
    serial steps add. Takes Stage 2 rows ("step") and recheck rows ("name"). A step's build is not counted
    (step_run_seconds); a row that carries it shows it apart as "build_s" (D585)."""
    total = test_run_s(rows, is_test_step, step_run_seconds)
    if total <= SLOW_TESTS_LIMIT_S:
        return None
    tests = [(row.get("step") or row.get("name"), row) for row in rows]
    steps = [{"step": name, "run_s": round(step_run_seconds(row), 1), "queued_s": round(row.get("queued") or 0, 1)}
             | ({"build_s": round(row["build"], 1)} if "build" in row else {})
             for name, row in tests if is_test_step(name)]
    return {"total_s": round(total, 1), "limit_s": SLOW_TESTS_LIMIT_S,
            "steps": sorted(steps, key=lambda step: -step["run_s"])}


def slow_tests_path(team) -> Path:
    """The slow-tests follow-ups, a list of entries (R-26)."""
    return team.dir / "slow-tests.json"


def load_slow_tests(team) -> list[dict]:
    """The slow-tests follow-ups; [] when the file is missing or does not parse (R-26)."""
    try:
        return json.loads(slow_tests_path(team).read_text())
    except (OSError, ValueError):
        return []


def zone_session(team, zone: str) -> str:
    """The session that takes a zone's work: the orchestrator for "orc", else the zone's coordinator (R-26)."""
    return team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}"


def designer_session(team) -> str:
    """The team's first designer, who reviews a follow-up's report; the orchestrator when there is none (R-26)."""
    return next((a["name"] for a in team.m.get("assistants") or [] if a.get("role") == "designer"),
                team.c("orchestrator", "orc"))


def followup_zone(team, step: str, own: str | None, changed: Iterable[str]) -> str:
    """The zone that gets a slow landing's follow-up (R-26): the slowest step's zone when it holds a file the landing
    changed, or when the work order's own zone is not known; otherwise the work order's own zone, whose change made
    the landing wide (Bob, Q-slow-owner (b), creator #4612, D548: moot's tooling change reached 39 zones and
    GeniusLocusKit got slow#17 for its own step, which the change never touched). "orc", step_owner's zone for a
    folder no zone owns, holds a changed file that no zone owns."""
    slowest = step_owner(team, step)
    if not own or own == slowest:
        return slowest
    if slowest == "orc":
        held = any(zone_of_file(team, f) is None for f in changed)
    else:
        held = any(in_zone(team, f, slowest) for f in changed)
    return slowest if held else own


def open_slow_followup(team, flag: dict, source: dict, when: str, changed: Iterable[str]) -> tuple[dict, bool]:
    """Open a follow-up for followup_zone's zone (source's "zone" is the work order's own; changed, the files the
    landing changed), unless that zone has one open, or one whose report on the same slowest step landed within
    REPEAT_HOURS, which records the flag under `seen_again` instead: (entry, opened) (R-26: one open follow-up per
    zone; D499, D548)."""
    zone = followup_zone(team, flag["steps"][0]["step"], source.get("zone"), changed)
    with FindingsLock(team):
        items = load_slow_tests(team)
        found = next((x for x in items if x.get("zone") == zone and x.get("state") == "open"), None)
        if found:
            return found, False
        repeat = reported_repeat(items, zone, flag["steps"][0]["step"], when)
        if repeat:
            repeat.setdefault("seen_again", []).append({"when": when, "from": source, "total_s": flag["total_s"]})
            save_record(slow_tests_path(team), items)
            return repeat, False
        n = 1 + max((int(x["id"][5:]) for x in items if re.fullmatch(r"slow#\d+", x.get("id", ""))), default=0)
        entry = {"id": f"slow#{n}", "zone": zone, "opened": when, "from": source, "total_s": flag["total_s"],
                 "steps": flag["steps"], "state": "open", "closed": None, "closed_by": None}
        save_record(slow_tests_path(team), items + [entry])
    return entry, True


def slowest_steps(steps: list[dict]) -> str:
    """The three slowest test steps with their run minutes, for the slow-tests texts (R-26)."""
    return ", ".join(f"{s['step']} {s['run_s'] / 60:.1f} min" for s in steps[:3])


def slow_followup_request(team, entry: dict) -> str:
    """The REQUEST that routes a slow-tests follow-up to its zone as a work order (R-26). A follow-up that went to
    the work order's own zone, not the slowest step's, says why (D548)."""
    source = entry["from"]
    slowest = step_owner(team, entry["steps"][0]["step"])
    why = ("" if slowest == entry["zone"] else
           f" Its slowest tests are zone {slowest}'s, which holds no file this landing changed, so the follow-up is "
           "this work order's zone's: find what in its change made the landing reach that far.")
    return (f"SLOW TESTS FOLLOW-UP {entry['id']} | zone {entry['zone']} | ran in {source['wo']} at Stage "
            f"{source['stage']}, commit {source['commit'][:10]} | tests ran {entry['total_s'] / 60:.1f} min of run "
            f"time (R-26 limit 15) | slowest: {slowest_steps(entry['steps'])}.{why} Route it as a work order: find "
            "why these tests take that long and write it up in a report; the team's designer reviews it and takes it "
            f"to Bob if it needs a rule change. Land it with codeteam-land {team.manifest} land <wo> --fixes "
            f"{entry['id']}, which closes the follow-up. Nothing is held.")


def slow_tests_note(head: str, stage_label: str, flag: dict, followup: str) -> str:
    """The orchestrator's NOTE that a landing's tests ran over the limit (R-26)."""
    return (f"SLOW TESTS {head}: {stage_label} tests ran {flag['total_s'] / 60:.1f} min of run time (waits "
            f"excluded, steps side by side counted once; R-26 limit 15); slowest: {slowest_steps(flag['steps'])}; "
            f"{followup}; a flag, not a hold.")


def report_slow_tests(team, flag: dict | None, head: str, stage_label: str, source: dict,
                      changed: Iterable[str] = (), *,
                      request: Callable[[object, dict], str] = slow_followup_request) -> None:
    """Open or find the zone's follow-up (open_slow_followup: source carries the work order's own zone, changed the
    files the landing changed; v5.5's G4 and G7 sources carry no zone, so they pass none), tell the zone only when it
    was opened, with request(team, entry) as the REQUEST (slow_followup_request by default; a zone's ZITs pass
    slow_squash_request), and the orchestrator either way; logs any error and never raises (R-26: a flag, never a
    hold)."""
    if flag is None:
        return
    try:
        entry, opened = open_slow_followup(team, flag, source, now(), changed)
        if opened:
            team.notify(zone_session(team, entry["zone"]), "REQUEST", request(team, entry))
        if opened:
            followup = f"follow-up {entry['id']} opened for zone {entry['zone']}"
        elif entry.get("state") == "open":
            followup = f"follow-up {entry['id']} is already open for zone {entry['zone']}"
        else:
            followup = (f"same slowest step as {entry['id']}, whose report landed in {entry['closed_by']}: no new "
                        f"follow-up within {REPEAT_HOURS} h of it, recorded on {entry['id']}")
        team.notify(team.c("orchestrator", "orc"), "NOTE", slow_tests_note(head, stage_label, flag, followup))
    except Exception as ex:
        team.log({"time": now(), "slow_tests_error": f"{type(ex).__name__}: {ex}"})


def close_slow_followups(team, rec: dict, when: str) -> None:
    """Close each open follow-up the landed work order fixes and tell the designer to review its report (R-26).
    An id that is absent or no longer open is left as it is, with no write and no NOTE, so a --with set whose members
    all carry one id closes it once, by the first member landed, and the designer hears once."""
    for fid in rec.get("slow_fixes") or []:
        with FindingsLock(team):
            items = load_slow_tests(team)
            item = next((x for x in items if x.get("id") == fid and x.get("state") == "open"), None)
            if item is None:
                continue
            item.update(state="closed", closed=when, closed_by=rec["wo"])
            save_record(slow_tests_path(team), items)
        team.notify(designer_session(team), "NOTE",
                    f"{fid}'s report landed in {rec['wo']}: review it and take it to Bob if it needs a rule change")


# What Stage 2 prints for each infrastructure stop, after the steps it names (stage2_steps, D402 and D406).
STOP_NOTICES = {
    "disk": ("DISK: {steps} stopped on a full disk (No space left on device): the machine, not the work order, and "
             "not a test failure. Nothing was queued and there is nothing to fix. Run land again once `df -h` shows "
             "space (Time Machine's hourly snapshot holds deleted files from :00 until its backup ends); if it fails "
             "the same way with space free, it is a test failure."),
    "cache": ("CACHE: {steps} stopped on an error in the machine's shared Swift compile cache: "
              "the machine, not the work order, and not a test failure. Nothing was queued and there is nothing to "
              "fix. Run land again; if it fails the same way twice, tell Orc-Codeteam."),
}


def stage2_steps(team: Team, rec: dict, steps: list[tuple[str, str]], group: str, *, concurrent: bool = True,
                 kind: str | None = None) -> bool:
    """Persist the batch in submission order, including failures, before returning its gate result. Its rows carry
    kind, else group, as "group" (D486); the steps run in group's environment. Committed files the batch changed are
    restored as committed (restore_build_changes). A step whose output reports a full disk or
    a compile cache error is named as an infrastructure stop; the land still exits 3, as SPEC v5.4 Stage 2 step 7
    says (D402, D406)."""
    results = []
    before = changed_tracked(rec["tree"])
    ok, lines = run_steps(rec["tree"], steps, team_env(team, group), concurrent=concurrent, on_result=results.append)
    order = {name: i for i, (name, _) in enumerate(steps)}
    results.sort(key=lambda result: order[result["name"]])
    rec.setdefault("stage2", []).extend(stage2_record(results, kind or group))
    team.save_wo(rec)
    print("\n".join(lines))
    for stopper, notice in STOP_NOTICES.items():
        stopped = [result["name"] for result in results if result.get("stopped_by") == stopper]
        if stopped:
            print(notice.format(steps=", ".join(stopped)), flush=True)
    stale = made_stale(team, rec, restore_build_changes(rec, before))
    if stale:
        rec["stage2"].append({"step": "committed lock files current", "result": "fail", "seconds": 0.0,
                              "group": kind or group})
        team.save_wo(rec)
        print(f"FAIL {rec['wo']}: its build rewrote {', '.join(stale)}, which this work order made stale: it changes "
              f"the manifest that feeds it ({', '.join(sorted({LOCK_MANIFESTS[os.path.basename(f)] for f in stale}))}). "
              "Commit the regenerated file with this work order, or, when another zone owns it, land with that zone's "
              "work order as a set; then run land again.", flush=True)
        return False
    return ok


# A lock file and the manifest it is generated from (made_stale, D431).
LOCK_MANIFESTS = {"Cargo.lock": "Cargo.toml", "Package.resolved": "Package.swift", "package-lock.json": "package.json",
                  "yarn.lock": "package.json", "pnpm-lock.yaml": "package.json", "uv.lock": "pyproject.toml",
                  "poetry.lock": "pyproject.toml", "go.sum": "go.mod"}


# What a lock records from its manifest (lock_inputs, D441). Package.swift is code and go.mod is nearly all inputs:
# with no list here, the whole text counts.
LOCK_INPUTS = {
    "Cargo.toml": ("package.name", "package.version", "dependencies", "dev-dependencies", "build-dependencies",
                   "target", "patch", "replace", "workspace.members", "workspace.exclude", "workspace.dependencies",
                   "workspace.package.version"),
    "pyproject.toml": ("project.name", "project.version", "project.requires-python", "project.dependencies",
                       "project.optional-dependencies", "dependency-groups", "tool.uv", "tool.poetry.name",
                       "tool.poetry.version", "tool.poetry.dependencies", "tool.poetry.dev-dependencies",
                       "tool.poetry.group", "tool.poetry.extras", "tool.poetry.source"),
    "package.json": ("name", "version", "license", "bin", "engines", "os", "cpu", "workspaces", "dependencies",
                     "devDependencies", "optionalDependencies", "peerDependencies", "peerDependenciesMeta",
                     "bundleDependencies", "bundledDependencies", "overrides", "resolutions", "pnpm"),
}


def lock_inputs(name: str, text: str | None):
    """The parts of a manifest named `name` that its lock records (LOCK_INPUTS), to compare two versions: a
    description, say, is not one. None for no manifest; the whole text for a manifest with no list or one that does
    not parse."""
    if text is None:
        return None
    keys = LOCK_INPUTS.get(name)
    if keys is None:
        return text
    try:
        data = json.loads(text) if name.endswith(".json") else tomllib.loads(text)
    except ValueError:
        return text

    def at(path):
        node = data
        for part in path.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return node
    return {key: at(key) for key in keys}


def made_stale(team: Team, rec: dict, rewritten: list[str]) -> list[str]:
    """The lock files among those a Stage 2 build rewrote that the work order made stale: its own changes include a
    manifest that feeds the lock, in the lock's folder or below it, and change what the lock records from it
    (lock_inputs) (Orc-Tessera #4210, D431: a crate joined the workspace with no lock entry, the build regenerated
    Cargo.lock, Stage 2 passed, and every lane's build has rewritten the promoted lock since). A lock that was already
    stale on integration stays a notice (restore_build_changes, D345), so one stale lock never fails every gate, and
    so does a manifest change the lock does not record, such as a description (codeteam-jj S-12, D441). Unreadable
    history fails nothing."""
    locks = [f for f in rewritten if os.path.basename(f) in LOCK_MANIFESTS]
    if not locks:
        return []
    tree = rec["tree"]
    try:
        base = own_base(team, tree)
        own = changed_files(tree, base)
    except (subprocess.CalledProcessError, OSError):
        return []

    def text_at(rev, f):
        shown = git(tree, "show", f"{rev}:{f}", check=False)
        return shown.stdout if shown.returncode == 0 else None

    def changes_inputs(f):
        name = os.path.basename(f)
        return lock_inputs(name, text_at(base, f)) != lock_inputs(name, text_at("HEAD", f))

    def feeds(lock):
        folder = os.path.dirname(lock)
        return any(os.path.basename(f) == LOCK_MANIFESTS[os.path.basename(lock)]
                   and (not folder or f.startswith(folder + "/")) and changes_inputs(f) for f in own)
    try:
        return [lock for lock in locks if feeds(lock)]
    except OSError:
        return []


def changed_tracked(tree: str | Path) -> set[str]:
    """Committed files changed in the tree; none when git cannot read it (the restore must never fail a gate)."""
    if not Path(tree).is_dir():
        return set()
    try:
        r = git(tree, "diff", "--name-only", "HEAD", check=False)
    except OSError:
        return set()
    return set(r.stdout.splitlines()) if r.returncode == 0 else set()


def restore_build_changes(rec: dict, before: set[str]) -> list[str]:
    """Put back committed files a Stage 2 build changed: a cargo build rewrites a stale Cargo.lock, and the change
    then stops `git merge integration` in the tree, or a set's checkout back to its branch (tessera #3945,
    2026-11-12: r24-vcs-tools-switch's merge failed with no conflict to act on). Landing takes the commit, never the
    tree, so nothing the build wrote could land; files changed before the batch are left alone."""
    changed = sorted(changed_tracked(rec["tree"]) - before)
    if changed:
        git(rec["tree"], "checkout", "-q", "HEAD", "--", *changed)
        print(f"{rec['wo']}: the build changed {', '.join(changed)}, which the commit holds; restored as committed. "
              f"A build that rewrites a committed file means the file is stale at "
              f"{out(rec['tree'], 'rev-parse', '--short=10', 'HEAD')}: the zone that owns it commits the regenerated one.")
    return changed


def merge_failure(tree: str | Path, result: subprocess.CompletedProcess) -> str:
    """Why a merge in a work order tree failed: its conflicted files, or, when there are none (git refused to start,
    say over a local change), git's own words. tessera #3945: an empty 'conflicts in:' list named nothing."""
    files = out(tree, "diff", "--name-only", "--diff-filter=U")
    if files:
        return f"conflicts in:\n{files}"
    said = "\n".join(f"  {line}" for line in f"{result.stderr or ''}\n{result.stdout or ''}".strip().splitlines()[-12:])
    return f"failed with no conflicted file; git said:\n{said or '  nothing'}"


def make_has_check(returncode: int, stderr: str) -> bool:
    return returncode == 0 or "No rule to make target" not in stderr


def has_zone_check(check_cmd: str, make_check: bool) -> bool:
    return bool(check_cmd) or make_check


def zone_check_steps(zone_dirs: dict[str, list[str]], zones: Iterable[str], zone_tool: str,
                     check_cmd: str) -> list[tuple[str, str]]:
    steps, emitted = [], set()
    for zone in zones:
        for folder in zone_dirs.get(zone, []):
            if folder in emitted:
                continue
            emitted.add(folder)
            # Enable checks despite team_env's test default and pin the command so inherited values cannot select it.
            steps.append((f"compile {zone} ({folder})",
                          f"ZONE_CHECK=1 ZONE_CHECK_CMD={shlex.quote(check_cmd)} "
                          f"{shlex.quote(zone_tool)} check {shlex.quote(folder)}"))
    return steps


def compile_steps(team: Team, tree: str | Path, zones: Iterable[str]) -> list[tuple[str, str]]:
    steps = []
    check = team.c("check", None)
    if check != "":
        slot = check_slot_steps(team, tree, zones)
        if slot is not None:
            steps.extend(slot)
        else:
            check = default_check(tree) if check is None else check
            if check:
                steps.append(("type check", check))
    gates = team.c("gates", None)
    if gates is None and run(tree, "make", "-n", "check-gates", check=False).returncode == 0:
        gates = "make --no-print-directory check-gates BASE={integration}"
    if gates:
        steps.append(("repo gates", gates.replace("{integration}", team.integration).replace("{target}", team.integration)))
    return steps


def repo_test_steps(tree: str | Path, folder: str, group: str, cls: str, zone_tool: str,
                    files: list[str] | None = None, docs: tuple[str, ...] = (".md",)) -> list[tuple[str, str]]:
    """One queued step that runs the folder's top-level .py and .sh scripts (the pytest ones through pytest). files,
    what the landing changed, keeps only the scripts that reach a changed file (reaching_tests; D491): a narrowed set
    names its pytest files instead of the folder, and its record key ends ` only=<names>`; no script reaching one, no
    step. None, or a selection of every script, runs the whole folder."""
    path = Path(tree) / folder
    if not path.is_dir():
        return []
    scripts = sorted(p.name for p in [*path.glob("*.py"), *path.glob("*.sh")]
                     if p.is_file() and p.name not in ("conftest.py", "__init__.py"))
    selected = None if files is None else reaching_tests(tree, folder, files, docs)
    chosen = scripts if selected is None else [name for name in scripts if str(Path(folder) / name) in selected]
    narrowed = chosen != scripts
    pytest_files = [name for name in chosen
                    if fnmatch.fnmatch(name, "test_*.py") or fnmatch.fnmatch(name, "*_test.py")]
    pytest_args = " ".join(shlex.quote(str(Path(folder) / name)) for name in pytest_files) if narrowed \
        else shlex.quote(folder)
    commands = [f"python3 -m pytest -q {pytest_args}"] if pytest_files else []
    commands.extend(f"{'python3' if name.endswith('.py') else 'sh'} {shlex.quote(str(Path(folder) / name))}"
                    for name in chosen if name not in pytest_files)
    if not commands:
        return []
    # Keep running after a failure so one folder's record covers every runnable test.
    inner = "rc=0; " + "; ".join(f"{command} || rc=1" for command in commands) + "; exit $rc"
    key = f"repo {folder} test-group={group}" + (f" only={','.join(chosen)}" if narrowed else "")
    return [(f"{group} tests ({folder})", f"{shlex.quote(zone_tool)} job submit --class {cls} --wait 0 --key "
             f"{shlex.quote(key)} -- sh -c {shlex.quote(inner)}")]


def repo_integration_steps(tree: str | Path, folder: str, cls: str, zone_tool: str, files: list[str] | None = None,
                           docs: tuple[str, ...] = (".md",)) -> list[tuple[str, str]]:
    if files is None:
        return repo_test_steps(tree, folder, "integration", cls, zone_tool)
    return repo_test_steps(tree, folder, "integration", cls, zone_tool, files=files, docs=docs)


def check_integration(team: Team, rec: dict, only_docs: bool, files: list[str] | None = None,
                      base: str | None = None) -> list[str]:
    """Stage 2 at land: check ruling numbers, compile, then run the repo's unit tests (only with CODETEAM_KINDS_BY_NAME
    off: on, units are the lead's record, D495). No integration test step runs here: queue-run runs it once for the
    batch of ready entries (rule 13, D554). Returns the zones the change reaches. files: what the check
    reaches from, default the record's own; a set passes its merged files without saving them in the first member's
    record (D382). base: the commit files were measured from, which lets reach read a changed Cargo.lock (D486)."""
    if dup := duplicate_rulings(rec["tree"]):
        die(f"FAIL numbered entry used twice: {', '.join(dup)} (R-21)", GATE)
    if only_docs:
        return []
    files = rec["files"] if files is None else files
    zones = reach(team, rec["tree"], files, base=base)
    if not stage2_steps(team, rec, compile_steps(team, rec["tree"], zones), "integration", concurrent=False,
                        kind="compile"):
        sys.exit(GATE)
    if not kinds_by_name(getattr(team, "m", {}).get("env", {})):
        steps = repo_test_steps(rec["tree"], team.c("unit_tests", "tests/unit"), "unit", "land", str(HERE / "zone-tool"))
        if steps and not stage2_steps(team, rec, steps, "unit"):
            sys.exit(GATE)
    return zones


def queue_notices(team: Team, rec: dict, a) -> None:
    rec["interface"] = interface_changes(team, rec)
    try:
        rec["api"] = api_delta(team, rec)
    except Exception as e:               # informational: never stops a landing
        rec["api"] = {"removed": [], "changed": [], "added": [], "error": f"{type(e).__name__}: {e}"}
    told = set(rec.get("interface_told", []))
    for sym, zones in rec["interface"].items():
        for z in zones:
            if f"{sym}|{z}" in told:
                continue                # a retry must not repeat an interface notice
            told.add(f"{sym}|{z}")
            team.notify(f"Coord-{z}", "NOTE", f"Interface change coming from zone {rec['zone']} ({rec['wo']}): {sym}. "
                                              "Do not add callers to the old form; your work continues.")
    rec["interface_told"] = sorted(told)
    tag_wo(team, rec, getattr(a, "feature", None), getattr(a, "fixes", None), replace=True)
    if getattr(a, "doc_level", None):
        rec.setdefault("doc_level", []).append({"level": a.doc_level, "doc": getattr(a, "doc", None)})


def put_back_set_merge(rec: dict) -> None:
    """Put a tree that a dead land left on its landing set's merge back on its branch, before this land reads it.
    check_combined_members' finally does that when a land ends, SIGTERM and SIGHUP included, but not after SIGKILL, and
    not when the checkout itself fails: in the 09:00 disk-full window it left server's and sync's trees on their
    merges, and the next land of server was refused for its partner's docs file (Orc-Tessera #4106, D401). Called
    only inside stage_admit, which has refused every live land holding this work order, so no live run owns the
    merge. Only a tree whose HEAD is its branch's tip, or merge commits along the first parent on top of it, with no
    tracked change and no merge under way, is put back; any other state is left as it is."""
    tree, branch = rec.get("tree"), rec.get("branch")
    if not tree or not branch or not Path(tree).is_dir():
        return
    if git(tree, "symbolic-ref", "-q", "HEAD", check=False).returncode == 0:
        return                                          # on a branch: the usual case
    tip = git(tree, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    head = git(tree, "rev-parse", "-q", "--verify", "HEAD", check=False).stdout.strip()
    if not tip or not head:
        return
    if head != tip:
        line = [row.split() for row in
                out(tree, "rev-list", "--first-parent", "--parents", "-n", "100", f"{tip}..{head}").splitlines()]
        if not line or any(len(row) < 3 for row in line) or line[-1][1] != tip:
            return
    if (git(tree, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
            or out(tree, "status", "--porcelain", "--untracked-files=no")):
        return
    git(tree, "checkout", "-q", branch)
    print(f"{rec['wo']}: its tree was left on a landing set's merge ({head[:10]}) by a land no longer running; "
          f"put back on {branch} ({tip[:10]})", flush=True)


def _refuse_unlandable_set(team: Team, names: list[str]) -> list[dict]:
    """Refuse a landing set that names a work order twice or one already queued, a member that is a jj request
    folder, or an orc set the v5.4 rules refuse; else the members' records, before any is checked or merged. A queued
    work order whose entry's branches moved past their queued tips is told to cancel the entry and land again."""
    if len(set(names)) != len(names):
        die("a work order occurs more than once in the landing set")
    for wo in names:
        if p := entry_path(team, wo):
            moved = lane_entry_moved(team, entry_members(json.loads(p.read_text())), lane_branch_head)
            die(f"{wo} is already queued" + "".join(
                f"; {w}'s branch moved past the queued tip ({tip[:10]} -> {head[:10]}): land-cancel {wo}, then land {wo}"
                for w, head, tip in moved))
    records = [team.wo(wo) for wo in names]
    for rec in records:
        refuse_request_folder(rec, "land checks and queues git work order trees only")
    refusal = v54_orc_refusal(team, names)
    if refusal:
        die(refusal)
    return records


def _prove_units(team: Team, rec: dict, files: list[str], by_name: bool, alone: bool) -> None:
    """A building member's unit proof, unless its tree has a current unit record. Switch on: a lone work order is
    refused, naming the record commands (D495); a set member is marked `units_on_merge`, and its units run once on the
    set's merged tips (Bob, Q-set-units (a), D547: one member's code may need another's, so it can never make a record
    at its own tip). Switch off: its unit tests run in its own tree (a lone work order; a set runs them once on its
    merged tips, Q-52)."""
    if current_units(team, Path(rec["tree"]), rec["zone"], files):
        return
    if by_name and not alone:
        rec["units_on_merge"] = True
        return
    if by_name:
        die(unit_record_refusal(
            rec["wo"], rec["zone"], out(rec["tree"], "rev-parse", "HEAD"),
            unit_step_keys(team, Path(rec["tree"]), rec["zone"], files),
            [cmd for _, cmd in unit_record_steps(team, Path(rec["tree"]), rec["zone"], files, "dev")]))
    test_units(team, rec, files=files)


def checked_members(team: Team, names: list[str]) -> list[tuple[dict, str | None]]:
    """Each member with what it lands as: 'docs-only' or 'comment-only' (no build, no tests: D412), 'test-move' (no
    build; its moved tests run in the integration step or at Stage 6: D576), or None."""
    _refuse_unlandable_set(team, names)
    records = [team.wo(wo) for wo in names]
    for rec in records:
        put_back_set_merge(rec)
    if refusal := carried_check(team, records, open_records, entry_path):
        die(refusal)
    stage2 = []
    for rec in records:
        rec["stage2"] = stage2
        rec.pop("slow_tests", None)     # R-26: a flag describes this attempt's Stage 2 only
        rec.pop("units_on_merge", None)     # D547: so is the mark that its units run on the merged tips
        rec.pop("moved_tests", None)        # D576: and the test moves no_build_kind read in this attempt
    members = []
    # Switch off: a set's unit tests run once, on its merged tips (Bob, 2026-11-11, Q-52). Switch on: no unit test
    # runs for a member that has the lead's clean unit record in its own tree; a lone work order without one is
    # refused (D495), and a set member without one is unit-tested on the merged tips (Bob, Q-set-units (a), D547).
    alone = len(records) == 1
    by_name = kinds_by_name(getattr(team, "m", {}).get("env", {}))
    try:
        for rec in records:
            files = check_work_order(team, rec)     # no files: a Doc-Level declaration only, which tests nothing
            no_build = no_build_kind(team, rec, files)
            if (by_name or alone) and not no_build:
                _prove_units(team, rec, files, by_name, alone)
            members.append((rec, no_build))
    finally:
        for rec in records:
            team.save_wo(rec)
    return members


def merge_checked_base(team: Team, rec: dict, base: str, only_docs: str | bool | None, test: bool = True) -> None:
    before = out(rec["tree"], "rev-parse", "HEAD")
    merged = git(rec["tree"], "merge", "--no-edit", base, check=False)
    if merged.returncode:
        print(f"{rec['wo']}: merging {team.integration} {merge_failure(rec['tree'], merged)}\n"
              "Resolve it and commit, then run land again.")
        sys.exit(CONFLICT)
    # With CODETEAM_KINDS_BY_NAME on, Stage 2 runs no unit tests, so the merge reruns none either (D495).
    if test and not only_docs and not kinds_by_name(getattr(team, "m", {}).get("env", {})):
        # A merge that brings only documents into the zone (a promote's docs stamp rewriting AGENTS.md in a
        # package) reruns nothing, as a docs-only landing runs nothing (Orc-Moot #4378, D490).
        docs = tuple(team.c("docs_only_suffixes", [".md"]))
        merged = [f for f in out(rec["tree"], "diff", "--name-only", before, "HEAD").splitlines()
                  if f and not f.endswith(docs)]
        if touches_zone(team.zones, merged, rec["zone"]):
            test_units(team, rec, files=work_order_files(team, rec))


def merge_set_tips(tree: str | Path, members: list[tuple[dict, str | None]]) -> None:
    git(tree, "checkout", "-q", "--detach", members[0][0]["tip"])
    for rec, _ in members[1:]:
        merged = git(tree, "merge", "--no-edit", rec["tip"], check=False)
        if merged.returncode:
            why = merge_failure(tree, merged)
            git(tree, "merge", "--abort", check=False)      # nothing to abort when git refused to start
            print(f"{rec['wo']}: combining the landing set {why}")
            sys.exit(CONFLICT)


def prove_set_units(team: Team, members: list[tuple[dict, str | None]], files: list[str]) -> None:
    """A set's unit tests on its merged tips, in the first member's tree, once per zone that has no record there.
    Switch off: every building member's zone: halves that build only together (one zone's code, another's
    Cargo.lock) land as a set (tessera #3835; Bob, Q-52). Switch on: only the zones of members that checked_members
    marked `units_on_merge` (no record at their own tip), with the commands their lead would have run (Bob,
    Q-set-units (a), D547); a member with its own record was taken there and is not run again (D495)."""
    first = members[0][0]
    tree = Path(first["tree"])
    by_name = kinds_by_name(getattr(team, "m", {}).get("env", {}))
    zones = dict.fromkeys(rec["zone"] for rec, docs in members
                          if not docs and (not by_name or rec.get("units_on_merge")))
    for zone in zones:
        if current_units(team, tree, zone, files):
            continue
        if not by_name:
            test_units(team, first, zone, files)
        elif not stage2_steps(team, first, unit_record_steps(team, tree, zone, files, "land"), "unit"):
            sys.exit(GATE)


def check_combined_members(team: Team, members: list[tuple[dict, str | None]], base: str) -> tuple[list[str], list[str]]:
    first = members[0][0]
    tree = first["tree"]
    is_set = len(members) > 1
    try:
        if is_set:
            merge_set_tips(tree, members)
        own = own_base(team, tree)
        files = changed_files(tree, own)
        if is_set:
            prove_set_units(team, members, files)
        zones = check_integration(team, first, all(docs for _, docs in members), files=files, base=own)
        return zones, reach(team, tree, files, base=own)
    finally:
        if is_set:
            git(tree, "checkout", "-q", first["branch"])


def cmd_land(team, a):
    """Stage 2, with CODETEAM_KINDS_BY_NAME off: a lone work order's units in its own tree; for a set, every member's
    units once on the merged tips. On, no unit test runs for a member with the lead's clean unit record at its own
    tip (D495); a lone work order without one is refused, and a set member without one is unit-tested once on the
    merged tips (D547).
    Merge integration once, check the combined set in its own tree (compile, units, gates) and queue its own tips. The
    integration test steps do not run here: a building set is queued with that step owed, and queue-run runs it at
    landing, once for the batch of every ready entry that owes it, on integration's tip (rule 13, D554).

    All-docs sets skip tests but still check duplicate rulings.
    Test steps whose run intervals' union (waits excluded) is over the limit are flagged on each record and
    reported as a follow-up; the land is queued all the same (R-26, D564).
    The first branch keeps only its own work and integration, not the other members' commits.
    SIGTERM or SIGHUP ends it as an exit (status 143 or 129), so the set's first tree goes back to its branch and
    every member's record is saved as its own (Orc-Moot #4053, D382: a land stopped mid Stage 2 left the first tree
    detached on the set's merge commits; SIGHUP added in D394). A land of a work order that a live land of the same
    team already holds is refused before it reads a record or a tree (Orc-Tessera #4090, D394). A tree that a dead
    land left on its set's merge is put back on its branch before it is read (put_back_set_merge, D401). Every --fixes
    id is checked (check_fix_ids) before Stage 2, any notice or any record is read.
    """
    if v54_unmoved(team):
        die(NOT_MOVED)
    if a.untested:
        die("there is no --untested: the landing tool tests every landing")
    check_fix_ids(team, getattr(a, "fixes", None))
    names = [a.wo, *(a.with_ or [])]
    with term_handlers(_exit_on_term):
        with stage_admit("Stage 2", f"check of {', '.join(names)}", holds=(str(team.manifest), names)):
            check_and_queue(team, a, names)


def _exit_on_term(signum, frame):
    """SIGTERM or SIGHUP as SystemExit, so the finally blocks of a stopped land still run."""
    print(f"land: stopped ({signal.Signals(signum).name}); restoring the trees and records", file=sys.stderr, flush=True)
    sys.exit(128 + signum)


def stamp_members(team: Team, a, members: list[tuple[dict, str | None]], names: list[str], zones: list[str],
                  reached: list[str], flag: dict | None, tests_s: float) -> str | bool:
    """Each member's Stage 2 outcome on its record (its reach, the set, this run's R-26 measure of its test steps as
    "stage2_tests_s" (D566), and R-26's slow-tests flag and the no-build label, each dropped when this attempt has
    none), then its queue notices. Returns the set's label (set_label); each member's own no-build label
    (member_label) is set only when the whole set skipped its build."""
    label = set_label(members)
    for rec, kind in members:
        rec.update(zones=zones, reach=reached, set=names, stage2_tests_s=round(tests_s, 1))
        if flag:
            rec["slow_tests"] = flag
        else:
            rec.pop("slow_tests", None)
        if label:
            rec["no_build"] = member_label(rec, kind)
        else:
            rec.pop("no_build", None)
        queue_notices(team, rec, a)
    return label


def check_and_queue(team: Team, a, names: list[str]) -> None:
    members = checked_members(team, names)
    try:
        base = out(team.repo, "rev-parse", team.integration)
        merge_checked_base(team, members[0][0], base, members[0][1], test=len(members) == 1)
        for rec, _ in members:
            rec.update(base=base, tip=out(rec["tree"], "rev-parse", "HEAD"), files=changed_files(rec["tree"], own_base(team, rec["tree"])))
        zones, reached = check_combined_members(team, members, base)
        rows = members[0][0].get("stage2") or []
        flag = slow_tests_flag(rows)
        queued = now()
        label = stamp_members(team, a, members, names, zones, reached, flag,
                              test_run_s(rows, is_test_step, step_run_seconds))
    finally:
        for rec, _ in members:
            team.save_wo(rec)
    first = members[0][0]
    files = sum((rec["files"] for rec, _ in members), [])
    note, entry = stage2_entry(team, a.wo, members, base, zones, queued, label)
    with Lock(team):
        requests = queue_stage3(team, [rec for rec, _ in members], entry, queued)
    for reviewer, items in requests.items():
        team.notify(reviewer, "REQUEST", stage3_request(team, items))
    # The follow-up's zone needs the work order's own zone and the files the set changed (D548).
    report_slow_tests(team, flag, ", ".join(names), "Stage 2",
                      {"wo": a.wo, "zone": first["zone"], "stage": 2, "commit": first["tip"]}, files)
    print(f"queued {', '.join(names)}; reach: {', '.join(reached)}; Stage 2 passed{note}; review: {entry['review']}")


def stage2_entry(team: Team, wo: str, members: list[tuple[dict, str | None]], base: str, zones: list[str],
                 queued: str, label: str | bool) -> tuple[str, dict]:
    """The note Stage 2's queued line ends with, and the set's queue entry. A set that builds owes Stage 2's
    integration step over its files, which queue-run runs once per batch at landing (rule 13, D554); a set that
    skipped its build owes it only for its tests moved into integration (D576), so a docs-only or comment-only set,
    or one whose moves are all into validation, owes none."""
    files = sorted({path for rec, _ in members for path in rec["files"]})
    entry = queue_entry(wo, members[0][0]["tip"], base, zones, queued, [(rec["wo"], rec["tip"]) for rec, _ in members],
                        files=None if label else files)
    if not label:
        return "; integration step owed at landing", entry
    for rec, _ in members:
        owe_member_moves(team, entry, rec, rec.get("moved_tests", []))
    return f" ({label})", entry


def owe_member_moves(team: Team, entry: dict, rec: dict, moves: list[dict]) -> None:
    """owe_test_moves for one work order's moves: each moved file's zone is the zone that owns it, else the work
    order's own zone (D576)."""
    owe_test_moves(entry, moves, lambda path: owning_zone(team.zones, path, in_scope) or rec["zone"])


def cmd_queue(team, a):
    """List the queue in the order queue-run takes it (D575): land-next's entries, then priority, then queue order."""
    prune_queue(team)
    queued = {p: json.loads(p.read_text()) for p in entries(team)}
    if not queued:
        print("queue empty")
    priorities = queue_priorities(team, queued)
    for p, e in sorted(queued.items(), key=lambda item: priorities[item[0]]):
        prio = "next" if priorities[p] < 0 else priorities[p]
        print(f"{p.stem}  prio {prio}  {'HELD ' if e.get('hold') else ''}{e['queued']}  {'  '.join(e['wos'])}")


def cmd_land_hold(team, a):
    p = entry_path(team, a.wo) or die(f"{a.wo} is not queued")
    e = json.loads(p.read_text())
    e["hold"] = not e.get("hold")
    p.write_text(json.dumps(e, indent=1) + "\n")
    print(f"{a.wo}: {'held' if e['hold'] else 'released'}")


def cmd_land_cancel(team, a):
    """Take a waiting entry out of the queue under the lock, not from under a running landing.
    Its work orders stay unlanded; each member's zone is told."""
    with Lock(team):
        p = entry_path(team, a.wo) or die(f"{a.wo} is not queued")
        e = json.loads(p.read_text())
        p.unlink()
    for w in e["wos"]:
        rec = team.wo(w)
        rec.pop("queued", None)
        team.save_wo(rec)
        team.notify(f"Coord-{rec['zone']}", "NOTE", f"{w} was taken out of the landing queue"
                    + (f": {a.reason}" if a.reason else "") + ". Its tree is as it was; queue it again with land.")
    print(f"cancelled: {', '.join(e['wos'])}")


def cmd_wo_retire(team, a):
    """Close one git work order (problem 7): its tree removed, its branch kept as refs/archive/wo/<wo>, its record kept as
    <wo>.retired.json. Refused for a v5.5 request folder (folder-remove closes it) and while queued, and for a tree with
    uncommitted changes unless --force."""
    if not team.wo_file(a.wo).exists():
        # A tree with no record (a wo-cut that died before writing it): found by its folder, wo/<zone>/<wo>.
        found = [p for p in (team.root / "wo").glob(f"*/{a.wo}") if p.is_dir()]
        if len(found) != 1:
            die(f"unknown work order {a.wo}")
        team.save_wo({"wo": a.wo, "zone": found[0].parent.name, "tree": str(found[0]),
                      "branch": f"wo/{found[0].parent.name}/{a.wo}", "unregistered": True})
    rec = team.wo(a.wo)
    refuse_request_folder(rec, "remove it with folder-remove")
    if entry_path(team, a.wo):
        die(f"{a.wo} is queued: land-cancel it first")
    tree = Path(rec["tree"])
    if tree.is_dir() and not (tree / ".git").exists():      # never became a git worktree: only a folder to remove
        if not a.force:
            die(f"{a.wo}: {tree} is not a git worktree; --force removes the folder")
        shutil.rmtree(tree)
    if tree.is_dir():
        dirty = out(tree, "status", "--porcelain", "--untracked-files=normal")   # a new file never added is work too
        if dirty and not a.force:
            die(f"{a.wo}: uncommitted changes in {tree}; commit them, or --force to drop them:\n{dirty[:800]}")
        merging = Path(out(tree, "rev-parse", "--path-format=absolute", "--git-dir"))
        for f in ("MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD"):
            if (merging / f).exists():
                git(tree, {"MERGE_HEAD": "merge", "REVERT_HEAD": "revert", "CHERRY_PICK_HEAD": "cherry-pick"}[f],
                    "--abort", check=False)
    branch = rec.get("branch") or f"wo/{rec['zone']}/{a.wo}"
    tip = git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    if tip:
        git(team.repo, "update-ref", f"refs/archive/wo/{a.wo}", tip)
    if tree.is_dir():
        # --force for git only on ours: git's own refusal backs the check up (Kong F-1: untracked files were dropped)
        r = git(team.repo, "worktree", "remove", *(["--force", "--force"] if a.force else []), str(tree), check=False)
        if r.returncode:
            die(f"{a.wo}: git would not remove {tree}: {r.stderr.strip()[:400]}")
    git(team.repo, "worktree", "prune", check=False)
    if tip:
        git(team.repo, "branch", "-D", branch, check=False)
    rec["retired"] = now()
    if a.reason:
        rec["retired_reason"] = a.reason
    save_record(team.wo_file(a.wo).with_suffix(".retired.json"), rec)
    team.wo_file(a.wo).unlink()
    print(f"retired {a.wo}" + (f" (branch kept as refs/archive/wo/{a.wo})" if tip else ""))


def cmd_land_next(team, a):
    if not team.wo_file(a.wo).exists():
        die(f"{a.wo} has landed or has no record: nothing to move")
    p = entry_path(team, a.wo) or die(f"{a.wo} is not queued")
    # Queue order is filename order and stamps start with the year; "0-<decreasing>" sorts first, latest first.
    # queue-run's priority order (queue_priorities, D575) gives a "0-" entry -1, so it stays ahead of every class.
    p.rename(p.with_name(f"0-{10**13 - int(time.time() * 1000):013d}-{a.wo}.json"))
    print(f"{a.wo}: moved to the front")
