"""Detached child of worktree-create. Its lifetime bounds the inherited warm lock."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.hooks.worktree.warm import warm

if __name__ == "__main__":
    warm(LocalFiles(), ProcAdapter(), *sys.argv[1:])
