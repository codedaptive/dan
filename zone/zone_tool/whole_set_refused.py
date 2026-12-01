"""whole_set_refused: a request folder's refusal of a folder or the lane's whole set outside the unit group."""
import os
import sys
from pathlib import Path

from zone_tool.is_repo_root import is_repo_root
from zone_tool.run_group import test_group


def whole_set_refused(root: Path, target: str) -> bool:
    """True, after one stderr REFUSED line, when root is a request folder (a `wo` folder in its real path), the run is
    not a landing's (CODETEAM_LANDING is not 1), the group is not unit and target names root itself (is_repo_root) or
    any existing folder, under root or not (a ~ form too); else False, printing nothing. A file target is allowed."""
    # Bob, 2026-12-01 (creator hotfix): a request folder runs integration or validation tests only by file, never a
    # folder or the lane's whole set. A request check runs the changed files' unit tests and the order's own tests;
    # integration runs at landing.
    if not (os.sep + "wo" + os.sep in os.path.realpath(root) + os.sep and os.environ.get("CODETEAM_LANDING") != "1"
            and test_group() != "unit"
            and (is_repo_root(root, target) or os.path.isdir(os.path.join(root, os.path.expanduser(target))))):
        return False
    print("REFUSED: a request folder runs integration or validation tests only by file, never a whole folder or the "
          "lane's whole set. Run the changed files' unit tests and the order's own tests by file; integration runs at "
          "landing.", file=sys.stderr)
    return True
