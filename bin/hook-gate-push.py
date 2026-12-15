import sys

from dan.hooks.gate_push import gate
from dan.program.hooks import session

if __name__ == "__main__":
    timestamp, mode = sys.argv[1], sys.argv[2]
    gate(session(), timestamp, mode)
