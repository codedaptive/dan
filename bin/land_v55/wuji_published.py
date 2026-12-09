from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wuji_published(team: Team, rec: dict, what: str) -> str | None:
    """Under history "ccwuji", the commit Wuji already published for the waiting landing whose codeteam bookkeeping
    never ran, so the verdict finishes it without publishing again; None when nothing was published (base and
    integration differ) or under jj, and the normal publish runs. Wuji keeps integration ahead of origin while a
    landing is in flight, and a back-out puts integration back on origin, so a local base ref equal to integration
    means no landing is in flight; that the waiting landing is what was published is shown by G7's receipts commit
    being integration's. Refused (exit 3, the record left waiting) when
    G7's receipts commit is not integration's (or was not recorded), or when origin's base, read, is not integration's;
    an origin that cannot be read is one stderr line and the finish goes by the local base."""
    if host.codeteam_jj.history() != "ccwuji":
        return None
    base = team.m.get("base", "main")
    main = host.out(team.repo, "rev-parse", f"refs/heads/{base}")
    integration = host.out(team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if main != integration:
        return None
    g7 = rec.get("g7_receipts", {}).get("commit")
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
