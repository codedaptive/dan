#!/usr/bin/env python3
import sys

from dan.adapters.proc import ProcAdapter
from dan.hooks.snapshot import run
from dan.program.hooks import session

if __name__ == "__main__":
    run(ProcAdapter(), session, sys.argv[1])
