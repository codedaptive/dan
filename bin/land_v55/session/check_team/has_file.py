host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time


def has_file(repo, name):
    out = host.git(repo, "ls-files", f"*{name}", name)
    return bool(out)
