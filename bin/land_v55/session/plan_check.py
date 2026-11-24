from __future__ import annotations

from collections.abc import Callable

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

# The lock, file name and row store are codeteam-land's, reached through its append_findings
# (bin/land_v55/append_findings.py, the convention record_tool_findings.py also follows), so both tools take one lock
# on land/findings/<wo>.json and keep one schema. The request record is read under bin/codeteam's Team root and filed
# under codeteam-land's, which default worktree_root differently; the manifest must set it, as every one in teams/ does.
BY = "plan-check"
# Severity 1|2|3, as roles/assistants/perkins-land.md:9 files it; 1 there is "exploitable now, or secrets exposed" (line
# 11), and a gap in the plan is not that.
SEVERITY = 2
REFUSED = "refused by plan-check at G1; sent back to the lead"


def plan_check(t: Team, wo: str) -> int:
    """`codeteam plan-check`: compare the files request wo's folder changed (on jj history, since its base, once joined
    the record's zone_boundary, or its base without one, else its zone bookmark, `jj diff --name-only`, but for a
    landing-set member, one whose record has merge_parents, only its own commits' files, its partners' excluded, from
    own_files; on Mortar history, `[land] history = "mr"`, since its merge base with zone/<zone>, committed,
    uncommitted and untracked, by git) with preflight-lookup's plan for it, print one line per finding (receipts under
    validation/tensile/ are not findings when [land] root_files lists tensile.toml) and file each new one in
    land/findings/<wo>.json as refused.
    Exit 1 with findings, 0 without, 2 with nothing checked: off [land] v55, when shared's reader refuses [land]
    history, without a good request record, or when jj or git fails or cannot start."""
    if not host.land_v55(t):
        print(f"plan-check: {t.product} is not on [land] v55; nothing checked", file=host.sys.stderr)
        return 2
    try:
        mr = host.history_mr(t)
    except ValueError as error:
        print(f"plan-check: {error}", file=host.sys.stderr)
        return 2
    path = host.Path(t.root, "land", "wo", f"{wo}.json")
    record = _record(path, mr)
    if record is None:
        print(f"plan-check: no request folder record for {wo} at {path}", file=host.sys.stderr)
        return 2
    tree = record["tree"]
    changed = _git_diff(tree, record["zone"]) if mr else host.own_files(tree, record)
    if changed is None:
        return 2
    rows = host.plan_findings(changed, _plan(tree), tree, (t.m.get("land") or {}).get("root_files") or [])
    if rows:
        land = host.land_module()
        land.append_findings(land.Team(t.manifest, create=False), wo, _builder(wo, record.get("zone"), rows))
    for row in rows:
        print(f"{row['kind']} {row['where']}: {row['what']}", file=host.sys.stdout)
    if rows:
        return 1
    print(f"plan-check {wo}: every changed file is in the plan ({len(changed)} files)", file=host.sys.stdout)
    return 0


def _record(path: Path, mr: bool) -> dict | None:
    """The request folder record at path, or None when it is missing, not JSON, or lacks a str tree and, on Mortar
    history (mr), a str zone, else a str bookmark. On jj history also None when its merge_parents is present and
    non-empty but not a list of commit ids, or it is joined and its zone_boundary (its base when it has no
    zone_boundary key) is not a commit id: own_files puts those into a jj revset."""
    try:
        record = host.json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or not all(isinstance(record.get(k), str) for k in ("tree", "zone" if mr else "bookmark")):
        return None
    if mr:
        return record
    parents = record.get("merge_parents")
    if parents and not (isinstance(parents, list) and all(map(_is_commit, parents))):
        return None
    if "joined" in record and not _is_commit(record.get("zone_boundary" if "zone_boundary" in record else "base")):
        return None
    return record


def _is_commit(value: object) -> bool:
    """value is a full commit id, 40 lowercase hex digits, as share/codeteam_own_files.py requires."""
    return isinstance(value, str) and len(value) == 40 and set(value) <= set("0123456789abcdef")


def _git_diff(tree: str, zone: str) -> list[str] | None:
    """The files tree changed since its merge base with zone/<zone>: git diff --name-only against that base (committed
    and uncommitted tracked changes), then the untracked files git does not ignore, in order and once each; None after
    _git prints why when a git command fails. Both lists are read with -z, NUL-separated, so a non-ASCII name comes
    back as written, not quoted."""
    base = _git(tree, "merge-base", f"zone/{zone}", "HEAD")
    if base is None:
        return None
    diff = _git(tree, "diff", "--name-only", "-z", base.strip())
    if diff is None:
        return None
    untracked = _git(tree, "ls-files", "--others", "--exclude-standard", "-z")
    if untracked is None:
        return None
    return list(dict.fromkeys(name for name in [*diff.split("\0"), *untracked.split("\0")] if name))


def _git(tree: str, verb: str, *args: str) -> str | None:
    """git verb args' stdout, run through the package's git (`git -C tree`, with _git_env), or None after printing
    why when it cannot start or exits non-zero."""
    try:
        run = host.git(tree, verb, *args, check=False)
    except OSError as error:
        print(f"plan-check: git {verb} could not run in {tree}: {error}", file=host.sys.stderr)
        return None
    if run.returncode != 0:
        print(f"plan-check: git {verb} exited {run.returncode}: {(run.stderr.splitlines() or [''])[0]}",
              file=host.sys.stderr)
        return None
    return run.stdout


def _plan(tree: str) -> set[str] | None:
    """The union of the files on the good lines of tree's plan record (a JSON object whose "files" is a list of str);
    None when the record is missing or unreadable or has no good line."""
    try:
        text = host.Path(host.plan_record_path(tree)).read_text()
    except OSError:
        return None
    plan = None
    for line in text.splitlines():
        try:
            entry = host.json.loads(line)
        except ValueError:
            continue
        files = entry.get("files") if isinstance(entry, dict) else None
        if isinstance(files, list) and all(isinstance(f, str) for f in files):
            plan = (plan or set()) | set(files)
    return plan


def _builder(wo: str, zone: str | None, rows: list[dict]) -> Callable[[list[dict]], list[dict]]:
    """append_findings' build for rows: given the filed items, the rows not already filed (no plan-check row of the
    same kind and where among the items or the rows it made before), as <wo>#<n>, refused and closed at once."""
    def build(items: list[dict]) -> list[dict]:
        time = host.datetime.now().astimezone().isoformat(timespec="seconds")
        new = []
        for row in rows:
            if any(i.get("by") == BY and i.get("kind") == row["kind"] and i.get("where") == row["where"]
                   for i in items + new):
                continue
            new.append({"id": f"{wo}#{len(items) + len(new) + 1}", "time": time, "by": BY, "also": [], "feature": wo,
                        "wos": [wo], "zone": zone, "where": row["where"], "severity": SEVERITY, "kind": row["kind"],
                        "what": row["what"], "belongs": None, "fixed_by": None, "state": "refused", "closed": time,
                        "reason": REFUSED})
        return new
    return build
