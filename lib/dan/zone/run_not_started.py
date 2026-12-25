import sys

from dan.zone.run_slot_missing import RunSlotMissing


def run_not_started(error):
    line = (str(error) if isinstance(error, RunSlotMissing) else
            f"zone-tool: the fallback run could not start ({error}); it did not run")
    print(line, file=sys.stderr, flush=True)
    return line
