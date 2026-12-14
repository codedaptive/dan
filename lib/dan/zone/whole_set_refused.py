"""whole_set_refused: a request folder's refusal of a folder or the lane's whole set outside the unit group."""
import os
import sys
from pathlib import Path

from dan.zone.is_repo_root import is_repo_root
from dan.zone.run_group import test_group
from dan.zone.storage import is_dir


def whole_set_refused(root: Path, target: str, *, ports) -> bool:
    """True, after one stderr REFUSED line, when root is a request folder (a `wo` folder in its real path), the run is
    not a landing's (CODETEAM_LANDING is not 1), the group is not unit and target names root itself (is_repo_root) or
    any existing folder, under root or not (a ~ form too); else False, printing nothing. A file target is allowed."""
    # Bob, 2026-12-01 (creator hotfix): a request folder runs integration or validation tests only by file, never a
    # folder or the lane's whole set. A request check runs the changed files' unit tests and the order's own tests;
    # integration runs at landing.
    if not (os.sep + "wo" + os.sep in str(ports.files.resolve(root)) + os.sep and ports.env.get("CODETEAM_LANDING") != "1"
            and test_group(ports.env) != "unit"
            and (is_repo_root(root, target, ports=ports) or is_dir(os.path.join(root, ports.expand(target)), ports=ports))):
        return False
    print("REFUSED: a request folder runs integration or validation tests only by file, never a whole folder or the "
          "lane's whole set. Run the changed files' unit tests and the order's own tests by file; integration runs at "
          "landing.", file=sys.stderr)
    return True
