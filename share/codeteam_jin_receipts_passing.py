"""jin_receipts_passing: G1's rule for which ccjin receipts a request may carry across its walls (SPEC v5.5 §18 step 3,
"Check receipts")."""
import json
import subprocess
from pathlib import Path

from codeteam_find_tool import find_tool
from dan.jin.crossing import passing


def jin_receipts_passing(tree: str | Path, files: list[str]) -> set[str]:
    return passing(tree, files, status=_status, exists=Path.exists, read_text=Path.read_text,
                   matches=_matches, head_blobs=_head_blobs)


def _matches(parent, pattern):
    return [path for path in parent.glob(pattern) if path.is_file()]


def _head_blobs(tree, prefix):
    listing = subprocess.run(["git", "ls-tree", "HEAD", prefix], cwd=tree, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True).stdout
    return (path for meta, _, path in (line.partition("\t") for line in listing.splitlines())
            if meta.split()[1:2] == ["blob"])


def _status(tree):
    ccjin, _ = find_tool("ccjin")
    if ccjin is None:
        return {}
    try:
        status = json.loads(subprocess.run([ccjin, "status", "--json"], cwd=tree, stdin=subprocess.DEVNULL,
                                           capture_output=True, text=True).stdout)
    except ValueError:
        return {}
    return status
