"""Refresh a request's sparse paths before a check or a queue submission."""
import errno
import hashlib
import json
import sys
from contextlib import ExitStack
from pathlib import Path

from dan.failures.bounded_lock import bounded_lock
from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.manifest.reader import team_history
from dan.model.errors import GitError, ProcessError
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.zone.commit_own_base import commit_own_base
from dan.zone.storage import write_in_place


def widen_state(folder, *, ports):
    """Return the record path and current inputs, or None for an ordinary checkout.

    An unreadable input invalidates the record without preventing a best-effort widen.
    Partner commits belong to their own zones and never count as this request's edits.
    """
    folder = Path(folder)
    if len(folder.parents) < 3:
        return None
    land = folder.parents[2] / "land" / "wo" / f"{folder.name}.json"
    try:
        text = ports.files.read_text(folder / ".git")
    except (OSError, ValueError):
        return None
    if not text.startswith("gitdir:") or not ports.files.exists(land):
        return None
    record = folder / text.removeprefix("gitdir:").strip() / "codeteam-widen.json"
    try:
        info = json.loads(ports.files.read_text(land))
        boundary = (info.get("zone_boundary") or info.get("base")) if isinstance(info, dict) else None
        if not isinstance(boundary, str):
            return record, None
        parents = info.get("merge_parents")
        partners = parents[1:] if isinstance(parents, list) and all(isinstance(p, str) for p in parents) else []
        repo = str(folder)
        base = commit_own_base(folder, info, boundary, ports.wuji_git)
        own = set(ports.wuji_git.touched_paths(repo, exclude=(base, *partners)))
        own.update(ports.wuji_git.changed_paths(repo))
        own.update(ports.wuji_git.files(repo, untracked=True))
        commit = ports.wuji_git.resolve(repo)
    except (OSError, ValueError, GitError):
        return record, None
    if not commit:
        return record, None
    manifest = ports.env.get(env_name("CODETEAM_MANIFEST"))
    digest = None
    if manifest:
        try:
            digest = hashlib.sha256(ports.files.read_bytes(ports.expand(manifest))).hexdigest()
        except OSError:
            pass
    return record, {"own_files": sorted(own - {""}), "manifest": digest, "commit": commit}


def widen_needed(state, *, ports):
    if state is None:
        return False
    record, now = state
    try:
        return now is None or json.loads(ports.files.read_text(record)) != now
    except (OSError, ValueError):
        return True


def _paths_missing(root, command, environ, *, ports):
    if not widen_needed(widen_state(root, ports=ports), ports=ports):
        return False
    try:
        return ports.proc.run([*command, "--check"], capture="both", stdin=None, env=dict(environ)).returncode != 0
    except ProcessError:
        return True


def _not_widened(error):
    print(f"zone-tool: request folder not widened: {error}", file=sys.stderr)


def _widen(root, command, environ, *, ports, write_record=True):
    state = widen_state(root, ports=ports)
    try:
        result = ports.proc.run(command, capture="stdout", stdin=None, env=dict(environ))
    except ProcessError as error:
        _not_widened(error)
        return
    if result.stdout:
        print(result.text(), end="")
    if result.returncode:
        print(f"zone-tool: request folder not widened: exit {result.returncode} (the widen's stderr is above)",
              file=sys.stderr)
    elif write_record and state is not None and state[1] is not None:
        try:
            write_in_place(state[0], json.dumps(state[1]), ports=ports)
        except OSError as error:
            print(f"zone-tool: widen record not written: {error}", file=sys.stderr)


def widen_request(root, environ, *, ports):
    if not environ.get(env_name("CODETEAM_MANIFEST")) or environ.get(env_name("CODETEAM_LANDING")) == "1":
        return
    if env_name("CODETEAM_BUILDQ_TICKET") in environ and ports.held_ticket is not None and ports.held_ticket(environ):
        return
    manifest = ports.expand(environ[env_name("CODETEAM_MANIFEST")])
    try:
        team = ports.files.read_manifest(manifest)
    except (OSError, ValueError):
        return
    team_history(team, manifest)
    if not ports.files.exists(root / ".git"):
        return
    command = [str(ports.root / "bin/codeteam-land"), manifest, "folder-widen", root.name, "--tree", str(root)]
    state = widen_state(root, ports=ports)
    if state is None:
        _widen(root, command, environ, ports=ports)
        return
    lock = state[0].with_name(state[0].name + ".lock")
    locked_out = False
    with ExitStack() as held:
        try:
            held.enter_context(bounded_lock(ports.files, ports.clock, lock, log=fault_log_path(ports.home),
                                            bound=lock_wait_deadline(team)))
        except OSError as error:
            locked_out = error.errno == errno.ETIMEDOUT
            if locked_out:
                print(f"zone-tool: widen lock held past its deadline; widen record not written: {error}",
                      file=sys.stderr)
            else:
                _not_widened(error)
        if _paths_missing(root, command, environ, ports=ports):
            _widen(root, command, environ, ports=ports, write_record=not locked_out)
