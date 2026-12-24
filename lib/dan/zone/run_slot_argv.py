from dan.paths.lane import find_tool
from dan.zone.run_slot_missing import RunSlotMissing


def run_slot_argv(argv, *, ports) -> list[str]:
    """argv as it runs under a build slot: unchanged under a verified held ticket, else through
    `codeteam-slot --always --`. Raises RunSlotMissing when codeteam-slot is not found."""
    if ports.held_ticket is not None and ports.held_ticket(ports.env):
        return list(argv)
    slot, places = find_tool("codeteam-slot", which=ports.which, local_bin=str(ports.home / ".local/bin"))
    if slot is None:
        raise RunSlotMissing(f"zone-tool: codeteam-slot is not on {places[0]} nor in {places[1]} (tool fault); "
                             "nothing was run")
    return [slot, "--always", "--", *argv]
