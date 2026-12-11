"""Mail to a team that lives on the other machine (Bob, 2026-12-07: moot and aimodel run on this Mac or on omega).

~/devlop/.codeteam-hosts.json names the machines and where each team lives now:
    {"machines": {"mac": {"local_name": "bob-mbpm", "ssh": "bob@bob-mbpm.local"},
                  "omega": {"local_name": "omega", "ssh": "claude@omega"}},
     "teams": {"moot": "omega", "aimodel": "omega"}}
A team not listed lives on the machine named "mac". When `codeteam2 say` or `codeteam say` writes to a team that lives
on another machine, by the team's own manifest (see is_team_manifest; any other <team>.toml is delivered here), the
command goes to ~/devlop/.codeteam-mail-outbox/ instead, and that machine's forwarder
(codeteam-mail-forward, launchd every 10 s) runs the same command on the team's machine over ssh. A command the
forwarder runs carries CODETEAM_MAIL_FORWARDED=1 and is always delivered where it runs, so nothing bounces.
With no hosts file, or for a team on this machine, nothing changes.
"""
import datetime
import json
import os
import platform
import time

HOSTS = "devlop/.codeteam-hosts.json"
OUTBOX = "devlop/.codeteam-mail-outbox"


def _home():
    return os.path.expanduser("~")


def _home_prefixes():
    # On omega /Users/bob is a link to /Users/claude: a path may arrive under either name.
    h = _home()
    return sorted({h, os.path.realpath(h), "/Users/bob"}, key=len, reverse=True)


def home_relative(path):
    """'devlop/...' for a path under the home folder (any of its names), else None."""
    p = os.path.abspath(path)
    for pre in _home_prefixes():
        if p == pre or p.startswith(pre + "/"):
            return p[len(pre):].lstrip("/")
    return None


def team_of(manifest):
    return os.path.splitext(os.path.basename(manifest))[0]


def is_team_manifest(manifest, team):
    """True when manifest is the team's own: under ~/devlop/team-<team>/ by its own path or the path its links lead
    to. A file elsewhere that is only named <team>.toml (a test's scratch manifest) is not, so its mail stays here."""
    for p in (os.path.abspath(manifest), os.path.realpath(manifest)):
        r = home_relative(p)
        if r is not None and r.startswith(f"devlop/team-{team}/"):
            return True
    return False


def this_machine(hosts):
    node = platform.node().split(".")[0].lower()
    for name, m in hosts.get("machines", {}).items():
        if m.get("local_name", "").lower() == node:
            return name
    return None


def load_hosts():
    try:
        with open(os.path.join(_home(), HOSTS)) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def destination(manifest, env=os.environ):
    """The machine a message to this manifest's team must go to, or None to deliver here."""
    if env.get("CODETEAM_MAIL_FORWARDED") == "1":
        return None
    hosts = load_hosts()
    if not hosts:
        return None
    here = this_machine(hosts)
    team = team_of(manifest)
    if not is_team_manifest(manifest, team):
        return None
    there = hosts.get("teams", {}).get(team, "mac")
    if here is None or there == here or there not in hosts.get("machines", {}):
        return None
    return there


def queue(machine, program, args):
    """Writes the command to the outbox for `machine`; returns the line the sender sees."""
    box = os.path.join(_home(), OUTBOX)
    os.makedirs(box, exist_ok=True)
    # Only the manifest (args[1]) is a path to translate; every other word, the message text included, goes as typed
    # (Kong, carry-mail-route-shared: a message naming a path was changed on delivery).
    rel_args = list(args)
    if len(args) > 1 and args[1].startswith("/") and (r := home_relative(args[1])) is not None:
        rel_args[1] = {"home": r}
    entry = {"to": machine, "program": home_relative(program), "args": rel_args,
             "queued": datetime.datetime.now().isoformat(timespec="seconds")}
    name = f"{time.time_ns()}-{os.getpid()}.json"
    tmp = os.path.join(box, "." + name)
    with open(tmp, "w") as fh:
        json.dump(entry, fh)
    os.replace(tmp, os.path.join(box, name))
    return f"{datetime.datetime.now():%Y-%m-%d %H:%M} | queued for {machine} | {' '.join(args[2:6])}"


def route_away(manifest, program, args):
    """True when the message was queued for another machine (the caller then stops)."""
    there = destination(manifest)
    if there is None:
        return False
    print(queue(there, program, args))
    return True
