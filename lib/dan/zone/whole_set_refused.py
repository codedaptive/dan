import os
import sys
from pathlib import Path

from dan.jin.argv import proof_level
from dan.zone.is_repo_root import is_repo_root
from dan.zone.jin_team import jin_team
from dan.zone.run_group import test_group
from dan.zone.storage import is_dir
from dan.zone.whole_set_in_request import whole_set_in_request


def whole_set_refused(root: Path, target: str, *, ports, swift_target_ok: bool = False) -> bool:
    if swift_target_ok:
        return False
    if not (whole_set_in_request(root, ports=ports) and ports.env.get("CODETEAM_LANDING") != "1"
            and test_group(ports.env) != "unit"
            and (is_repo_root(root, target, ports=ports) or is_dir(os.path.join(root, ports.expand(target)), ports=ports))):
        return False
    if jin_team(ports.env, ports=ports):
        print(f"REFUSED: run ccjin prove --level {proof_level(root, ports.env)} in this folder; "
              "integration runs at landing.", file=sys.stderr)
    else:
        print("REFUSED: a request folder runs integration or validation tests only by file, never a whole folder or the "
              "lane's whole set. Run the changed files' unit tests and the order's own tests by file; integration runs at "
              "landing.", file=sys.stderr)
    return True
