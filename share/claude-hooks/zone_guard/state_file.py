import os
from pathlib import Path

from zone_guard.config import CT_HOME, LANE, LANE_DIR

# ---------------------------------------------------------------- context and compaction


def state_file():
    if LANE_DIR:
        return LANE_DIR / "ledger" / "ctx-state.json"
    return CT_HOME / "run" / "ctx" / f"{Path(os.path.expanduser(os.environ.get('CODETEAM_MANIFEST', 'x'))).stem}-{LANE}.json"
