from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def halt_new_team(t, new: bool) -> None:
    """Start a new team halted (new-team.md step 11: check it and run one work order before team/HALTED goes). A rerun
    of init on an existing team writes nothing: unhalting is Bob's, so init only says whether the team is halted."""
    path = t.home / "HALTED"
    if new:
        if not path.exists():
            path.write_text("codeteam init halted this new team; only codeteam2's unhalt removes this file.\n")
        host.say_line(f"halted: {path} (a new team starts halted)")
    elif path.exists():
        host.say_line(f"halted: {path}")
    else:
        host.say_line("not halted: left as it is (unhalting is Bob's)")
