from __future__ import annotations

import errno
import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.shared.commands import die, git
from dan.landing.wo_trees.links import root_links
from dan.manifest.landing import jin2
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import locked

from .remote_check import REMOTE_CHECK
from .tier import alpha_cfg, ssh


@contextmanager
def validate_lock(ports: LandingPorts, team: Team) -> Iterator[None]:
    """Hold team.dir/validate.lock, blocking until it is free, for as long as the block runs.

    The runner holds this lock around each run, so the validation clone stays on its commit until the run ends;
    every other command that moves the clone waits for it. Taken only by a command, or a step it runs with no other
    lock held, never in check_at or anything the runner calls under its hold, or the runner deadlocks on itself."""
    with locked(team.dir / "validate.lock", mode=0o666, ports=ports):
        yield


def land_check_digest() -> str:
    # Hash the script itself: a hand-bumped version can be forgotten when its argument contract changes.
    return hashlib.sha256(REMOTE_CHECK.encode()).hexdigest()


def installed_land_check_digest(ports: LandingPorts, a: dict) -> str:
    if a.get("local"):
        try:
            return hashlib.sha256(ports.files.read_bytes(Path(a["path"], ".git", "land-check"))).hexdigest()
        except OSError as error:
            if error.errno != errno.ENOENT:
                raise
            return ""
    return ssh(ports, a, "shasum -a 256 ~/bin/land-check 2>/dev/null | cut -c1-64", timeout=60).stdout.strip()


def install_land_check(ports: LandingPorts, team: Team, a: dict) -> str | None:
    try:
        if a.get("local"):                           # a clone on this machine (teams without alphallm)
            if not ports.files.exists(Path(a["path"], ".git")):
                r = git(ports, team.repo, "clone", "-q", "--shared", "--no-checkout", str(team.repo), a["path"], check=False)
                if r.returncode:
                    return r.stderr.strip()
                ports.exclude([Path(a["path"])])    # the validation clone and its builds (Q-58)
            root_links(ports, team, a["path"])
            tmp = Path(a["path"], ".git", "land-check.new")  # rename so a running shell keeps reading its copy
            ports.files.write_text(tmp, REMOTE_CHECK)
            ports.files.move_atomic(tmp, Path(a["path"], ".git", "land-check"))
            return None
        r = ssh(ports, a, f"mkdir -p ~/bin && cat > ~/bin/land-check.new && chmod +x ~/bin/land-check.new && "
                   f"mv ~/bin/land-check.new ~/bin/land-check && cd {a['path']} && git rev-parse --git-dir",
                timeout=60, input=REMOTE_CHECK)
        if r.returncode:
            return r.stderr.strip()
        ms = int(a.get("slow_ms", 0))
        conf = (f"OTHER_SWIFT_FLAGS = $(inherited) -Xfrontend -warn-long-function-bodies={ms} "
                f"-Xfrontend -warn-long-expression-type-checking={ms}\n") if ms else ""
        ssh(ports, a, "cat > ~/land-slow.xcconfig.new && mv ~/land-slow.xcconfig.new ~/land-slow.xcconfig" if ms
            else "rm -f ~/land-slow.xcconfig", timeout=60, input=conf)
        return None
    except (OSError, SystemExit, ProcessError) as ex:
        return str(ex)


def ensure_land_check(ports: LandingPorts, team: Team, a: dict) -> str | None:
    try:
        if installed_land_check_digest(ports, a) == land_check_digest():
            return None
    except (Exception, SystemExit):
        pass                                        # an unreadable installed copy also needs reinstalling
    error = install_land_check(ports, team, a)
    if error is None:
        return None
    return (f"Installed land-check is stale (differs from this codeteam-land's) and could not be reinstalled: "
            f"{error!r}. Manual fix: codeteam-land {team.manifest} alpha-install")


def cmd_alpha_install(ports: LandingPorts, team, args):
    """Install land-check and the clone on the validation tier.

    On a local tier whose clone's land-check already matches this codeteam-land's, it only adds any manifest
    [root_links] entry still missing beside the clone and prints `alpha-install: already done`; otherwise install_land_check clones the repo when .git is missing and rewrites the
    clone's land-check. On a remote tier it always rewrites ~/bin/land-check on the host. A running validation reads
    that script, so the install waits for its validate_lock."""
    if jin2(team.m):
        ports.stdout(f"Jin reads validation proof in {team.repo}")
        return
    a = alpha_cfg(ports, team) or die(ports, "no [land.alphallm] host, path and suite in the manifest")
    with validate_lock(ports, team):
        try:
            current = a.get("local") and installed_land_check_digest(ports, a) == land_check_digest()
        except (Exception, SystemExit):
            current = False                         # an unreadable installed copy needs reinstalling
        if current:
            try:
                root_links(ports, team, a["path"])         # a [root_links] entry added since the first install still links
            except OSError as ex:
                die(ports, f"alpha-install failed: {ex}")
            ports.stdout("alpha-install: already done")
            return
        error = install_land_check(ports, team, a)
    if error is not None:
        die(ports, f"alpha-install failed: {error}")
    if a.get("local"):
        ports.stdout(f"installed land-check in {a['path']}")
        return
    ports.stdout(f"installed ~/bin/land-check on {a['host']}; clone {a['path']} ok")
