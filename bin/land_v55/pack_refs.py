from __future__ import annotations

host: object


def pack_refs(team: Team) -> None:
    try:
        result = host.git(team.repo, "pack-refs", "--all", check=False)
        if not result.returncode:
            return
        error = result.stderr or f"git exited {result.returncode}"
    except OSError as exc:
        error = str(exc)
    print(f"pack-refs: {team.repo}:", error.partition("\n")[0], file=host.sys.stderr)
