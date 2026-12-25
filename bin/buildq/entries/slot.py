import os
import sys
from pathlib import Path

from buildq.slot.wiring import LocalSlot, exit_like_tool
from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.client import command
from dan.buildq.slot.served import Served
from dan.model.errors import QueueUnavailable, ToolNotFound


def slot(root: Path, argv: list[str]) -> int:
    name, args = argv[0], argv[1:]
    ports = LocalSlot(root)
    try:
        if name == "--always":
            from dan.buildq.slot.always_exec import always_exec
            tool = always_exec(ports, args)
        else:
            try:
                tool = command(ports, name, args)
            except Served as error:
                exit_like_tool(ports, error.code)
            except (ToolNotFound, QueueUnavailable) as error:
                print(error, file=sys.stderr)
                return 1
    except AlwaysRefused as error:
        print(error, file=sys.stderr)
        return error.code
    os.execve(tool[0], tool, ports.env)
