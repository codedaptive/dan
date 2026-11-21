# commit_record: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def commit_record(tree: str | Path, commit: str, key: str) -> int:
    """Ask zone-tool for the newest clean unit evidence at this exact commit and key."""
    return subprocess.run([HERE / "zone-tool", "commit-record", commit, "--key", key],
                          cwd=tree, capture_output=True, text=True).returncode
