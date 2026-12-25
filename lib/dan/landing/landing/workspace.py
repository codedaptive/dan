import hashlib
from pathlib import Path

from dan.landing.comment_only.entries import hang_settings
from dan.landing.shared.commands import command_text, die, out
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.zone.storage import locked


class Lock:
    """Hold a team's landing lock through one block, including exceptional exits."""

    def __init__(self, ports: LandingPorts, team):
        self.files = ports.files
        self.path = team.dir / "lock"
        self.token = None

    def __enter__(self):
        self.token = self.files.lock(self.path, mode=0o666, truncate=True)
        return self

    def __exit__(self, *exc):
        self.files.unlock(self.token)
        self.token = None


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


def team_env(ports: LandingPorts, team, group="unit"):
    """The team environment, explicit test group and build-queue hang settings, with CARGO_INCREMENTAL=0 whatever the
    team's [env] says. None leaves the suite to choose its group."""
    # Set and empty defeats make's ?= timeout/cache defaults; a team's explicit [env] flags still take precedence.
    env = dict(ports.environment(), ZONE_TEST_ONE_FLAGS="", ZONE_TEST_FLAGS="")
    # {root} and {home} as v1 expands them for sessions (aimodel's MOOT_CHECKOUT = "{root}/moot/current" reached its
    # gate unexpanded, and 344 tests errored on the literal path)
    explicit = team.m.get("env", {})
    env.update(
        {
            k: ports.files.expanduser(
                str(v).replace("{root}", str(team.root)).replace("{home}", str(team.root / "team"))
            )
            for k, v in explicit.items()
        }
    )
    # [land]'s hang_min and hang_cpu_pct replace an inherited value but not one the team's [env] names itself.
    env.update({k: v for k, v in hang_settings(team.m.get("land", {})).items() if k not in explicit})
    if "PYTHONDONTWRITEBYTECODE" not in explicit:
        # The landing tool's trees outlive a run: a bytecode cache one run writes, a later test that reads the tree
        # finds (Orc-Aimodel #4014, D367).
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Over a team's [env]: a landing builds once in a fresh or warm tree, so incremental data is overhead (half or
    # more of a cargo-target: tessera, 4.4 of 8.2 GB and 6.3 of 8.6 GB) and sccache cannot cache incremental compiles.
    # Sessions get their env from their launch scripts, not here: this changes only the landing tool's builds
    # (SPEC-cargo-incremental section 1.3).
    env["CARGO_INCREMENTAL"] = "0"
    if group and not jin2(team.m):
        env["GROUP"] = env["CODETEAM_TEST_GROUP"] = group
    else:
        env.pop("GROUP", None)
        env.pop("CODETEAM_TEST_GROUP", None)
    env.update(
        {
            "MAKEFILES": str(ports.here.parent / "zone" / "zone.mk"),
            "CODETEAM_HOME": str(ports.here.parent),
            "ZONE_JOB_WAIT": "0",  # the gate waits for its queued tests however long (0: no limit)
            "ZONE_CHECK": "0",
            "CODETEAM_LANDING": "1",
            "CODETEAM_MANIFEST": str(team.manifest),
        }
    )
    if "TMPDIR" not in team.m.get("env", {}):  # like an agent's scratchpad: tests may refuse /var/folders
        tmp = team.dir / "tmp"
        if not ports.files.is_dir(tmp):
            ports.files.ensure_folder(tmp)
            ports.proc.run(["tmutil", "addexclusion", str(tmp)], stdin=None)
        env["TMPDIR"] = f"{tmp}/"
    return env
