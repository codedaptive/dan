host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time


def git(repo, *a):
    return host.subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, timeout=30).stdout.strip()
