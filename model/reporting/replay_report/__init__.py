"""replay-report: turns one role-tuning round's reviewer-replay runs into a report and a blind pack.

Modules: runs (load run folders), scorer (Designer-Model's blind scorer output: defects found, its verdict and
blocking findings outside the answer), score (verdict, findings, blocking, file + line candidates that are never
counted, per-run and per-setup scores), pricing (optional replay-pricing input), render (the report markdown),
blind (the blind pack and its key).
The CLI is model/reporting/report.py.
"""
