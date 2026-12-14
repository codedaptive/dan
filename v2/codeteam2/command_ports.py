"""Resolve the two checkout-local v1 services only for verbs that need them."""
import importlib.util
import os
import sys
from functools import partial
from operator import attrgetter
from pathlib import Path

from dan.ports.cli import CommandPorts
from dan.team.constants import CT_HOME

from . import program
from .program import v1


def _load_zone_folders():
    # Loaded by path: zone_folders.py is land's file in bin/land_v55, not a package v2 imports.
    spec = importlib.util.spec_from_file_location("land_v55_zone_folders",
                                                  CT_HOME / "bin" / "land_v55" / "zone_folders.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.zone_folders


_session = attrgetter('ports.seats.session')


def _zones(team, lanes):
    return _load_zone_folders()(v1, _session(team), lanes)


def _route(tool, manifest, args):
    route_spec = importlib.util.spec_from_file_location("codeteam_mail_route", tool / "share" / "codeteam_mail_route.py")
    route = importlib.util.module_from_spec(route_spec)
    route_spec.loader.exec_module(route)
    return route.route_away(manifest, str(tool / "v2" / "bin" / "codeteam2"), args)


def command_ports():
    inbox = Path.home() / "devlop/team-codeteam/creator-inbox.log"
    return CommandPorts(program.files, program.clock, program.proc, program.git, os.environ, inbox,
                        print, partial(print, file=sys.stderr), program.open_team, _session, v1.cmd_await,
                        v1.post, _zones, v1._someone_inside, _route)
