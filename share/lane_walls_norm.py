"""lane_walls_norm: lane_walls' _norm, a zone or document name reduced to its upper-case letters and digits.

lane_walls loads this file by path and binds _norm on itself; Walls reads it as host._norm, never by import.
"""
import re


def _norm(name):
    return re.sub(r"[^A-Z0-9]", "", name.upper())
