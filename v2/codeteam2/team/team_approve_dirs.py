"""Team.approve_dirs, bound in the class body in team/team.py."""
import json
import os
import sys
from pathlib import Path

_FLAGS = ("hasTrustDialogAccepted", "hasClaudeMdExternalIncludesApproved",
          "hasClaudeMdExternalIncludesWarningShown")


def approve_dirs(self, warn=None) -> int:
    """Every session folder trusted, and its .claude links (outside the folder) approved as
    imports, so no session starts on a dialog (codeteam v1 trusts only). Returns the number of
    session folders; with no sessions nothing is written and 0 is returned. A missing file is
    created only when its folder exists. When the file cannot be read or written, or it, its
    "projects" or a session folder's entry is not a JSON object, nothing more is written (an earlier
    retry pass may already have written), 0 is returned and one line naming the file and the
    reason goes to warn (stderr when warn is None)."""
    dirs = sorted({str(s.cwd) for s in self.sessions()})
    if not dirs:
        return 0
    cfg_path = Path(os.environ.get("CODETEAM_CLAUDE_JSON", Path.home() / ".claude.json")).expanduser()
    try:
        return _approve(cfg_path, dirs)
    except (OSError, ValueError) as e:  # ValueError: bad JSON, bytes not UTF-8, or not an object
        (warn or (lambda line: print(line, file=sys.stderr)))(f"trust: {cfg_path}: {e}")
        return 0


def _approve(cfg_path: Path, dirs: list[str]) -> int:
    # Re-read and retry: a running session may rewrite the file between our read and replace.
    for _ in range(5):
        cfg = _read_config(cfg_path)
        projects = _object(cfg.setdefault("projects", {}))
        missing = [d for d in dirs if not all(_object(projects.get(d, {})).get(f) for f in _FLAGS)]
        if not missing:
            return len(dirs)
        for d in missing:
            projects.setdefault(d, {}).update(dict.fromkeys(_FLAGS, True))
        _replace(cfg_path, json.dumps(cfg, indent=2))
    return len(dirs)


def _read_config(cfg_path: Path) -> dict:
    """The config as a dict: {} when the file is missing. Raises OSError when it cannot be read,
    and ValueError when it is bad JSON, not UTF-8, or not a JSON object."""
    try:
        return _object(json.loads(cfg_path.read_text()))
    except FileNotFoundError:
        return {}


def _object(value) -> dict:
    if not isinstance(value, dict):
        raise ValueError("not a JSON object")
    return value


def _replace(cfg_path: Path, text: str) -> None:
    """Writes text to a tmp file beside cfg_path and moves it into place; on an OSError the tmp
    file is removed (as far as possible) and the error raised."""
    tmp = cfg_path.with_name(cfg_path.name + ".codeteam2.tmp")
    try:
        tmp.write_text(text)
        tmp.replace(cfg_path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:  # missing_ok covers only FileNotFoundError; the first error is the one to report
            pass
        raise
