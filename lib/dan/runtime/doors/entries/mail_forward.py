"""Delivers this machine's queued team mail to the machine the team lives on (Bob, 2026-12-07).

launchd com.codeteam.mail-forward runs it every 10 s on each machine, with Apple's /usr/bin/python3 (3.9): macOS
refuses the local network to a launchd job whose process is Homebrew's Python. Entries in
~/.local/state/codeteam/mail-outbox/ go oldest first. At startup the forwarder adopts entries from
~/devlop/.codeteam-mail-outbox/. Each entry runs the sender's command on the other machine over ssh,
and is removed once it succeeded. An entry with no string `program` or no `args` list cannot be run: it goes
straight to refused/ with one NOTE to creator, and no ssh call is made. An unreachable machine keeps the entry
and its later mail waits. A remote FAILED entry stays queued and is retried each run without holding later mail.
On the first failure the forwarder tries once to write a tool-fault line and logs any error to forward.log.
Once that machine has accepted a later entry, or 24 h after the first failure, it goes to refused/ with one NOTE to
creator, as an entry that cannot be run and any other refusal do.
The log is ~/.local/state/codeteam-mail-forward/forward.log.
"""
import datetime
import fcntl
import json
import os
import re
import subprocess
import time
from pathlib import Path

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.paths.env_name import env_name
from dan.paths.new_stored_names import NEW_STORED
from dan.runtime.link_log import link_log
from dan.program.mail import mail_route
from dan.team.constants import CODETEAM2, TEAMS
from dan.team.mail_route import remote_command


HOME = os.path.expanduser("~")
STATE = Path(HOME) / ".local/state/codeteam-mail-forward"
FAILED = STATE / "failed"


def _log(text: str) -> None:
    with (STATE / "forward.log").open("a") as fh:
        fh.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")


def _fault(box: str) -> None:
    try:
        from dan.failures.append_fault import append_fault
        from dan.paths.fault_log import fault_log_path
        from dan.paths.program_name import program_name
        append_fault(LocalFiles(), SystemClock(), fault_log_path(HOME), tool=program_name("codeteam-mail-forward"),
                     version="5.5", reason="forward-failed", folder=box, minutes_lost=0)
    except Exception as error:
        _log(f"fault line not written: {error}")


def _keep_failed(machine, path, out):
    name = path.name
    marker = FAILED / name
    if not marker.exists():
        _fault(str(path.parent))
        marker.write_text(json.dumps({"first": time.time(), "machine": machine, "later_accepted": False}))
        _log(f"FORWARD FAILED on {machine} {name} (kept; retried next run): {out}")
        return True
    data = json.loads(marker.read_text())
    if data["later_accepted"] or time.time() - data["first"] >= 24 * 60 * 60:
        return False
    _log(f"FORWARD FAILED on {machine} {name} (kept)")
    return True


def _accepted(machine, path, entry, out):
    path.unlink()
    (FAILED / path.name).unlink(missing_ok=True)
    for marker in FAILED.glob("*.json"):
        if marker.name >= path.name:
            continue
        data = json.loads(marker.read_text())
        if data["machine"] == machine and not data["later_accepted"]:
            data["later_accepted"] = True
            marker.write_text(json.dumps(data))
    _log(f"delivered {path.name} to {machine}: {out}")
    rec = entry.get("link")
    if isinstance(rec, dict):
        try:
            link_log(LocalFiles(), SystemClock(), rec["channel"], rec["sender"], rec["kind"], rec["to"], rec["text"])
        except (KeyError, TypeError, OSError, ValueError) as e:
            _log(f"link log not written for {path.name}: {e!r}")


def _refuse(machine, path, entry, out):
    refused = path.parent / "refused"
    refused.mkdir(exist_ok=True)
    path.replace(refused / path.name)
    (FAILED / path.name).unlink(missing_ok=True)
    _log(f"REFUSED on {machine} {path.name} (moved to refused/): {out}")
    args = entry.get("args")
    words = [a if isinstance(a, str) else "~/" + a["home"] for a in args] if isinstance(args, list) else []
    subprocess.run([str(CODETEAM2), "say", str(TEAMS / "codeteam-jj.toml"), "general", NEW_STORED.sender, "NOTE", "creator",
                    f"Mail refused on {machine}, not delivered: {' '.join(words[1:6])}: {out[:300]}"],
                   capture_output=True, text=True, timeout=60, env={**os.environ, env_name("CODETEAM_MAIL_FORWARDED"): "1"})


def _runnable(entry):
    return isinstance(entry.get("program"), str) and isinstance(entry.get("args"), list)


def _forward(path, hosts, blocked):
    try:
        entry = json.loads(path.read_text())
    except (OSError, ValueError):
        _log(f"unreadable {path.name}, left in place")
        return
    machine = entry.get("to")
    if not _runnable(entry):
        _refuse(machine, path, entry, "no program or args to run")
        return
    if machine in blocked:
        return
    ssh = hosts.get("machines", {}).get(machine, {}).get("ssh")
    if not ssh:
        _log(f"no machine for {path.name} ({machine}), left in place")
        blocked.add(machine)
        return
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", ssh, remote_command(entry)],
                           capture_output=True, text=True, timeout=180)
        code, output = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        code, output = 255, "timed out"
    out = output.strip().replace("\n", " / ")[:300]
    if code == 0:
        _accepted(machine, path, entry, out)
    elif code == 255:
        _log(f"NOT REACHED {machine} for {path.name} (kept; later mail for {machine} waits): {out}")
        blocked.add(machine)
    elif re.search(r"-> team \S+ \(FAILED\)", output) and _keep_failed(machine, path, out):
        return
    else:
        _refuse(machine, path, entry, out)


def mail_forward(root: Path, argv: list[str]) -> None:
    route = mail_route()
    box = Path(route.adopt_old_outbox())
    if not box.is_dir() and not FAILED.is_dir():
        return
    FAILED.mkdir(parents=True, exist_ok=True)
    lock = (STATE / "lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    for marker in FAILED.glob("*.json"):
        if not (box / marker.name).exists():
            os.unlink(marker)
    hosts = route.load_hosts()
    if not hosts:
        return
    blocked = set()
    for path in sorted(box.glob("*.json")):
        if not path.name.startswith("."):
            _forward(path, hosts, blocked)
