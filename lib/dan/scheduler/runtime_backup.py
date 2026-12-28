import json
import math
import sys
from hashlib import sha1

from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.failures.read_faults import read_faults
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.text_without_credentials import text_without_credentials
from dan.model.worktree_team import worktree_team
from dan.paths.fault_log import fault_log_path
from dan.team.constants import CT_HOME
from dan.team.fault_log_tool import FAULT_LOG_TOOL
from dan.timefmt.stamp import Stamp, stamp

from .orc_send import orc_send


def _target(self, meta) -> str:
    resolve = getattr(self.team, "backup_remote", None)
    remote, reason = resolve() if resolve is not None else ("", "")
    if remote:
        meta.pop("warning", None)
        return remote
    detail = f" ({text_without_credentials(reason)})" if reason else ""
    warning = f"mirror: no backup target{detail}; nothing pushed"
    if meta.get("warning") != warning:
        self.log(warning)
        meta["warning"] = warning
    return ""


def _due(files, record, meta, now, budget) -> bool:
    if "at" in meta:
        meta.setdefault("started", meta.pop("at"))
    try:
        result = json.loads(files.read_text(record))
    except (OSError, ValueError):
        result = None
    if isinstance(result, dict) and "succeeded" in result:
        meta["succeeded"] = result["succeeded"]
    if now - (meta.get("started") or 0) < budget:
        return False
    meta["started"] = now
    return True


def _launch(self, repo, remote, branches, manifest, record, budget) -> None:
    folder = self.team.dir
    key = sha1(f"{repo}\0{remote}".encode()).hexdigest()[:12]
    path = folder / f"mirror-{key}.lock"
    token = self.files.lock(path, timeout=0)
    if token is None:
        try:
            holder = self.files.read_text(path).strip() or "unknown"
        except (OSError, UnicodeError):
            holder = "unknown"
        self.log(f"mirror: a run (pid {holder}) still holds {path.name}; skipping this hour")
        return
    try:
        then = ", then sweep-branches" if manifest else ""
        logf = folder / "backup.log"
        self.files.append(logf, f"{stamp(self.clock.now(), Stamp.LOG)} push {len(branches)} branch(es){then}\n")
        inherited = self.ports.child_env()
        env = {**inherited, "CT_PYTHONPATH": inherited.get("PYTHONPATH", ""), "CT_REPO": str(repo), "CT_REMOTE": remote,
               "CT_V1": str(CT_HOME / "bin" / "codeteam"),
               "CT_MANIFEST": str(manifest) if manifest else "",
               "CT_CHILD_S": str(float((getattr(self.team, "mirror_child_min", None) or 20) * 60)),
               "CT_BUDGET_S": str(float(budget)), "CT_RECORD": str(record),
               "CT_FOLDER": str(folder), "PYTHONPATH": str(CT_HOME / "lib")}
        refs = [f"refs/heads/{b}:refs/backup/{b}" for b in branches]
        pid = self.ports.proc.spawn_detached(
            [sys.executable, "-m", self.ports.mirror_script, *refs], env=env, log=str(logf),
            pass_fds=(self.files.lock_descriptor(token),),
        )
        self.files.write_locked(token, f"{pid}\n")
    finally:
        self.files.unlock(token)
    if remote:
        self.log(f"mirror: pushing {len(branches)} branch(es) to {text_without_credentials(remote)}{then}, "
                 "in the background (team/v2/backup.log)")


def _save_push(self) -> bool:
    return bool(getattr(self.team, "save_push", False))


def _mirror_off(self, st: dict) -> None:
    line = "mirror: off, save-push is live; no hourly backup"
    note = st.setdefault("_save_push", {})
    if note.get("warning") != line:
        self.log(line)
        note["warning"] = line


def _mirror_overrun(self, meta: dict, now: float) -> None:
    home = self.ports.child_env().get("HOME")
    if not home:
        return
    log = fault_log_path(home)
    seen = meta.get("fault_seen")
    second = float(math.floor(now))
    mark = second if seen is None else float(math.floor(seen))
    records = read_faults(self.files, log, mark, math.nextafter(now, math.inf))
    at_mark = [record for record in records if record.time == mark]
    already = meta.get("fault_seen_count", len(at_mark))
    fresh = at_mark[already:] + [record for record in records if record.time > mark]
    meta["fault_seen"] = second
    meta["fault_seen_count"] = sum(record.time == second for record in records)
    reason = "mirror-overrun"
    if seen is not None and any(record.reason == reason for record in fresh):
        raise_repeated_fault(
            self.files, self.clock, log, reason, seat_name(self.team.data.manifest, "orchestrator"),
            orc_send(self), tool=FAULT_LOG_TOOL, team=worktree_team(str(self.team.dir)),
        )


def backup(self, st: dict, now: float) -> None:
    every = getattr(self.team, "mirror_min", 0)
    t = getattr(self.team, "mirror", None)
    try:
        manifest = getattr(self.team, "manifest", None)
        if not t or not (manifest or every):
            return
        if _save_push(self):
            _mirror_off(self, st)
            return
        meta = st.setdefault("_backup", {})
        _mirror_overrun(self, meta, now)
        record = self.team.dir / "mirror-success.json"
        budget = (every or 60) * 60
        if not _due(self.files, record, meta, now, budget):
            return
        remote = _target(self, meta) if every else ""
        branches = self.backup_branches() if remote else []
        if branches or manifest:
            _launch(self, t.repo, remote, branches, manifest, record, budget)
    except Exception as e:
        self.log(f"backup skipped: {type(e).__name__}: {text_without_credentials(str(e))}")
