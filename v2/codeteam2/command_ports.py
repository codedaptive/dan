"""Resolve the two checkout-local v1 services only for verbs that need them."""
import os
import sys
from functools import partial
from operator import attrgetter
from pathlib import Path

from dan.ports.cli import CommandPorts

from . import program
from .program import v1


_session = attrgetter('ports.seats.session')


def _zones(team, lanes):
    return v1.zone_folders(_session(team), lanes)


def _route(tool, manifest, args):
    from dan.program.mail import mail_route
    return mail_route().route_away(manifest, str(tool / "v2" / "bin" / "codeteam2"), args)


def command_ports():
    inbox = Path.home() / "devlop/team-codeteam/creator-inbox.log"
    return CommandPorts(program.files, program.clock, program.proc, program.git, os.environ, inbox,
                        print, partial(print, file=sys.stderr), program.open_team, _session, v1.cmd_await,
                        v1.post, _zones, v1._someone_inside, _route)
