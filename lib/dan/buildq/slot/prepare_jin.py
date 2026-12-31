from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.asks_info import asks_info
from dan.buildq.slot.jin_off import REFUSED, jin_off
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.subcommand import subcommand

NOT_SYNCED = 7


def prepare_jin(ports: SlotPorts, name: str, args: list[str]) -> tuple[int, str] | None:
    name = Path(name).name
    if line := jin_off(ports, name, args):
        return 2, line
    if name != "ccjin":
        return None
    sub = subcommand(name, args)
    if sub not in REFUSED or asks_info(sub, args):
        return None
    sync = ports.ting_sync(ports.clock.new_sid(), ports.env)
    if sync.before_slot(Path(ports.cwd), ports.env):
        return None
    return NOT_SYNCED, f"{SLOT}: ccjin {sub} not started: Ting sync did not complete; no verdict, retry the call"
