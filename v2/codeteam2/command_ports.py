"""Resolve the two checkout-local v1 services only for verbs that need them."""
import os
import sys
from collections.abc import Callable
from functools import partial
from operator import attrgetter
from pathlib import Path

from dan.manifest import reader
from dan.ports.cli import CommandPorts
from dan.program.verb_access import verb_access

from . import program
from .machine import machine
from .machine_toml import machine_toml


_session = attrgetter('ports.seats.session')


def _zones(team, lanes):
    return program.loop_session().zone_folders(_session(team), lanes)


def _route(tool, manifest, args):
    from dan.program.mail import mail_route
    return mail_route().route_away(manifest, str(tool / "v2" / "bin" / "codeteam2"), args)


def _memory_check(manifest: Callable[[], str], scope: str, kind: str, action: str,
                  *, target: str | None = None, agent: str | None = None) -> str | None:
    path = Path(manifest()).expanduser()
    return verb_access(reader.loads(machine.files.read_text(path)), os.environ, scope, kind, action,
                       machine_toml=machine_toml(), manifest_path=path,
                       files=machine.files, target=target, agent=agent)


def command_ports(manifest: Callable[[], str]) -> CommandPorts:
    v1 = program.loop_session()
    inbox = Path.home() / "devlop/team-codeteam/creator-inbox.log"
    return CommandPorts(machine.files, machine.clock, machine.proc, machine.git, os.environ, inbox,
                        print, partial(print, file=sys.stderr), program.open_team, _session, v1.cmd_await,
                        v1.post, _zones, v1._someone_inside, _route, memory_check=partial(_memory_check, manifest))
