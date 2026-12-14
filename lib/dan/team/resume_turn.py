"""Claim and release one machine-wide turn for agent-check resumes."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from dan.policy.resume_turn_holder import resume_turn_holder
from dan.policy.resume_turn_open import resume_turn_open

if TYPE_CHECKING:
    from dan.ports.files import Files


def read_resume_turn(files, path) -> dict:
    """The record at `path`; {} when it is missing, unreadable or not an object."""
    try:
        record = json.loads(files.read_text(path))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def update_resume_turn(files: Files, path: Path, change: Callable[[dict], dict | None]) -> dict | None:
    """Lock the sibling lock file across read and publication. None leaves the record untouched."""
    files.ensure_folder(path.parent)
    token = files.lock(path.with_name(path.name + ".lock"), mode=0o666)
    try:
        new = change(read_resume_turn(files, path))
        if new is not None:
            files.write_atomic(path, json.dumps(new), mode=0o600)
        return new
    finally:
        files.unlock(token)


def take_resume_turn(files, turn, team, seat: str, starting_at: float, now: float) -> bool:
    """True, with the turn recorded for this holder at `now`, when resume_turn_open says the turn is open to it.
    False, writing nothing, while another holder has it."""
    holder = resume_turn_holder(team, seat, starting_at)
    return update_resume_turn(files, turn, lambda record: {**holder, "at": now} if resume_turn_open(record, holder, now)
                              else None) is not None


def end_resume_turn(files, turn, team, seat: str, starting_at: float) -> None:
    """Clear the turn when this holder (resume_turn_holder) has it; another holder's turn is left as it is."""
    holder = resume_turn_holder(team, seat, starting_at)
    update_resume_turn(files, turn, lambda record: {} if all(record.get(k) == v for k, v in holder.items()) else None)


def waits_resume_turn(files, turn, team, seat: str, rec: dict, now: float) -> bool:
    """True when the seat is marked waiting for its current start (agents_waiting) and another holder still has the
    turn. It reads only the small turn record, with no lock: atomic publication in update_resume_turn keeps the file whole."""
    starting_at = rec.get("starting_at")
    if not starting_at or rec.get("agents_waiting") != starting_at:
        return False
    return not resume_turn_open(read_resume_turn(files, turn), resume_turn_holder(team, seat, starting_at), now)
