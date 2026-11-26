"""The volume's free space for the FLEET caption and the DISK row."""
from ._c import _c
from ._mapping import _mapping
from ._num import _num

# Display thresholds match model's defaults; threshold overrides affect alerts, not these gauges.
DISK_RED_GB = 50


def _free(snap):
    free = _num(_mapping(snap.get("volume")).get("free_gb"))
    return _c(f"{'?' if free is None else f'{free:.0f}GiB'} free", "amber" if free is None else
              "salmon" if free < DISK_RED_GB else "dim")
