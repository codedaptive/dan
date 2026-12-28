from __future__ import annotations

from pathlib import Path

from dan.integration.git_blob_at import git_blob_at
from dan.landing.shared.commands import REFUSED, git, out
from dan.model.errors import JjError, ProcessError
from dan.model.history import Landing
from dan.landing.shared.tool_identity import TOOL_IDENTITY
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


class _UnreadableBaseLock(SystemExit):
    pass


def cargo_lock_resolution(
    ports: LandingPorts, team: Team, onto: str, squash: str, paths: tuple[str, ...]
) -> str | None:
    merged = git(ports, team.repo, "merge-tree", "--write-tree", "--name-only", "-z", onto, squash, check=False)
    tree, *conflicts = merged.stdout.partition("\0\0")[0].split("\0")
    if merged.returncode != 1 or set(conflicts) != set(paths):
        return None

    directory = ports.files.temporary_folder()
    try:
        root = Path(directory) / "merged"
        env = dict(
            ports.env,
            GIT_INDEX_FILE=str(root.parent / "index"),
            **TOOL_IDENTITY,
        )
        git(ports, team.repo, "read-tree", tree, env=env)
        git(ports, team.repo, "checkout-index", "-a", f"--prefix={root}/", env=env)
        for path in paths:
            lock = root / path
            ports.files.remove(lock, missing_ok=True)
            base, fault = git_blob_at(team.repo, onto, path, ports)
            if fault == "unreadable":
                ports.emit(f"REFUSED: cannot read {path} at {onto}", file=ports.stderr())
                raise _UnreadableBaseLock(REFUSED)
            if base is not None:
                ports.files.write_text(lock, base)
        for path in paths:
            if not _regenerate(ports, root / path):
                return None
        for path in paths:
            blob = out(ports, team.repo, "hash-object", "-w", str(root / path))
            git(ports, team.repo, "update-index", "--cacheinfo", f"100644,{blob},{path}", env=env)
        resolved = git(ports, team.repo, "write-tree", env=env).stdout.strip()
        return git(
            ports,
            team.repo,
            "commit-tree",
            resolved,
            "-p",
            onto,
            "-p",
            squash,
            "-m",
            f"Regenerate {', '.join(paths)}",
            env=env,
        ).stdout.strip()
    finally:
        ports.files.discard_folder(directory)


def _regenerate(ports: LandingPorts, lock: Path) -> bool:
    try:
        commands = [("metadata", "--format-version", "1", "--offline")]
        commands += [
            (*command, *flags)
            for flags in [("--offline",), ()]
            for command in [("update", "-w"), ("generate-lockfile",)]
        ]
        for command in commands:
            if ports.proc.run(["cargo", *command], cwd=lock.parent).returncode == 0:
                return is_file(lock, ports=ports)
    except ProcessError:
        return False
    return False


def land_on_lock_regen(
    ports: LandingPorts, team: Team, folder: Path, onto: str, squash: str, landing: Landing
) -> Landing:
    paths = landing.conflicts
    if landing.landed or not paths or any(Path(path).name != "Cargo.lock" for path in paths):
        return landing
    try:
        resolution = cargo_lock_resolution(ports, team, onto, squash, paths)
    except _UnreadableBaseLock:
        raise
    except SystemExit:
        return landing
    if resolution is None:
        return landing
    try:
        answer = ports.history.codeteam_ccwuji(["land", squash, "--resolution", resolution], folder)
    except JjError as error:
        after = git(ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.integration}", check=False)
        if after.returncode or after.stdout.strip() != onto:
            raise
        ports.emit(f"ccwuji refused lock resolution {resolution}: {' '.join(str(error).splitlines())}")
        return landing
    ports.emit(f"lock-regenerated: {', '.join(paths)} on the resolution {resolution}")
    return Landing(True, answer["integration"], (), (), tuple(answer.get("settled", ())))
