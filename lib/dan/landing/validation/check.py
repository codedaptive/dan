from __future__ import annotations

import json
import shlex
from collections.abc import Callable
from pathlib import Path

from dan.landing.comment_only.entries import hang_settings
from dan.landing.landing.workspace import team_env
from dan.landing.shared.commands import git, now
from dan.landing.shared.slot_run import SlotRun
from dan.landing.shared.slot_tool_until_buildq import SlotToolUntilBuildq
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.kinds import kinds_by_name

from .commands import text_run
from .install import ensure_land_check, validate_lock
from .tier import (
    clone_shell_path,
    probed_toolchain_fp,
    ssh,
    tier_host,
    toolchain_cmd,
    toolchain_fp,
)


def run_land_check(ports: LandingPorts, team: Team, a: dict, h: str, group: str, suite: str | None = None, log: str | None = None) -> dict:
    """Queue land-check on the tier and return a queue fault or its final result with available slot timings.
    suite overrides the tier's suite; log overrides h (LAND_LOG), so a rerun at h keeps h's log."""
    suite = (suite or a["suite"]).replace("{zones}", " ".join(shlex.quote(d) for ds in team.zones.values() for d in ds))
    keep = " ".join(a.get("keep", []))
    settings = " ".join(f"{key}={shlex.quote(value)}" for key, value in hang_settings(team.cfg).items())
    kinds = "CODETEAM_KINDS_BY_NAME=1 " if not a.get("local") and kinds_by_name(getattr(team, "m", {}).get("env", {})) else ""
    land_log = f"LAND_LOG={shlex.quote(log)} " if log else ""
    cmd = (f"cd {clone_shell_path(a['path'])} && LAND_KEEP={shlex.quote(keep)} GROUP={shlex.quote(group)} "
           f"CODETEAM_TEST_GROUP={shlex.quote(group)} CARGO_INCREMENTAL=0 {kinds}{land_log}"
           f"{'' if a.get('local') else settings + ' '}~/bin/land-check {h} {shlex.quote(suite)} "
           f"{shlex.quote(toolchain_cmd(a))} {toolchain_fp(ports, a)}")
    if a.get("local"):
        cmd = cmd.replace("~/bin/land-check", "sh .git/land-check", 1)
        r = text_run(ports.proc,
                     ["/bin/sh", "-c", SlotRun.command(str(ports.here / SlotToolUntilBuildq.TOOL), cmd, SlotToolUntilBuildq.FULL)],
                     env=dict(team_env(ports, team, group=None), **a.get("remote_env", {})))
    else:
        r = ssh(ports, a, SlotRun.command(SlotToolUntilBuildq.TOOL, cmd, SlotToolUntilBuildq.FULL))
    return _land_check_result(h, r.returncode, r.stdout, r.stderr)


def _land_check_result(h: str, rc: int, stdout: str, stderr: str) -> dict:
    text = stdout + stderr
    if fault := SlotRun.fault(rc, text):
        result: dict = {"hash": h, "result": "queue fault", "detail": fault}
        if SlotRun.stopped(rc, text):
            result["slot_stopped"] = True
        return result
    line = (stdout.strip().splitlines() or [""])[-1]
    if line.startswith("{"):
        result = json.loads(line, strict=False)
    else:
        result = {"hash": h, "result": "error", "detail": text[-300:] or ("ssh timed out" if rc == 124 else "")}
    if isinstance(result, dict):
        result.update(SlotRun.times(stderr))
    return result


def check_at(ports: LandingPorts, team: Team, a: dict, h: str, group: str, before: Callable | None = None, suite: str | None = None,
             log: str | None = None) -> dict:
    """Push h, ensure land-check is current, then run the tier; the caller owns recording the result. suite and log
    pass through to run_land_check (a rerun alone with its own log, rerun_alone). A tier with a shell (tier_host)
    takes the push through that shell's git-receive-pack; an unknown shell refuses before the push, and a wsl tier with
    no toolchain_fp pinned returns a toolchain result, unpushed: it names the fingerprint to pin when the tier's probe
    (probed_toolchain_fp) answers, and says the fingerprint could not be probed when it does not. A local tier's clone
    first drops its refs/remotes/origin/* refs, which a --shared clone keeps after the source prunes their objects, so
    a push is not refused for a bad object that one of those remote-tracking refs names."""
    # Only install_land_check makes a local tier's clone: install first when it is missing, or the push below fails
    # on every run and the clone is never made (D389, Orc-Codeteam-jj #4075).
    if a.get("local") and not ports.files.exists(Path(a["path"], ".git")) and (detail := ensure_land_check(ports, team, a)) is not None:
        return {"hash": h, "result": "toolchain", "detail": detail, "time": now(ports)}
    if a.get("local"):
        _drop_origin_refs(ports, a["path"])
    dest = a["path"] if a.get("local") else f"{a['host']}:{a['path']}"
    if (prefix := tier_host(ports, a)) is not None and not a.get("toolchain_fp"):
        return {"hash": h, "result": "toolchain", "detail": _unpinned_detail(ports, a), "time": now(ports)}
    # --no-verify: a transport to codeteam's own check clone, not a push of the product (its pre-push gates and LFS
    # upload are for GitHub). --receive-pack is per push, not in GIT_SSH_COMMAND, which every push shares.
    receive = [] if prefix is None else [f"--receive-pack={prefix} git-receive-pack"]
    push = git(ports, team.repo, "push", "-q", "--force", "--no-verify", *receive, dest, f"{h}:refs/codeteam/check/{h[:12]}",
               check=False)
    if push.returncode:
        res = {"hash": h, "result": "error", "detail": f"push to {a['host']} failed: {push.stderr.strip()[:300]}"}
    elif (detail := ensure_land_check(ports, team, a)) is not None:
        res = {"hash": h, "result": "toolchain", "detail": detail}
    else:
        disk = before(team, a) if before else None
        res = run_land_check(ports, team, a, h, group, suite=suite, log=log)
        if disk is not None:
            res["disk"] = disk
    return res | {"time": now(ports)}


def _unpinned_detail(ports: LandingPorts, a: dict) -> str:
    """One line for a wsl tier with no pin: toolchain_fp has nothing to hand land-check, so the tier's own probe
    names the value to pin."""
    if (fp := probed_toolchain_fp(ports, a)) is None:
        return f"wsl tier {a['host']}: no toolchain_fp pinned and its fingerprint could not be probed; pin toolchain_fp in its settings"
    return f'wsl tier {a["host"]}: no toolchain_fp pinned; pin toolchain_fp = "{fp}" in its settings'


def _drop_origin_refs(ports: LandingPorts, path: str) -> None:
    """Delete every refs/remotes/origin/* in the clone at path. The listing's format reads no object, so a ref naming a
    pruned one is listed too; --no-deref deletes refs/remotes/origin/HEAD itself rather than the branch it points at.
    A failed drop is left to the push, which names what is wrong."""
    refs = git(ports, path, "for-each-ref", "--format=delete %(refname)", "refs/remotes/origin/", check=False).stdout
    if refs:
        ports.proc.run(["git", "-C", path, "update-ref", "--no-deref", "--stdin"], stdin=refs.encode(),
                       env=dict(ports.env, **{ports.land_tool_env: "1"}))


def alpha_check(ports: LandingPorts, team: Team, a: dict, h: str) -> dict:
    """Migrate's check uses the validation tier but appends only its own results.jsonl row.

    The check moves the clone, so it waits for a running validation's validate_lock: the clone stays on that run's
    commit until the run ends."""
    with validate_lock(ports, team):
        res = check_at(ports, team, a, h, "validation")
    ports.files.append(team.dir / "results.jsonl", json.dumps(res) + "\n")
    return res
