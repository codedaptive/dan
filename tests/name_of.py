"""Print codeteam's repo name for a path (used by tests/run.sh)."""
import importlib.machinery
import sys
from pathlib import Path

tool = Path(__file__).resolve().parent.parent / "bin" / "codeteam"
module = importlib.machinery.SourceFileLoader("codeteam", str(tool)).load_module()
print(module.repo_name_of(sys.argv[1]))
