# The docs pass section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-5).
# Over 150 lines until land-5 splits it into one file per symbol: land-2 moved the section whole.

# ---------------------------------------------------------------- the docs pass after landing (a and e; Bob, 2026-11-07)
# Bookkeeping, never a gate. After landing, record pending document levels and report missing file references in added
# Markdown; promotion stamps versions, dates and changelog entries in a docs-only work order. The zone's SPEC and
# INTERFACE move together; public API removals or changes imply MAJOR, and additions imply MINOR.

FRONT_VERSION = re.compile(r"^version:\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", re.M)
EXTERNAL_MARK = "<!-- external -->"     # on a Markdown line: its file names are not this repository's (moot #3901)


def missing_file_refs(lines, tracked, names, removed=()):
    """File names on these added Markdown lines that name no tracked file. A name also on one of the removed lines was
    there before the landing, so it is not one the landing added (spec v5.1: file references added to Markdown are
    checked; moot #4205, 2026-11-13: rewording a commit id on an old changelog line re-raised a file that moved after
    the entry was written). A line with EXTERNAL_MARK is skipped: it cites another repository's files or a package's
    own file list (moot #3901, 2026-11-12: FactExtractionKit's SPEC named ai-model-lab files and a finder package's
    contents, and each NOTE cost a lane turn)."""
    had = {ref for line in removed for ref in FILE_REF.findall(line)}
    broken = []
    for line in lines:
        if EXTERNAL_MARK in line.lower():
            continue
        for ref in FILE_REF.findall(line):
            if ref in had or ref in tracked or (("/" not in ref) and ref in names) \
                    or any(t_.endswith("/" + ref) for t_ in tracked):
                continue
            broken.append(ref)
    return broken


FILE_REF = re.compile(r"(?<![\w/.+-])((?:[\w.+-]+/)*[\w.+-]+\.(?:swift|rs|py|ts|js|md|toml|json|ya?ml|sh|c|h|m|mm|sql))(?![\w-])(?::\d+(?:-\d+)?)?")
# A plus sign is part of a name: Type+Extension.swift is the house name for an extension file (Orc-Moot #4292, D469).
# (?![\w-]) after the extension: `AuditGate.contentID` is not a file AuditGate.c, nor `Substrate.mutate` Substrate.m,
# nor `[package.metadata.moot-test]` package.metadata.m (moot #12584: every zone documenting Swift API was told so).
LEVELS = ("patch", "minor", "major")


def _version(text):
    if not text.startswith("---"):
        return None
    head = text.split("\n---", 1)[0]
    m = FRONT_VERSION.search(head)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def _bump(v, level):
    return (v[0] + 1, 0, 0) if level == "major" else (v[0], v[1] + 1, 0) if level == "minor" else (v[0], v[1], v[2] + 1)


def _set_front(text, ver, date):
    head, rest = text.split("\n---", 1)
    head = re.sub(r"^version:.*$", f"version: {'.'.join(map(str, ver))}", head, count=1, flags=re.M)
    head = re.sub(r"^date:.*$", f"date: {date}", head, count=1, flags=re.M) if re.search(r"^date:", head, re.M) \
        else head + f"\ndate: {date}"
    return head + "\n---" + rest


def _add_entry(text, ver, date, entry):
    block = f"### {'.'.join(map(str, ver))} -- {date}\n\n{entry.strip()}\n\n"
    m = re.search(r"^## Changelog[^\n]*\n+", text, re.M)
    if m:
        return text[:m.end()] + block + text[m.end():]
    return text.rstrip("\n") + "\n\n## Changelog\n\n" + block


def guard_walls(team, zone):
    """The zone guard's own walls for a zone (share/lane_walls.py), so landing and the guard give a
    reference doc to the same zone (problem 26, 2026-11-08: ARIA_MCP_SERVER_SPEC.md was aria-mcp-server's to the guard
    and nobody's to landing). None when they cannot be read. A zone from a manifest glob (`apps/*`) has no lane record
    of its own, so its folder comes from team.zones, as the guard's CODETEAM_ZONE does (moot #3924, 2026-11-12: with
    an empty zone, zone-docs.json's INSTALLER -> apps/mootx01 matched nobody and landing refused mootx01's own doc)."""
    share = str(HERE.parent / "share")
    if share not in sys.path:
        sys.path.append(share)
    try:
        import lane_walls
        lane = lane_rec(team, zone)
        path = lane.get("path", "") if lane else next(iter(team.zones.get(zone) or []), "")
        return lane_walls.load_walls(lane=zone, zone=path, owns=lane.get("owns") or [],
                                     team_json=team.root / "team" / "team.json", codeteam_home=HERE.parent,
                                     manifest=team.manifest)
    except Exception:
        return None


def zone_docs(team, tree, zone):
    """The zone's SPEC and INTERFACE outside docs/_public (the published copies the repo rebuilds): the guard's
    reference docs for the zone named *_SPEC.md or *_INTERFACE.md, and <ZONE>_SPEC.md / <ZONE>_INTERFACE.md anywhere."""
    walls = guard_walls(team, zone)
    stem = zone.replace("-", "").upper()
    names = {f"{stem}_SPEC.md", f"{stem}_INTERFACE.md"}
    found = []
    for f in out(tree, "ls-files").splitlines():
        if f.startswith("docs/_public/"):
            continue
        b = os.path.basename(f)
        if b in names or (walls and b.endswith(("_SPEC.md", "_INTERFACE.md")) and walls.owns_doc(f)):
            found.append(f)
    return found


DOC_LEVEL = re.compile(r"^Doc-Level:[ \t]*(?:(\S+)[ \t]+)?(major|minor|patch)[ \t]*$", re.M | re.I)


def stated_levels(team, base, tip, rec=None):
    """What a work order says its documents' version level is (Bob, 2026-11-09, moot Q-40): `Doc-Level: major|minor|
    patch` in a commit of its own applies to every governed document it changed; `Doc-Level: <repo path> <level>` to
    that document only, and wins over the general line. `land --doc-level` records the same. The highest stated wins.
    Returns ({path: level}, general level or None)."""
    text = out(team.repo, "log", "--no-merges", "--format=%B", f"{base}..{tip}") if base and tip else ""
    stated = [(m.group(1), m.group(2).lower()) for m in DOC_LEVEL.finditer(text)]
    stated += [(x.get("doc"), x["level"]) for x in (rec or {}).get("doc_level", [])]
    per, general = {}, None
    for path, level in stated:
        if path:
            per[path] = max(per.get(path, level), level, key=LEVELS.index)
        else:
            general = max(general or level, level, key=LEVELS.index)
    return per, general


def changelog_path(doc):
    """A document's changelog file: beside it, <STEM>_CHANGELOG.md, one for a zone's SPEC and INTERFACE together.
    Append-only and merged by union (UNION_LOGS), so entries from two sides never clash."""
    d, b = os.path.split(doc)
    return os.path.join(d, re.sub(r"(_SPEC|_INTERFACE)?\.md$", "", b, flags=re.I) + "_CHANGELOG.md")


def section_heads(text):
    """(line index, line) of each `## ` heading outside fenced code blocks (``` or ~~~, closed by a run of the same
    character at least as long), in order."""
    heads, fence = [], None
    for i, line in enumerate(text.splitlines(keepends=True)):
        s = line.lstrip(" ")
        if fence:
            if s.rstrip().startswith(fence) and not s.rstrip().strip(fence[0]):
                fence = None
            continue
        m = re.match(r"(`{3,}|~{3,})", s)
        if m:
            fence = m.group(1)
        elif line.startswith("## "):
            heads.append((i, line))
    return heads


def take_changelog_section(text):
    """(the document without its `## Changelog` section, that section's body or ''). The section is the last
    `## Changelog` heading outside fenced code blocks, up to the next such `## ` heading (moot #3890: VERSIONING.md's
    example heading inside a code block was taken, and the text after it went with it)."""
    heads = section_heads(text)
    found = [i for i, line in heads if line.startswith("## Changelog") and line.endswith("\n")]
    if not found:
        return text, ""
    lines = text.splitlines(keepends=True)
    start = found[-1]
    nxt = next((i for i, _ in heads if i > start), None)
    end = nxt if nxt is not None else len(lines)
    before = "".join(lines[:start]).rstrip("\n") + "\n"
    return before + ("\n" + "".join(lines[end:]) if nxt is not None else ""), "".join(lines[start + 1:end]).strip()


def tell_dependents(team, rec, landed, docs):
    """After a landing that changed a zone's SPEC or INTERFACE: every zone that depends on it and has no open work
    order (those are told when integration moves at promotion) gets one line in its ledger's reports/dependency-changes.md.
    A lab never promotes, so there every dependent zone gets the line, open work order or not (D468).
    No message; nothing is woken (Bob, 2026-11-09). Its coordinator reads the file at start-up and empties it.
    The dependents are what the zone's own owned folders and files reach (its globs left out), in the work order's
    tree while it is there, else the repo: a SPEC or INTERFACE under docs/ outside an owned documents-only entry
    (D589) is in no zone's scope and reaches nothing (D486), so the work order's recorded reach cannot name them. A
    zone that owns only globs uses that reach."""
    if not docs:
        return
    open_zones = set() if team.lab else {rec.get("zone") for _, rec in open_records(team)}
    summary = (out(team.repo, "log", "--no-merges", "--format=%s", f"{landed}^..{rec['tip']}").splitlines() or [""])[-1] \
        if rec.get("tip") else ""
    own = [p for p in team.zones.get(rec["zone"], []) if not any(ch in p for ch in "*?[")]
    tree = rec["tree"] if rec.get("tree") and Path(rec["tree"]).is_dir() else team.repo
    for z in (reach(team, tree, own) if own else rec.get("reach", [])):
        lane = team.root / "workcrews" / z
        if z == rec["zone"] or z in open_zones or not lane.is_dir():
            continue
        f = lane / "ledger" / "reports" / "dependency-changes.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a") as fh:
            for d in docs:
                fh.write(f"- {dt.date.today().isoformat()} {rec['zone']} changed {d} at {landed[:10]} ({rec['wo']}"
                         f"{': ' + summary if summary else ''}). Diff: git -C {team.repo} show {landed} -- {d}\n")


def docs_pass(team, row, rec):
    """After one landing (Bob, 2026-11-09: the changing lines leave the documents). Nothing is written to the repo
    here: the level each governed document needs is recorded in land/docs-pending.jsonl, and promote stamps versions
    and dates and writes the changelog entries once (stamp_docs). The level is the one the work order states
    (stated_levels); a document whose version the work order set by hand is left to it; otherwise the tool judges:
    MAJOR for removed or changed public declarations and MINOR for added ones on the zone's SPEC and INTERFACE, PATCH
    for a governed document that changed. A zone's SPEC and INTERFACE move together. Also here: dependency changes
    are recorded for dependent zones (tell_dependents), and missing Markdown file references are reported. Returns the row, or None."""
    landed, prev = row["hash"], row["range"].split("..")[0]
    files = [f for f in out(team.repo, "diff", "--name-only", prev, landed).splitlines() if f]
    zd = zone_docs(team, team.repo, rec["zone"])
    try:
        tell_dependents(team, rec, landed, [f for f in zd if f in files])
    except OSError:
        pass
    cfg = team.cfg.get("docs") or {}
    if not cfg.get("enabled"):
        return None
    # broken file references it added to Markdown, not those already on a line it edited (file only, no line numbers)
    tracked = out(team.repo, "ls-tree", "-r", "--name-only", landed).splitlines()
    names = {}
    for t_ in tracked:
        names.setdefault(os.path.basename(t_), []).append(t_)
    md_diff = out(team.repo, "diff", "-U0", prev, landed, "--", "*.md").splitlines()
    added = [line[1:] for line in md_diff if line.startswith("+") and not line.startswith("+++")]
    removed = [line[1:] for line in md_diff if line.startswith("-") and not line.startswith("---")]
    broken = missing_file_refs(added, tracked, names, removed)
    if broken:
        team.notify(f"Coord-{rec['zone']}", "NOTE", f"{rec['wo']} landed with Markdown naming files that do not exist: "
                    f"{', '.join(sorted(set(broken))[:12])}. A file name or path is enough; fix them in your next work order. A name "
                    f"that is not this repository's (another repository's file, one inside a package) is right as written: "
                    f"put {EXTERNAL_MARK} on its line and this check skips the line.")

    def ver(ref, f):
        return _version(git(team.repo, "show", f"{ref}:{f}", check=False).stdout)
    api = rec.get("api") or {}
    level_api = "major" if api.get("removed") or api.get("changed") else "minor" if api.get("added") else None
    per, general = stated_levels(team, prev, rec.get("tip"), rec)
    docs = {}
    for f in files:
        if not f.endswith(".md") or f.startswith("docs/_public/"):
            continue
        old, new = ver(prev, f), ver(landed, f)
        if old and new:                 # governed, and not new with this landing
            docs[f] = per.get(f) or general or ("hand" if old != new else "patch")
    for f, level in per.items():        # a level stated for a document the work order did not change
        if f not in docs and ver(landed, f):
            docs[f] = level
    pair = [f for f in zd if ver(landed, f)]
    if level_api and not any(docs.get(f) == "hand" for f in pair):
        for f in pair:
            if f not in per and not (general and f in docs):
                docs[f] = max(docs.get(f, "patch"), level_api, key=LEVELS.index)
    if any(f in docs for f in pair):    # a zone's SPEC and INTERFACE carry one version: both move, or neither
        lv = [docs[f] for f in pair if docs.get(f) not in (None, "hand")]
        for f in pair:
            docs[f] = max(lv, key=LEVELS.index) if lv else "hand"
    if not docs:
        return None
    own = [x for x in out(team.repo, "log", "--no-merges", "--format=%s", f"{prev}..{rec['tip']}").splitlines() if x.strip()] \
        if rec.get("tip") else []
    api_txt = "; ".join(f"{k.capitalize()}: {', '.join(v)}" for k, v in api.items() if v and k != "error")
    entry = (own[-1] if own else rec["wo"]) + (f" ({api_txt})" if api_txt else "")
    pend = {"time": now(), "wo": rec["wo"], "zone": rec["zone"], "hash": landed, "docs": docs,
            "together": pair if len(pair) > 1 and any(f in docs for f in pair) else [], "entry": entry}
    with open(team.dir / "docs-pending.jsonl", "a") as fh:
        fh.write(json.dumps(pend) + "\n")
    return pend


def stamp_docs(team: Team, h: str, base: str) -> str | None:
    """Submit one durable stamp from proven integration, without waiting for checks, review or landing."""
    if not (team.cfg.get("docs") or {}).get("enabled"):
        return None
    known = stamp_name(team, h)
    pf = team.dir / "docs-pending.jsonl"
    pend = [json.loads(line) for line in pf.read_text().splitlines() if line.strip()] if pf.exists() else []
    if known and resume_stamp(team, known):
        owed = [row for row in pend if ancestry(team)(row["hash"], h)]
        if owed:
            tip = team.wo(known)["branch"] if team.wo_file(known).exists() else f"refs/landed/{known}"
            settle_stamp(team, pend, owed, out(team.repo, "rev-parse", tip))
        return known
    earlier = unpromoted_stamp(team, h, known or "")
    if earlier:
        print(f"Document stamp waits: {earlier} is not on base yet; what this promotion owes is stamped by the first "
              f"promotion that holds it.", file=sys.stderr)
        return None
    base_hash = out(team.repo, "rev-parse", base)
    take = collect_stamps(team, h, base_hash, pend)
    if not take:
        return None
    wo = stamp_name(team, h, new=True)
    owe_stamps(team, pend, take)
    tip = commit_stamp(team, wo, h, take, base_hash)
    settle_stamp(team, pend, take, tip)
    if tip is None:
        return None
    spawn(shlex.join([sys.executable, str(Path(__file__).resolve()), str(team.manifest), "land", wo]))
    return wo


def landed_stamps(team: Team) -> list[tuple[str, str]]:
    """(work order, tip) of every landed stamp, the newest landing first."""
    rows = []
    for f in (team.dir / "wo").glob("docs-stamp-*.landed.json"):
        try:
            rec = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get("tip"):
            rows.append((rec.get("landed_at") or "", f.name[:-len(".landed.json")], rec["tip"]))
    return [(wo, tip) for _, wo, tip in sorted(rows, reverse=True)]


def unpromoted_stamp(team: Team, h: str, wo: str) -> str | None:
    """An earlier stamp not on base yet: open (cut, in Stage 2 or 4, or sent back), or landed with its tip outside h.
    While there is one, a promotion cuts no stamp, and what it owes stays in docs-pending.jsonl for the first
    promotion that holds that stamp, which then builds on it (Orc-Moot #4267, 2026-11-14: each stamp was cut from
    integration while the one before sat only on landing, so two stamps changed the same version line, and four in one
    morning were sent back at Stage 4, each waiting for a promote, a wo-pull and a hand merge). Landing is one line,
    so the newest landed stamp inside h means every older one is too."""
    d = team.dir / "wo"
    for f in sorted(d.glob("docs-stamp-*.json")):
        other = f.name[:-len(".json")]
        if other != wo and "." not in other and not (d / f"{other}.landed.json").exists() \
                and not (d / f"{other}.retired.json").exists():
            return other
    is_anc = ancestry(team)
    for other, tip in landed_stamps(team):
        if other == wo:
            continue
        return None if is_anc(tip, h) else other
    return None


def published_stamps(team: Team, base: str, h: str) -> list[str]:
    """Tips of the landed stamps that this promotion carries to base (in h, not in base), the newest first."""
    is_anc = ancestry(team)
    tips = []
    for _, tip in landed_stamps(team):
        if is_anc(tip, base):
            break
        if is_anc(tip, h):
            tips.append(tip)
    return tips


class StampFailed(Exception):
    """Why a stamp could not be committed, for the orchestrator's note."""


def owe_stamps(team: Team, pend: list[dict], take: list[dict]) -> None:
    """A late row (a stated level with no pending row) joins land/docs-pending.jsonl before the stamp is tried: after
    this promotion it is below base, and collect_stamps never looks there again (moot #3882, 2026-11-11: the stamp
    for 0b6b43755e failed and packages-cognition-deps's level was lost)."""
    late = [row for row in take if row not in pend]
    if late:
        pend.extend(late)
        (team.dir / "docs-pending.jsonl").write_text("".join(json.dumps(row) + "\n" for row in pend))


def commit_stamp(team: Team, wo: str, h: str, take: list[dict], base_hash: str) -> str | None:
    """The stamp commit in a work order of its own. A failure retires that work order (the next promotion cuts a
    fresh one; the rows stay owed) and raises StampFailed with the step's own output."""
    wo_cut_git(team, "orc", wo, staff_as_orc=True)
    try:
        return write_stamp_commit(team, wo, h, take, base_hash)
    except BaseException:
        try:
            cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="stamp failed"))
        except BaseException:           # the stamp's own failure is the one to report
            pass
        raise


def stamp_step_output(done) -> str:
    text = ((done.stdout or "") + (done.stderr or "")).strip()
    return text[-1500:] if len(text) > 1500 else text


def write_stamp_commit(team: Team, wo: str, h: str, take: list[dict], base_hash: str) -> str | None:
    rec = team.wo(wo)
    rec["made_by"] = "codeteam-land"
    team.save_wo(rec)
    tree = Path(rec["tree"])
    levels, groups = stamp_levels(take)
    targets = document_targets(team, tree, levels, base_hash, published_stamps(team, base_hash, h))
    align_doc_targets(tree, targets, groups)
    logs = write_stamp_documents(tree, take, targets)
    write_stamp_changelogs(team, tree, logs)
    after = (team.cfg.get("docs") or {}).get("after")
    if after:
        # Stage first: an after step that works from tracked files (moot's `make public-docs`) must see the
        # changelog files this stamp creates (Orc-Moot #3857: three new *_CHANGELOG.md had no docs/_public copy).
        git(tree, "add", "-A")
        done = subprocess.run(after, shell=True, cwd=tree, env=team_env(team), capture_output=True, text=True)
        if done.returncode:
            # Its refusal is the cause; the commit hook that would refuse next says less (moot #3882).
            raise StampFailed(f"[land.docs] after `{after}` exited {done.returncode}:\n{stamp_step_output(done)}\n"
                              f"{stamp_sources(team, logs)}")
    git(tree, "add", "-A")
    if not out(tree, "status", "--porcelain"):
        cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="nothing to stamp"))
        return None
    env = dict(os.environ, GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    done = git(tree, "commit", "-q", "-m", f"docs: versions, dates and changelog entries for promotion "
               f"{wo.removeprefix('docs-stamp-')} ({len(take)} work order{'s' if len(take) != 1 else ''})\n\n{MADE_BY}",
               env=env, check=False)
    if done.returncode:
        raise StampFailed(f"the stamp commit was refused (exit {done.returncode}):\n{stamp_step_output(done)}")
    return out(tree, "rev-parse", "HEAD")


def collect_stamps(team: Team, h: str, base: str, pend: list[dict]) -> list[dict]:
    is_anc = ancestry(team)
    take = [row for row in pend if is_anc(row["hash"], h)]
    seen = {row["wo"] for row in pend}
    stamped = team.dir / "docs-stamped.jsonl"
    if stamped.exists():
        seen.update(json.loads(line)["wo"] for line in stamped.read_text().splitlines() if line.strip())
    for row in read_landing_rows(team):
        if not stamp_owed(row, seen, base, h, is_anc):
            continue
        rec = landed_rec(team, row["wos"][0]) or {}
        if rec.get("made_by") == "codeteam-land":
            continue
        if late := stated_stamp(team, row, rec):
            take.append(late)
    return take


def stamp_owed(row: dict, seen: set[str], base: str, h: str, is_ancestor: Callable[[str, str], bool]) -> bool:
    return bool(row.get("hash") and row.get("wos") and row["wos"][0] not in seen
                and not is_ancestor(row["hash"], base) and is_ancestor(row["hash"], h))


def stated_stamp(team: Team, row: dict, rec: dict) -> dict | None:
    prev = row["range"].split("..")[0]
    docs = stated_stamp_docs(team, row, rec, prev)
    if docs is None:
        return None
    subjects = out(team.repo, "log", "--no-merges", "--format=%s", f"{prev}..{rec['tip']}").splitlines() if rec.get("tip") else []
    zdocs = zone_docs(team, team.repo, row.get("zone", ""))
    wo = row["wos"][0]
    return {"time": row["time"], "wo": wo, "zone": row.get("zone"), "hash": row["hash"], "docs": docs,
            "together": zdocs if any(file in docs for file in zdocs) else [],
            "entry": subjects[-1] if subjects else wo, "late": True}


def stated_stamp_docs(team: Team, row: dict, rec: dict, prev: str) -> dict | None:
    per, general = stated_levels(team, prev, rec.get("tip"), rec)
    if not per and not general:
        return None
    docs = dict(per)
    if general:
        for file in out(team.repo, "diff", "--name-only", prev, row["hash"]).splitlines():
            if file.endswith(".md") and not file.startswith("docs/_public/") and file not in docs \
                    and _version(git(team.repo, "show", f"{row['hash']}:{file}", check=False).stdout):
                docs[file] = general
    return docs


def stamp_levels(take: list[dict]) -> tuple[dict, set[tuple]]:
    levels, groups = {}, set()
    for row in take:
        for file, level in row["docs"].items():
            if level != "hand":
                levels[file] = max(levels.get(file, level), level, key=LEVELS.index)
            levels.setdefault(file, None)
        if len(row.get("together") or []) > 1:
            groups.add(tuple(sorted(row["together"])))
    return levels, groups


def document_targets(team: Team, tree: Path, levels: dict, base: str, stamps: list[str] = ()) -> dict:
    """Each document's version: its owed level applied once to the newest version already published, at the last
    promotion (base) or by a stamp this promotion carries to base (stamps); a version at or past that is kept (set by
    hand). A stamp's own bump is no hand-set version: the rows owed now were not in what it published (Orc-Moot #4267,
    2026-11-14: CorpusKit's patch, owed after the stamp that published 11.2.0, read 11.1.0 as its base, left the
    document at 11.2.0 and wrote a second 11.2.0 heading)."""
    targets = {}
    for file, level in levels.items():
        path = tree / file
        current = _version(path.read_text()) if path.exists() else None
        if not current:
            continue
        published = [v for v in (_version(git(team.repo, "show", f"{ref}:{file}", check=False).stdout)
                                  for ref in (base, *stamps)) if v]
        before = max(published) if published else None
        targets[file] = max(current, _bump(before, level)) if before and level else current
    return targets


def align_doc_targets(tree: Path, targets: dict, groups: set[tuple]) -> None:
    for group in groups:
        versions = {file: _version((tree / file).read_text()) for file in group if (tree / file).exists()}
        top = max([targets.get(file) or version for file, version in versions.items() if version] or [None], default=None)
        for file, version in versions.items():
            if version and top:
                targets[file] = top


def write_stamp_documents(tree: Path, take: list[dict], targets: dict) -> dict:
    logs = {}
    today = dt.date.today().isoformat()
    for file, version in sorted(targets.items()):
        text = (tree / file).read_text()
        if version != _version(text):
            text = _set_front(text, version, today)
        text, section = take_changelog_section(text)
        (tree / file).write_text(text)
        log = logs.setdefault(changelog_path(file), {"moved": [], "version": version, "wos": []})
        log["version"] = max(log["version"], version)
        if section:
            log["moved"].append((file, section))
        for row in take:
            if file in row["docs"] and row not in log["wos"]:
                log["wos"].append(row)
    return logs


def stamp_sources(team: Team, logs: dict) -> str:
    """Where each line a stamp adds to a changelog comes from, for the note when the after step refuses one. The text
    a refusal quotes was written by someone else: moot #3980, 2026-11-12, a line naming `docs/_public` came from
    Kong's changelog entry file, which no record the orchestrator searched held, and every later stamp would fail on
    it."""
    ledger = guard_ledger(team)
    parts = []
    for file, log in sorted(logs.items()):
        src = []
        for row in sorted(log["wos"], key=lambda row: row["time"]):
            path = Path(os.path.expanduser(ledger), "changelog", f"{row['wo']}.md") if ledger else None
            src.append(f"{row['wo']} ({path if path and path.exists() else 'its first commit subject'})")
        src += [f"the changelog section moved from {doc}" for doc, _ in log["moved"]]
        if src:
            parts.append(f"{file} takes {', '.join(src)}")
    return ("Its entries: " + "; ".join(parts) + ". " if parts else "") + \
        "Reword the one the refusal names; the next promotion stamps the owed documents again."


def stamp_entry(ledger: str | None, row: dict) -> str:
    path = Path(os.path.expanduser(ledger), "changelog", f"{row['wo']}.md") if ledger else None
    text = path.read_text().strip() if path and path.exists() else row["entry"]
    return text if text.startswith("- ") else f"- {row['wo']}: {text}"


def write_stamp_changelogs(team: Team, tree: Path, logs: dict) -> None:
    today = dt.date.today().isoformat()
    ledger = guard_ledger(team)
    for file, log in logs.items():
        path = tree / file
        text = path.read_text() if path.exists() else f"# {path.name[:-len('_CHANGELOG.md')]} changelog\n\n" \
            "Append-only: newest at the end. Written at each promotion; never edited by hand.\n"
        for doc, section in log["moved"]:
            text = text.rstrip("\n") + f"\n\n## Earlier entries, moved from {Path(doc).name} on {today}\n\n{section}\n"
        text = text.rstrip("\n") + f"\n\n## {'.'.join(map(str, log['version']))} -- {today}\n\n" \
            + "\n".join(stamp_entry(ledger, row) for row in sorted(log["wos"], key=lambda row: row["time"])) + "\n"
        path.write_text(text)


def settle_stamp(team: Team, pend: list[dict], take: list[dict], tip: str | None) -> None:
    (team.dir / "docs-pending.jsonl").write_text("".join(json.dumps(row) + "\n" for row in pend if row not in take))
    with (team.dir / "docs-stamped.jsonl").open("a") as file:
        for row in take:
            file.write(json.dumps({"wo": row["wo"], "hash": row["hash"], "stamp": tip, "time": now()}) + "\n")


def resume_stamp(team: Team, wo: str) -> bool:
    if team.wo_file(wo).with_suffix(".landed.json").exists():
        return True
    if not team.wo_file(wo).exists():
        return False
    if entry_path(team, wo):
        return True
    rec = team.wo(wo)
    messages = out(team.repo, "log", "--format=%B", rec["branch"], "--not", team.integration)
    if MADE_BY in messages.splitlines():
        spawn(shlex.join([sys.executable, str(Path(__file__).resolve()), str(team.manifest), "land", wo]))
        return True
    cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="stamp cut without a stamp commit"))
    return False
