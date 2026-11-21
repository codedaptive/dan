from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def git(repo, *args, check=True):
    r = host.subprocess.run(["git", "-C", str(repo), *map(str, args)],
                       capture_output=True, text=True, env=host._git_env())
    if check and r.returncode != 0:
        host.sys.exit(f"git {' '.join(map(str, args))} failed in {repo}:\n{r.stderr.strip()}")
    return r
