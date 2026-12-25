from pathlib import Path

ENV = {"SECRET_X": "synthetic-value-123"}

SLOT_FIELDS = dict(
    files=None, clock=None, proc=None, launchd=None, git=None, ting_index=None, rules=None,
    root=Path("/r"), home=Path("/h"), cwd=Path("/c"), env=ENV, pid=1, uid=2, python="py",
    ticket_suffix=None, expand=None, report=None,
)
PORTS_FIELDS = dict(SLOT_FIELDS, jin=None, panes=None, cores=3, priority=4, emit=None)
