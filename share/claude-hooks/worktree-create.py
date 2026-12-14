#!/opt/homebrew/bin/python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))
import json
from dan.hooks.worktree.create import create
from dan.program.hooks import session

if __name__ == "__main__":
    result = create(session(worktree=True), json.load(sys.stdin))
    if result is not None:
        print(result)
