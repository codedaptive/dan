# merge_checked_base: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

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
