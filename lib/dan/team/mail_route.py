"""Mail to a team that lives on the other machine (Bob, 2026-12-07: moot and aimodel run on this Mac or on omega).

~/devlop/.codeteam-hosts.json names the machines and where each team lives now:
    {"machines": {"mac": {"local_name": "bob-mbpm", "ssh": "bob@bob-mbpm.local"},
                  "omega": {"local_name": "omega", "ssh": "claude@omega"}},
     "teams": {"moot": "omega", "aimodel": "omega"}}
A team not listed lives on the machine named "mac". When `codeteam2 say` or `codeteam say` writes to a team that lives
on another machine, by the team's own manifest, the
command goes to ~/devlop/.codeteam-mail-outbox/ instead, and that machine's forwarder
(codeteam-mail-forward, launchd every 10 s) runs the same command on the team's machine over ssh. A command the
forwarder runs carries CODETEAM_MAIL_FORWARDED=1 and is always delivered where it runs, so nothing bounces.
With no hosts file, or for a team on this machine, nothing changes.
"""
from __future__ import annotations

import datetime
import json
import os
import shlex
from dataclasses import dataclass
from collections.abc import Callable, Mapping

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files

HOSTS = "devlop/.codeteam-hosts.json"
OUTBOX = "devlop/.codeteam-mail-outbox"


@dataclass
class MailRoute:
    files: Files
    clock: Clock
    home: str
    cwd: str
    node: str
    pid: int
    env: Mapping[str, str]
    emit: Callable[[str], None]
    install_teams: str

    def _home_prefixes(self):
        # On omega /Users/bob is a link to /Users/claude: a path may arrive under either name.
        h = self.home
        return sorted({h, self.files.realpath(h), "/Users/bob"}, key=len, reverse=True)

    def home_relative(self, path):
        """'devlop/...' for a path under the home folder (any of its names), else None."""
        p = os.path.normpath(os.path.join(self.cwd, path))
        for pre in self._home_prefixes():
            if p == pre or p.startswith(pre + "/"):
                return p[len(pre):].lstrip("/")
        return None

    @staticmethod
    def team_of(manifest):
        return os.path.splitext(os.path.basename(manifest))[0]

    def is_team_manifest(self, manifest: str, team: str) -> bool:
        path = os.path.join(self.cwd, manifest)
        try:
            relatives = [self.home_relative(p) or "" for p in (manifest, self.files.realpath(path))]
            if any(r.startswith(f"devlop/team-{team}/") for r in relatives):
                return True
            install_rel = self.home_relative(self.install_teams)
            if install_rel is not None and f"{install_rel}/{team}.toml" in relatives:
                return True

            from dan.manifest.team_folder import team_folder

            f_rel = self.home_relative(team_folder(self.files, self.files.read_manifest(path), path))
        except (OSError, ValueError, RuntimeError):
            return False
        return f_rel is not None and any(r.startswith(f"{f_rel}/") for r in relatives)

    def this_machine(self, hosts):
        node = self.node.split(".")[0].lower()
        for name, m in hosts.get("machines", {}).items():
            if m.get("local_name", "").lower() == node:
                return name
        return None

    def load_hosts(self):
        try:
            return json.loads(self.files.read_text(os.path.join(self.home, HOSTS)))
        except (OSError, ValueError):
            return None

    def destination(self, manifest):
        """The machine a message to this manifest's team must go to, or None to deliver here."""
        if self.env.get("CODETEAM_MAIL_FORWARDED") == "1":
            return None
        hosts = self.load_hosts()
        if not hosts:
            return None
        here = self.this_machine(hosts)
        team = self.team_of(manifest)
        if not self.is_team_manifest(manifest, team):
            return None
        there = hosts.get("teams", {}).get(team, "mac")
        if here is None or there == here or there not in hosts.get("machines", {}):
            return None
        return there

    def queue(self, machine, program, args):
        """Writes the command to the outbox for `machine`; returns the line the sender sees."""
        box = os.path.join(self.home, OUTBOX)
        self.files.ensure_folder(box)
        # Only the manifest (args[1]) is a path to translate; every other word, the message text included, goes as typed
        # (Kong, carry-mail-route-shared: a message naming a path was changed on delivery).
        rel_args = list(args)
        if len(args) > 1 and args[1].startswith("/") and (r := self.home_relative(args[1])) is not None:
            rel_args[1] = {"home": r}
        entry = {"to": machine, "program": self.home_relative(program), "args": rel_args,
                 "queued": datetime.datetime.fromtimestamp(self.clock.now()).isoformat(timespec="seconds")}
        name = f"{self.clock.now_ns()}-{self.pid}.json"
        tmp = os.path.join(box, "." + name)
        self.files.write(tmp, json.dumps(entry))
        self.files.move_atomic(tmp, os.path.join(box, name))
        return f"{datetime.datetime.fromtimestamp(self.clock.now()):%Y-%m-%d %H:%M} | queued for {machine} | {' '.join(args[2:6])}"

    def route_away(self, manifest, program, args):
        """True when the message was queued for another machine (the caller then stops)."""
        there = self.destination(manifest)
        if there is None:
            return False
        self.emit(self.queue(there, program, args))
        return True


def remote_command(entry):
    def word(a):
        if isinstance(a, dict):
            return '"$HOME"/' + shlex.quote(a["home"])
        return shlex.quote(a)
    prog = '"$HOME"/' + shlex.quote(entry["program"])
    return ("cd ~ && CODETEAM_MAIL_FORWARDED=1 PATH=/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:$PATH "
            + prog + " " + " ".join(word(a) for a in entry["args"]))
