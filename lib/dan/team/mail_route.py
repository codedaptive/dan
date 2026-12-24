"""Route mail to teams on other machines through the receiving machine's own codeteam2."""
from __future__ import annotations

import datetime
import json
import os
import re
import shlex
from dataclasses import dataclass
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from dan.paths.mail_hosts import mail_hosts
from dan.paths.mail_outbox import mail_outbox
from dan.paths.manifest_stem import manifest_stem

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files

HOSTS = str(mail_hosts(""))
OUTBOX = str(mail_outbox(""))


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

    def _home_prefixes(self):
        # On omega /Users/bob is a link to /Users/claude: a path may arrive under either name.
        h = self.home
        return sorted({h, self.files.realpath(h), "/Users/bob"}, key=len, reverse=True)

    def home_relative(self, path):
        p = os.path.normpath(os.path.join(self.cwd, path))
        for pre in self._home_prefixes():
            if p == pre or p.startswith(pre + "/"):
                return p[len(pre):].lstrip("/")
        return None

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

    def _claim(self, source: Path, target: Path) -> None:
        try:
            self.files.move_atomic(source, target)
        except OSError:
            pass

    def load_hosts(self):
        old = Path(self.home) / "devlop/.codeteam-hosts.json"
        new = mail_hosts(self.home)
        try:
            if not self.files.exists(new) and self.files.exists(old):
                self.files.ensure_folder(new.parent)
                self._claim(old, new)
            return json.loads(self.files.read_text(new))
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

    def _move_entries(self, source: Path, target: Path, *, refused: bool = False) -> None:
        names = [name for name in self.files.list_folder(source)
                 if not name.startswith(".") and (refused or name != "refused")]
        if refused and names:
            self.files.ensure_folder(target)
        for name in names:
            self._claim(source / name, target / name)

    def adopt_old_outbox(self) -> str:
        old = Path(self.home) / "devlop/.codeteam-mail-outbox"
        new = mail_outbox(self.home)
        if not self.files.is_dir(old):
            return str(new)
        self.files.ensure_folder(new)
        self._move_entries(old, new)
        refused = old / "refused"
        if self.files.is_dir(refused):
            self._move_entries(refused, new / "refused", refused=True)
            if self.files.list_folder(refused):
                return str(new)
        if self.files.list_folder(old) in ([], ["refused"]):
            self.files.remove_tree(old)
        return str(new)

    def queue(self, machine, program, args, *, link=None) -> str:
        home_program = None if program is None or not os.path.isabs(program) else self.home_relative(program)
        if not home_program:
            raise SystemExit(f"mail for {machine} not queued: program {program!r} is not a path under {self.home}")
        box = self.adopt_old_outbox()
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
    return ('cd ~ && CODETEAM_MAIL_FORWARDED=1 '
            "PATH=/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:$PATH "
            + prog + " " + " ".join(word(a) for a in entry["args"]))
