def request_commits(entries: list[tuple[str, list[str]]], wo: str) -> tuple[list[str], list[str]]:
    own = []
    untrailered = []
    for sha, values in entries:
        if f"rwt-{wo}" in values:
            own.append(sha)
        else:
            untrailered.append(sha)
    return own, untrailered
