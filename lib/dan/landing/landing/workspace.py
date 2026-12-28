import errno
import hashlib
import json
import shlex
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

from dan.failures.bounded_lock import bounded_lock
from dan.landing.comment_only.entries import hang_settings
from dan.landing.landing.lock_refused import LockRefused
from dan.landing.positions.guard import record_positions
from dan.landing.shared.commands import LAND_TOOL_ENV, command_text, die, git, out, run
from dan.manifest.landing import jin2
from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.model.errors import FileError
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import locked


@contextmanager
def Lock(ports: LandingPorts, team: Team) -> Iterator[None]:
    """Hold the landing lock through the block; a wait past the team's deadline refuses the step."""
    path, bound = team.dir / "lock", lock_wait_deadline(team.m)
    with ExitStack() as stack:
        try:
            token = stack.enter_context(bounded_lock(ports.files, ports.clock, path, log=fault_log_path(ports.home),
                                                     bound=bound, mode=0o666))
        except FileError as error:
            if error.errno != errno.ETIMEDOUT:
                raise
            try:
                record = json.loads(ports.files.read_text(path, errors="replace"))
            except (ValueError, RecursionError):
                record = None
            pid = record.get("pid") if isinstance(record, dict) else None
            holder = f"pid {pid}" if type(pid) is int else "an unknown holder"
            ports.emit(f"landing lock {path} still held by {holder} after {bound:g} s; the step did not run",
                       file=ports.stderr())
            raise LockRefused() from error
        ports.files.write_locked(token, json.dumps({"pid": ports.pid}))
        yield


def integration_holders(ports: LandingPorts, team):
    """Worktrees on landing or integration; only a lab team's base checkout may hold its single branch."""
    paths, cur = [], None
    refs = {f"branch refs/heads/{team.integration}", f"branch refs/heads/{team.landing}"}
    for line in out(ports, team.repo, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            cur = line[9:]
        elif line in refs:
            paths.append(cur)
    return paths


def move_landing(ports: LandingPorts, team: Team, tip: str, old: str) -> bool:
    """Compare-and-move landing; a lab's checked-out base uses a fast-forward merge. Under [land] v55 a move that
    succeeds is recorded when landing is a guarded ref (a lab team, where it is base)."""
    env = dict(ports.environment(), **{LAND_TOOL_ENV: "1"})
    if team.lab and any(Path(ports.files.realpath(Path(h))) == team.repo for h in integration_holders(ports, team)):
        result = git(ports, team.repo, "merge", "--ff-only", "-q", tip, check=False, env=env)
    else:
        result = git(ports, team.repo, "update-ref", f"refs/heads/{team.landing}", tip, old, check=False, env=env)
    if result.returncode:
        ports.emit(f"{team.landing} did not move: {result.stderr.strip()}; the entry stays queued", file=ports.stderr())
        return False
    record_positions(ports, team, {f"refs/heads/{team.landing}": tip}, "land")
    return True


def prepare(ports: LandingPorts, team, tree):
    """[land].prepare (e.g. `npm ci --prefer-offline --no-audit`): run in the tree when [land].prepare_key (a
    lockfile; default package-lock.json) changed since it last ran there (no mark yet counts as changed).
    The mark (codeteam-prepared: the key's sha256, or none when the key is absent) lives in the tree's git dir.
    An exclusive flock on codeteam-prepare.lock beside the mark covers the check, the run and the mark write, so two
    cuts in one zone folder never run the command at once."""
    cmd = team.c("prepare", None)
    if not cmd:
        return
    key = Path(tree) / team.c("prepare_key", "package-lock.json")
    digest = hashlib.sha256(ports.files.read_bytes(key)).hexdigest() if ports.files.exists(key) else "none"
    mark_dir = Path(out(ports, tree, "rev-parse", "--path-format=absolute", "--git-dir"))
    mark = mark_dir / "codeteam-prepared"
    with locked(mark_dir / "codeteam-prepare.lock", mode=0o666, ports=ports):
        if ports.files.exists(mark) and ports.files.read_text(mark).strip() == digest:
            return
        r = command_text(ports, ["/bin/sh", "-c", cmd], cwd=tree, env=team_env(ports, team))
        if r.returncode:
            die(ports, f"prepare failed in {tree}: {(r.stdout + r.stderr).strip()[-500:]}", 1)
        ports.files.write_text(mark, digest + "\n")


def team_env(ports: LandingPorts, team, group="unit", tier="rit"):
    """The team environment, explicit test group and build-queue hang settings, with CARGO_INCREMENTAL=0 whatever the
    team's [env] says. None leaves the suite to choose its group."""
    env = dict(ports.environment(), ZONE_TEST_ONE_FLAGS="", ZONE_TEST_FLAGS="")
    explicit = team.m.get("env", {})
    env.update(
        {
            k: ports.files.expanduser(
                str(v).replace("{root}", str(team.root)).replace("{home}", str(team.root / "team"))
            )
            for k, v in explicit.items()
        }
    )
    env.update({k: v for k, v in hang_settings(team.m.get("land", {})).items() if k not in explicit})
    if "PYTHONDONTWRITEBYTECODE" not in explicit:
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["CARGO_INCREMENTAL"] = "0"
    env["TIER"] = tier
    if group and not jin2(team.m):
        env["GROUP"] = env[env_name("CODETEAM_TEST_GROUP")] = group
    else:
        env.pop("GROUP", None)
        env.pop(env_name("CODETEAM_TEST_GROUP"), None)
    env.update(
        {
            "MAKEFILES": str(ports.here.parent / "zone" / "zone.mk"),
            env_name("CODETEAM_HOME"): str(ports.here.parent),
            "ZONE_JOB_WAIT": "0",
            "ZONE_CHECK": "0",
            env_name("CODETEAM_LANDING"): "1",
            env_name("CODETEAM_MANIFEST"): str(team.manifest),
        }
    )
    if "TMPDIR" not in team.m.get("env", {}):
        tmp = team.dir / "tmp"
        if not ports.files.is_dir(tmp):
            ports.files.ensure_folder(tmp)
            ports.proc.run(["tmutil", "addexclusion", str(tmp)], stdin=None)
        env["TMPDIR"] = f"{tmp}/"
    return env


def default_check(ports: LandingPorts, team, lt):
    """The tree's type check: make check, cargo check or swift build, else codeteam-land's tool-check for Python, else
    ""."""
    p = Path(lt)
    if run(ports, lt, "make", "-n", "check", check=False).returncode == 0:
        return "make --no-print-directory check"
    if ports.files.exists(p / "Cargo.toml"):
        return "cargo check --workspace --all-targets"
    if ports.files.exists(p / "Package.swift"):
        return "swift build --build-tests"
    if ports.files.glob(p, "**/*.py"):
        return f"{shlex.quote(str(ports.here / 'codeteam-land'))} {shlex.quote(str(team.manifest))} tool-check"
    return ""
