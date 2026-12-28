"""Bind routing to the sending machine."""
import os
import platform

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.team.constants import TEAMS
from dan.team.mail_route import MailRoute


def mail_route():
    return MailRoute(LocalFiles(), SystemClock(), os.path.expanduser("~"), os.getcwd(), platform.node(),
                     os.getpid(), os.environ, print, str(TEAMS))
