# doc_fix_facts: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def doc_fix_facts(team: Team, rec: dict, env: dict) -> tuple[str, dict]:
    """The tree object the tree's files would commit as, staged with `add -A` in the index file env names, and
    doc_fix_refusal's facts about its delta from HEAD: D412's detector (diff_code_files) less the test moves into
    integration or validation (diff_test_moves), then the code-read documents (code_read_docs), as "code"; the
    documents that take the request crew (doc_fix_crew_docs) as "crew"; every test move as "moves", the paths of the
    moves into unit as "unit_moves" (D576), the zone's walls, and whether the team runs branch flow v5.5 as "v55"
    (a stand-in team without the attribute is v5.5, the default for a landing team)."""
    tree, branch = rec["tree"], rec["branch"]
    git(tree, "add", "-A", env=env)
    written = git(tree, "write-tree", env=env).stdout.strip()
    delta = diff_code_files(tree, "HEAD", written, team.c("docs_only_suffixes", [".md"]))
    found = delta and diff_test_moves(tree, "HEAD", written, delta[1], team.c("test_globs", []))
    if found is None:
        die(f"{rec['wo']}: git diff HEAD {written} failed in {tree}", 1)
    merging = git(tree, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
    head_ref = git(tree, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    return written, {"wo": rec["wo"], "branch": branch, "on_branch": head_ref == f"refs/heads/{branch}" and not merging,
                     "head": out(tree, "rev-parse", "HEAD"), "tip": rec["tip"], "changed": delta[0],
                     "outside": outside_walls(team, rec, delta[0]),
                     "code": found[1] + code_read_docs(team, delta[0]), "crew": doc_fix_crew_docs(team, delta[0]),
                     "moves": found[0],
                     "unit_moves": [move["path"] for move in found[0] if move["group"] == "unit"],
                     "v55": getattr(team, "v55", True) is True}
