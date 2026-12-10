from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def review_fails(tree: Path) -> list[dict]:
    """The failed reviews in request folder `tree`'s guard file (<git dir>/codeteam-test-guards.json, the git dir from
    `git rev-parse --absolute-git-dir` in the folder): each "reviews" row whose verdict is "FAIL" and whose security
    is not true, as {unit, review, time, findings}, its findings each {where, reason, kind} and those of kind
    "security" left out, since those are held and raised on their own (security_findings). [] when the folder is
    gone, is not a git work tree, or has no guard file or no "reviews". A guard file that cannot be parsed raises, so
    the caller keeps the folder. It reads the file itself, not through the zone tool, because it needs each row's
    verdict, unit and review, which review_findings does not give."""
    if not tree.is_dir():
        return []
    r = host.run(tree, "git", "rev-parse", "--absolute-git-dir", check=False)
    guards = host.Path(r.stdout.strip()) / "codeteam-test-guards.json"
    if r.returncode or not r.stdout.strip() or not guards.is_file():
        return []
    return [{"unit": row.get("unit"), "review": row.get("review"), "time": row.get("time"),
             "findings": [{key: finding.get(key) for key in ("where", "reason", "kind")}
                          for finding in row.get("findings") or [] if finding.get("kind") != "security"]}
            for row in host.json.loads(guards.read_text()).get("reviews", [])
            if row.get("verdict") == "FAIL" and row.get("security") is not True]
