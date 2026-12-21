"""whole_set_refused: a request folder's refusal of a folder or the lane's whole set outside the unit group."""
import os
import sys
from pathlib import Path

from dan.jin.argv import proof_level
from dan.zone.is_repo_root import is_repo_root
from dan.zone.jin_team import jin_team
from dan.zone.run_group import test_group
from dan.zone.storage import is_dir


def whole_set_refused(root: Path, target: str, *, ports, swift_target_ok: bool = False) -> bool:
    """True, after one stderr REFUSED line, when root is a request folder (a `wo` folder in its real path), the run is
    not a landing's (CODETEAM_LANDING is not 1), the group is not unit and target names root itself (is_repo_root) or
    any existing folder, under root or not (a ~ form too); else False, printing nothing. This guard skips files
    and changed Swift targets with swift_target_ok. It directs Jin teams to the folder's proof level and other
    teams to tests by file."""
    if swift_target_ok:
        return False
    if not (os.sep + "wo" + os.sep in str(ports.files.resolve(root)) + os.sep and ports.env.get("CODETEAM_LANDING") != "1"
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
