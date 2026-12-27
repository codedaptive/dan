from __future__ import annotations

import sys
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.model.dan_version import dan_version
from dan.paths.fault_log import fault_log_path
from dan.zone.ports import ZoneContext


def job_claim_fault(marker: Path, error: OSError, job: dict | None, *, ports: ZoneContext) -> None:
    try:
        append_fault(ports.files, ports.clock, fault_log_path(ports.home),
                     tool="zone-tool", version=dan_version(),
                     reason=f"fallback-claim: could not create {marker}: {error}; "
                            "the test runs here without a claim marker",
                     folder=(job or {}).get("worktree") or str(ports.cwd), minutes_lost=0, lock_bound=0)
    except OSError:
        print("zone-tool: fallback-claim fault line could not be written", file=sys.stderr)
