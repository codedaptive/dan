import re
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.model.errors import ProcessError
from dan.model.mail import FLAG_NO_WAKE
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.paths.new_stored_names import NEW_STORED
from dan.scheduler.fault_log_tool import FAULT_LOG_TOOL, FAULT_LOG_VERSION
from dan.team.constants import CODETEAM2
from dan.timefmt.stamp import Stamp, stamp

_SESSION = env_name("CODETEAM_SESSION")
_NOT_SENT = ", not sent: queued, the loop retries it"


def forward(ports, team, rt, a, kind, name, manifest, text, to="orc", *, retry_id: int | None = None) -> bool | None:
    timeout_s = float(team.cfg.get("forward_timeout_s", 15))
    manifest = ports.files.resolve(manifest)
    no_wake = getattr(a, "no_wake", False)
    hold = ["--no-wake"] if no_wake else []
    argv = [str(CODETEAM2), "say", str(manifest), *hold, "general", a.sender, kind, to,
            f"[from team {team.product}] {text}"]
    reason, note, outcome = _outcome(ports, argv, manifest.stem, timeout_s)
    mid = retry_id
    if mid is None:
        mid = rt.store.add(a.channel, a.sender, kind, name, NEW_STORED.sender, text, flags=FLAG_NO_WAKE if no_wake else 0)
    marked = rt.store.mark(mid, "queued" if reason else "delivered", note, only_from="queued")
    if reason:
        append_fault(ports.files, ports.clock, fault_log_path(ports.env["HOME"]), tool=FAULT_LOG_TOOL,
                     version=FAULT_LOG_VERSION, reason=reason, folder=str(Path(team.manifest).parent), minutes_lost=0.0)
    if retry_id is not None:
        if reason == "forward-timeout":
            return None
        return marked and not reason
    if not a.channel.startswith("link:"):
        team.mirror_to_channel_log(a.channel, a.sender, kind, name, text)
    ports.out(f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | #{mid} | {a.sender} | {kind} {name} -> team "
              f"{manifest.stem}{outcome} | {text}")
    return not reason


def _outcome(ports, argv, stem, timeout_s):
    try:
        r = ports.proc.run(argv, stdin=None, timeout=timeout_s,
                           env={k: v for k, v in ports.env.items() if k != _SESSION})
    except ProcessError as e:
        if e.timeout is None:
            return _failed(stem, str(e))
        return "forward-timeout", f"forward to {stem} timed out after {e.timeout:g} s", _NOT_SENT
    if r.returncode:
        return _failed(stem, r.error_text() or r.text())
    queued = re.search(r"^[\d-]+ [\d:]+ \| (queued for \S+) \|", r.text(), re.M)
    if queued:
        return None, queued[1], f", {queued[1]}"
    return None, f"forwarded to {stem}", ""


def _failed(stem, text):
    return "forward-failed", f"forward to {stem} failed: {text.strip()[:200]}", _NOT_SENT
