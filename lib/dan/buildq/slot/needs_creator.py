from dan.buildq.slot.is_ccjin_prove import is_ccjin_prove
from dan.buildq.slot.team_uses_jin import team_uses_jin


def needs_creator(ports, code: int, tool: str | None, args: list[str] | None) -> bool:
    return code == 4 and is_ccjin_prove(tool, args) and team_uses_jin(ports)
