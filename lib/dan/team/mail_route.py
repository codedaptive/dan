"""Route mail to teams on other machines through the receiving machine's own codeteam2."""
from __future__ import annotations

import datetime
import json
import os
import re
import shlex
from dataclasses import dataclass
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING

from dan.model.env_name import env_name
from dan.paths.mail_hosts import mail_hosts
from dan.paths.mail_outbox import mail_outbox
from dan.paths.manifest_stem import manifest_stem

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files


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

    def home_relative(self, path):
        p = os.path.normpath(os.path.join(self.cwd, path))
        prefixes = sorted({self.home, self.files.realpath(self.home)}, key=len, reverse=True)
        if (r := _below(prefixes, p)) is not None:
            return r
        return _below(prefixes, os.path.join(self.files.realpath(os.path.dirname(p)), os.path.basename(p)))

    @staticmethod
    def team_of(manifest):
        return manifest_stem(manifest)

    def is_team_manifest(self, manifest, team):
        """True when manifest is the team's own: under ~/devlop/team-<team>/ by its own path or the path its links lead
        to. A file elsewhere that is only named <team>.toml (a test's scratch manifest) is not, so its mail stays here."""
        for p in (manifest, self.files.realpath(os.path.join(self.cwd, manifest))):
            r = self.home_relative(p)
            if r is not None and r.startswith(f"devlop/team-{team}/"):
                return True
        return False

    def this_machine(self, hosts):
        node = self.node.split(".")[0].lower()
        for name, m in hosts.get("machines", {}).items():
            if m.get("local_name", "").lower() == node:
                return name
        return None

    def load_hosts(self):
        try:
            return json.loads(self.files.read_text(mail_hosts(self.home)))
        except (OSError, ValueError):
            return None

    def destination(self, manifest):
        """The machine a message to this manifest's team must go to, or None to deliver here."""
        if self.env.get(env_name("CODETEAM_MAIL_FORWARDED")) == "1":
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

    def queue(self, machine, program, args, *, link=None) -> str:
        home_program = None if program is None or not os.path.isabs(program) else self.home_relative(program)
        if not home_program:
            raise SystemExit(f"mail for {machine} not queued: program {program!r} is not a path under {self.home}")
        box = str(mail_outbox(self.home))
        self.files.ensure_folder(box)
        rel_args = list(args)
        if len(args) > 1 and args[1].startswith("/") and (r := self.home_relative(args[1])) is not None:
            rel_args[1] = {"home": r}
        entry = {"to": machine, "program": home_program, "args": rel_args,
                 "queued": datetime.datetime.fromtimestamp(self.clock.now()).isoformat(timespec="seconds")}
        if link is not None:
            entry["link"] = dict(link)
        name = f"{self.clock.now_ns()}-{self.pid}.json"
        tmp = os.path.join(box, "." + name)
        self.files.write(tmp, json.dumps(entry))
        self.files.move_atomic(tmp, os.path.join(box, name))
        return _queue_line(datetime.datetime.fromtimestamp(self.clock.now()), machine, args)

    def route_away(self, manifest, program, args, *, link=None) -> bool:
        """True when the message was queued for another machine (the caller then stops)."""
        there = self.destination(manifest)
        if there is None:
            return False
        self.emit(self.queue(there, program, args, link=link))
        return True


def _below(prefixes, p):
    for pre in prefixes:
        if p == pre or p.startswith(pre + "/"):
            return p[len(pre):].lstrip("/")
    return None


def _queue_line(queued, machine, args):
    return f"{queued:%Y-%m-%d %H:%M} | queued for {machine} | {' '.join(args[2:6])}"


def queued_for(text) -> str | None:
    match = re.search(r"^[\d-]+ [\d:]+ \| (queued for \S+) \|", text, re.MULTILINE)
    return match.group(1) if match else None


def remote_command(entry) -> str:
    def word(a):
        if isinstance(a, dict):
            return '"$HOME"/' + shlex.quote(a["home"])
        return shlex.quote(a)

    prog = '"$HOME"/' + shlex.quote(entry["program"])
    return (f'cd ~ && {env_name("CODETEAM_MAIL_FORWARDED")}=1 '
            "PATH=/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:$PATH "
            + prog + " " + " ".join(word(a) for a in entry["args"]))
