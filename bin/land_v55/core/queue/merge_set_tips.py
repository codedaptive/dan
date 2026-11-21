# merge_set_tips: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def merge_set_tips(tree: str | Path, members: list[tuple[dict, str | None]]) -> None:
    git(tree, "checkout", "-q", "--detach", members[0][0]["tip"])
    for rec, _ in members[1:]:
        merged = git(tree, "merge", "--no-edit", rec["tip"], check=False)
        if merged.returncode:
            why = merge_failure(tree, merged)
            git(tree, "merge", "--abort", check=False)      # nothing to abort when git refused to start
            print(f"{rec['wo']}: combining the landing set {why}")
            sys.exit(CONFLICT)
