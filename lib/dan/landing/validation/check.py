from __future__ import annotations

import json
import shlex
from collections.abc import Callable
from pathlib import Path

from dan.landing.comment_only.entries import hang_settings
from dan.landing.landing.workspace import team_env
from dan.landing.shared.commands import git, now
from dan.landing.shared.remote_timeout import remote_timeout
from dan.landing.shared.slot_run import SlotRun
from dan.landing.shared.slot_tool_until_buildq import SlotToolUntilBuildq
from dan.landing.shared.timed_out import timed_out
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.kinds import kinds_by_name

from .commands import text_run
from .install import ensure_land_check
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
    if a.get("local") and not ports.files.exists(Path(a["path"], ".git")) and (detail := ensure_land_check(ports, team, a)) is not None:
        return {"hash": h, "result": "toolchain", "detail": detail, "time": now(ports)}
    if a.get("local"):
        _drop_origin_refs(ports, a["path"])
    if (prefix := tier_host(ports, a)) is not None and not a.get("toolchain_fp"):
        return {"hash": h, "result": "toolchain", "detail": _unpinned_detail(ports, a), "time": now(ports)}
    if (failure := _push_failure(ports, team, a, h, prefix)) is not None:
        res = {"hash": h, "result": "error", "detail": f"push to {a['host']} {failure}"}
    elif (detail := ensure_land_check(ports, team, a)) is not None:
        res = {"hash": h, "result": "toolchain", "detail": detail}
    else:
        disk = before(team, a) if before else None
        res = run_land_check(ports, team, a, h, group, suite=suite, log=log)
        if disk is not None:
            res["disk"] = disk
    return res | {"time": now(ports)}


def _push_failure(ports: LandingPorts, team: Team, a: dict, h: str, prefix: str | None) -> str | None:
    """Push h to the tier's clone, through the tier's shell when prefix names one, without the product's pre-push
    hooks; None, or how the push failed. Only a push to another host has a deadline."""
    local = a.get("local")
    receive = [] if prefix is None else [f"--receive-pack={prefix} git-receive-pack"]
    try:
        push = git(ports, team.repo, "push", "-q", "--force", "--no-verify", *receive,
                   a["path"] if local else f"{a['host']}:{a['path']}", f"{h}:refs/codeteam/check/{h[:12]}",
                   check=False, timeout=None if local else remote_timeout(team))
    except GitError as error:
        if (token := timed_out(error)) is None:
            raise
        return token
    return f"failed: {push.stderr.strip()[:300]}" if push.returncode else None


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
