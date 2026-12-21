from typing import Mapping, Optional

from dan.buildq.slot.real_tool import real_tool
from dan.model.errors import ToolNotFound


def ccjin_binary(ports, env: Optional[Mapping[str, str]] = None) -> Optional[str]:
    try:
        return real_tool(ports, "ccjin", env)
    except ToolNotFound:
        return None
