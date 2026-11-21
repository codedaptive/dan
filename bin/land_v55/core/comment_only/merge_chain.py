# merge_chain: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def merge_chain(old: str, members: list[tuple[str, str]], merge_one) -> tuple[list[tuple[str, str]], list[str], str | None]:
    commits = []
    for wo, tip in members:
        commit, files = merge_one(old, wo, tip)
        if commit is None:
            return [], files, wo
        commits.append((wo, commit))
        old = commit
    return commits, [], None
