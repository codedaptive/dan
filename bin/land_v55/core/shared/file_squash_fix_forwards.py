def file_squash_fix_forwards(team: "Team", folder: Path, rec: dict, row: dict) -> None:
    """Keep this publication and retry every squash whose FIX-FORWARD lines are not yet filed."""
    try:
        pending = _file_squash_fix_forwards_update(team, row["change_id"], {
            "zone": rec["zone"], "squash": rec["commit"], "commit": row["commit"]})
    except Exception as e:
        print(f"squash fix-forwards not kept: {e!r}", file=sys.stderr)
        return
    for change, record in sorted(pending.items()):
        try:
            _, lines = commit_header(folder, record["squash"])
            if _file_squash_fix_forwards_lines(team, change, record["commit"], lines):
                _file_squash_fix_forwards_update(team, change, None)
        except Exception as e:
            print(f"squash fix-forwards pending for {change}: {e!r}", file=sys.stderr)


def _file_squash_fix_forwards_update(team, change, record):
    path = team.dir / "squash-fix-forwards.json"
    with FindingsLock(team):
        try:
            pending = json.loads(path.read_text())
        except FileNotFoundError:
            pending = {}
        if record is None:
            pending.pop(change, None)
        else:
            pending[change] = record
        if pending:
            save_record(path, pending)
        else:
            path.unlink(missing_ok=True)
        return pending


def _file_squash_fix_forwards_lines(team, change, commit, lines):
    complete = True
    for line in lines:
        if not line.startswith("FIX-FORWARD:"):
            continue
        body = line.removeprefix("FIX-FORWARD:").strip()
        try:
            filed = _file_squash_fix_forwards_file(team, change, commit, body)
        except Exception as e:
            print(f"{change} not filed: {line}: {e!r}", file=sys.stderr)
            complete = False
            continue
        for finding in filed:
            try:
                route_finding(team, finding, "squash-fix-forward")
            except Exception as e:
                print(f"{finding['id']} filed but not routed: {e!r}", file=sys.stderr)
    return complete


def _file_squash_fix_forwards_file(team, change, commit, body):
    head, separator, what = body.partition(": ")
    what = what.strip() if separator else body

    def build(items):
        if not items:
            try:
                stored = json.loads(findings_path(team, change).read_text())
            except FileNotFoundError:
                stored = []
            if stored != []:
                raise ValueError("expected an empty findings list")
        words = head.split()
        where = words[0].rstrip(",")
        if any(item.get("line") == body or (item.get("where") == where and item.get("what") in (body, what))
               for item in items):
            return []
        severity = re.search(r"\bsev\s+([1-3])\b", head)
        kind = next((k for k in words[1:] if k in FINDING_KINDS), "other")
        return [{
            "id": f"{change}#{len(items) + 1}", "time": now(), "by": "squash-fix-forward", "also": [],
            "feature": change, "change_id": change, "commit": commit, "wos": [],
            "zone": _file_squash_fix_forwards_owner(team, head, where), "where": where,
            "severity": int(severity[1]) if severity else 3, "kind": kind, "what": what, "line": body,
            "belongs": None, "state": "open", "fixed_by": None, "closed": None, "reason": None}]

    return append_findings(team, change, build)


def _file_squash_fix_forwards_owner(team, head, where):
    for owner in re.findall(r"\(([^()\s]+)\)", head):
        if owner == "orc" or owner in team.zones:
            return owner
    return fix_forward_owner(team, where.split(":", 1)[0])
