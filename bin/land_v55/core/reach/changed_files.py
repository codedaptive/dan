# changed_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- reach

# Commits own_base built by merging incomparable bases. Such a commit is not an ancestor of HEAD, so a three-dot diff
# from it would take one merge base again and re-enter the criss-cross; changed_files diffs it two-dot.
MERGED_BASES: set[str] = set()


def changed_files(tree, base, head="HEAD"):
    span = [base, head] if base in MERGED_BASES else [f"{base}...{head}"]
    return [f for f in out(tree, "diff", "--name-only", *span).splitlines() if f]
