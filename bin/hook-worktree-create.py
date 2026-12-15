#!/opt/homebrew/bin/python3
import json
import sys

from dan.hooks.worktree.create import create
from dan.program.hooks import session

if __name__ == "__main__":
    result = create(session(worktree=True), json.load(sys.stdin))
    if result is not None:
        print(result)
