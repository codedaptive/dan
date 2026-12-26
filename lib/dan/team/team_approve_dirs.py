"""Team.approve_dirs, bound in the class body in team/team.py."""
from __future__ import annotations

import errno
import json
from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.is_director import is_director

if TYPE_CHECKING:
    from dan.ports.files import Files


_FLAGS = ("hasTrustDialogAccepted", "hasClaudeMdExternalIncludesApproved",
          "hasClaudeMdExternalIncludesWarningShown")


def approve_dirs(self, warn=None) -> int:
    """Every session folder trusted, and its .claude links (outside the folder) approved as
    imports, so no session starts on a dialog (codeteam v1 trusts only). A Director's folder is
    only trusted: dan.seat's check decides its include flag. Returns the number of
    session folders; with no sessions nothing is written and 0 is returned. The write needs the
    installer record's yes for Claude Code ([harness] claude_code). Otherwise nothing is
    written, 0 is returned and one line saying why goes to warn. trust = false in the manifest
    leaves out only the trust entries: the import approvals are still written, the number of
    session folders is still returned and one line saying so goes to warn. A missing file is
    created only when its folder exists. When the file cannot be read or written, or it, its
    "projects" or a session folder's entry is not a JSON object, nothing more is written (an
    earlier retry pass may already have written), 0 is returned and one line naming the file and
    the reason goes to warn. warn is stderr when None."""
    sessions = self.sessions()
    dirs = sorted({str(s.cwd) for s in sessions})
    if not dirs:
        return 0
    say = warn or self.ports.log
    manifest = self.data.manifest
    cfg_path = self.settings.claude_json
    try:
        refusal = _refusal(self.settings.install_record)
        if refusal:
            say(f"trust: {refusal}")
            return 0
        trust = manifest.get("trust", True)
        if not trust:
            say("trust: trust = false in the manifest, no hasTrustDialogAccepted entries written")
        return _approve(self.ports.files, cfg_path, dirs, _directors(self, sessions), trust)
    except (OSError, ValueError) as e:
        say(f"trust: {cfg_path}: {e}")
        return 0


def _directors(self, sessions) -> set[str]:
    return {str(s.cwd) for s in sessions if is_director(self.data.assistants.get(s.key, {}))}


def _refusal(record: dict | Exception) -> str | None:
    """Why no trust entries may be written, or None when the installer record exists and says
    yes for Claude Code."""
    if isinstance(record, Exception):
        return _unreadable(record)
    try:
        ran = record.get("exists") is True
        yes = record.get("harness", {}).get("claude_code") is True
    except Exception as e:  # a broken record raises ValueError; anything else must not escape either
        return _unreadable(e)
    if not ran:
        return "no trust entries written: `codeteam install` has not been run"
    if yes:
        return None
    return "the installer record's [harness] claude_code is not yes, so no trust entries were written"


def _unreadable(error):
    return f"installer record not read, no trust entries written: {type(error).__name__}: {error}"


def _approve(files: Files, cfg_path: Path, dirs: list[str], directors: set[str], trust: bool) -> int:
    trusted = _FLAGS[:1] if trust else ()

    def flags(d):
        return trusted if d in directors else trusted + _FLAGS[1:]

    for _ in range(5):
        cfg = _read_config(files, cfg_path)
        projects = _object(cfg.setdefault("projects", {}))
        missing = [d for d in dirs if not all(_object(projects.get(d, {})).get(f) for f in flags(d))]
        if not missing:
            return len(dirs)
        for d in missing:
            projects.setdefault(d, {}).update(dict.fromkeys(flags(d), True))
        files.write_atomic(cfg_path, json.dumps(cfg, indent=2))
    return len(dirs)


def _read_config(files: Files, cfg_path: Path) -> dict:
    """The config as a dict: {} when the file is missing. Raises OSError when it cannot be read,
    and ValueError when it is bad JSON, not UTF-8, or not a JSON object."""
    try:
        return _object(json.loads(files.read_text(cfg_path)))
    except OSError as error:
        if error.errno != errno.ENOENT:
            raise
        return {}


def _object(value) -> dict:
    if not isinstance(value, dict):
        raise ValueError("not a JSON object")
    return value
