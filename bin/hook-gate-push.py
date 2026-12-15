import sys

from dan.hooks.gate_push import gate
from dan.program.hooks import session

gate(session(), sys.argv[1], sys.argv[2])
