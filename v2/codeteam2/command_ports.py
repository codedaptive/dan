"""Resolve the two checkout-local v1 services only for verbs that need them."""
import os
import sys
from functools import partial
from operator import attrgetter
from pathlib import Path

from dan.paths.creator_inbox import creator_inbox
from dan.ports.cli import CommandPorts

from . import program
from .machine import machine


_session = attrgetter('ports.seats.session')


def _zones(team, lanes):
    return program.loop_session().zone_folders(_session(team), lanes)


def _route(tool, manifest, args):
    from dan.program.mail import mail_route
    return mail_route().route_away(manifest, str(tool / "v2" / "bin" / "codeteam2"), args)


def _destination(manifest):
    from dan.program.mail import mail_route
    return mail_route().destination(manifest)


def command_ports():
    v1 = program.loop_session()
    inbox = creator_inbox(Path.home())
    return CommandPorts(machine.files, machine.clock, machine.proc, machine.git, os.environ, inbox,
                        print, partial(print, file=sys.stderr), program.open_team, _session, v1.cmd_await,
                        v1.post, _zones, v1._someone_inside, _route, _destination)
