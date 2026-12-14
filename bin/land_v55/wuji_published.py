from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wuji_published(team: Team, rec: dict, what: str) -> str | None:
    """Return the published tip for unfinished bookkeeping, or None if base differs from integration.
    G7's receipts commit, or the tested tip when there was no receipts commit, must match integration.
    A missing or mismatched commit or a different base at origin refuses the finish (exit 3).
    If origin cannot be read, warn and use the local base."""
    base = team.m.get("base", "main")
    main = host.out(team.repo, "rev-parse", f"refs/heads/{base}")
    integration = host.out(team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if main != integration:
        return None
    g7 = rec.get("g7_receipts", {}).get("commit") or rec.get("g7_tested")
    if g7 != integration:
        host.die(f"{what} pass: {base} and integration are at {integration[:10]}, but G7's receipts commit is "
                 f"{g7[:10] if g7 else 'not recorded'}: the published commit is not the one G7 passed; nothing "
                 "published", host.GATE)
    r = host.git(team.repo, "ls-remote", "origin", f"refs/heads/{base}", check=False,
                 env={**host.os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if r.returncode or not r.stdout.strip():
        print(f"{what}: origin's {base} was not read; the finish goes by the local {base} at {integration[:10]}",
              file=host.sys.stderr)
        return integration
    origin = r.stdout.split()[0]
    if origin != integration:
        host.die(f"{what} pass: origin's {base} is at {origin[:10]}, but {base} and integration are at "
                 f"{integration[:10]}: origin never got the publish or moved after it; nothing published", host.GATE)
    return integration
