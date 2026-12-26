from pathlib import Path

from dan.buildq.slot.subcommand import subcommand


def is_ccjin_prove(tool: str | None, args: list[str] | None) -> bool:
    return tool is not None and Path(tool).name == "ccjin" and subcommand("ccjin", args or []) == "prove"
