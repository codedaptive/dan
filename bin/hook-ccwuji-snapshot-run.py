#!/usr/bin/env python3
import sys

from dan.adapters.proc import ProcAdapter
from dan.hooks.snapshot import run
from dan.program.hooks import session

if __name__ == "__main__":
    binary = sys.argv[1]
    run(ProcAdapter(), session, binary)
