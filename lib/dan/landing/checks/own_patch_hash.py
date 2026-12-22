import hashlib
from pathlib import Path

from dan.landing.checks.own_commit_sides import own_commit_sides
from dan.landing.shared.commands import LAND_TOOL_ENV
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def own_patch_hash(ports: LandingPorts, team: Team, top: Path, base: str) -> str:
    """Hash the sorted stable patch IDs of the request's own non-merge commits."""
    patches = _git_bytes(
        ports, top, "log", "--no-merges", "--format=commit %H", "-p", "--no-color", "--no-ext-diff",
        "HEAD", "--not", base, *own_commit_sides(ports, top, base),
    )
    ids = _git_bytes(ports, top, "patch-id", "--stable", stdin=patches)
    return hashlib.sha256(b"\n".join(sorted(line.split()[0] for line in ids.splitlines()))).hexdigest()


def _git_bytes(ports: LandingPorts, top: Path, *args: str, stdin: bytes = b"") -> bytes:
    try:
        result = ports.proc.run(
            ["git", *args], cwd=str(top), env={**ports.environment(), LAND_TOOL_ENV: "1"}, stdin=stdin,
        )
    except (OSError, ProcessError) as error:
        raise RuntimeError(f"git {args[0]}: {error}") from error
    if result.returncode:
        raise RuntimeError(f"git {args[0]} exited {result.returncode} in {top}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout
