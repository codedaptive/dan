from __future__ import annotations

import hashlib
import unicodedata
from itertools import accumulate
from pathlib import Path

from dan.landing.folders.changes import uncommitted
from dan.landing.shared.commands import git, out
from dan.landing.validation.changes import changed_since
from dan.model.errors import GitError, ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file

from .loops import restart_repo_loops
from .queue import request_buildq_restart
from .restarts import buildq_restart_files, own_checkout, restart_targets
from .services import promote_note, refresh_team_lanes, request_runner_restarts


def lfs_pointer_kept(ports: LandingPorts, repo: Path, base: str, line: str) -> str | None:
    """The LFS pointer text committed at repo's git HEAD for the path of one uncommitted() line, when that line is only
    a kept LFS file: an unstaged modification (" M") of one tracked path whose git check-attr filter is lfs, whose
    working file is either smudged (the size and sha256 that pointer names) or the pointer itself (its exact bytes, as
    a checkout that writes blobs without smudging leaves it), and whose blob at base is HEAD's, so the content is still
    current once the checkout is on base. None for any other line, and when anything cannot be read, so the line
    counts as changed."""
    path = line[3:]
    if line[:2] != " M":
        return None
    try:
        if git(ports, repo, "check-attr", "-z", "filter", "--", path, check=False).stdout.split("\0")[2:3] != ["lfs"]:
            return None
        head = git(ports, repo, "rev-parse", "-q", "--verify", f"HEAD:{path}", check=False).stdout.strip()
        if not head or git(ports, repo, "rev-parse", "-q", "--verify", f"{base}:{path}", check=False).stdout.strip() != head:
            return None
        pointer = git(ports, repo, "cat-file", "blob", head, check=False).stdout
        fields = dict(row.partition(" ")[::2] for row in pointer.splitlines())
        file = repo / path
        # The size first: each compare is decided without reading the file when the size differs, and media files
        # can be large.
        size, blob = ports.files.info(file).size, pointer.encode()
        if size == len(blob) and ports.files.read_bytes(file) == blob:
            return pointer
        if size != int(fields.get("size", "-1")):
            return None
        sha = hashlib.sha256()
        for offset in range(0, size, 256 * 1024):
            sha.update(ports.files.read_bytes(file, offset=offset, limit=256 * 1024))
        digest = sha.hexdigest()
    except (OSError, ValueError):
        return None
    return pointer if fields.get("oid") == f"sha256:{digest}" else None


def tracked_changes(ports: LandingPorts, wt: str, revision: str, target: str) -> set[str]:
    """The tracked paths of wt whose index or working file differs from revision, other than the LFS files kept for
    target (lfs_pointer_kept)."""
    history = ports.git_history
    staged = set(history.changed_paths(wt, revision, staged=True))
    unstaged = set(history.changed_paths(wt, revision)) - staged
    if not unstaged:
        return staged
    status = history.status(wt, untracked="no")
    return staged | {
        path for path in unstaged
        if status.get(path) != " M" or lfs_pointer_kept(ports, Path(wt), target, f" M {path}") is None
    }


def move_live_checkout(ports: LandingPorts, team: Team, old: str | None, tip: str,
                       attached: tuple[str, str] | None = None) -> None:
    """At a publish, put team.repo's live checkout on the published base, so it shows the published code: `git checkout
    --detach <base>` (SPEC v5.5 §9 step 8). Once it has moved, the restarts the publish's diff
    from old to tip owes (_owed_restarts) follow: if the checkout holds v2/bin/codeteam2 and the diff touches loop
    code, restart_repo_loops restarts the codeteam2 loops running from it; a checkout holding bin/codeteam-land has every
    landing, recheck and validation runner whose program it is asked to restart (request_runner_restarts; each restarts
    itself between jobs) when the diff touches the landing tool, and only the runners whose manifest is a
    teams/<team>.toml of the checkout the diff changed when it does not; and codeteam's own checkout (own_checkout) has
    the build queue's restart requested (request_buildq_restart) when it touches build-queue code, with the changed
    build-queue files. Each is owed when old is None (a first publish, nothing to diff) or the diff, or a program file
    restart_targets reads, cannot be read (it cannot tell). A checkout with uncommitted changes (its git status) other than unstaged LFS files that are smudged or
    hold the committed pointer itself (lfs_pointer_kept), which move with it and keep their content, stays where it is
    and restarts and requests nothing: one NOTE names each other changed path and what to do, with the loop, runner and
    build-queue restarts it owes once moved. The base has already moved: a git status that fails (die's SystemExit,
    whose reason die has written to stderr) or a failed move, or a kept file's
    content not written back (OSError), is a NOTE and restarts nothing, and a restart or restart request that fails with
    OSError is a NOTE; none is raised past the publish.

    attached is the (base ref, commit) of a checkout that was clean on base just before this publish moved base, so
    its index and files are still that commit's while its HEAD names tip. It follows by _follow_attached_error
    instead: nothing is reset or written back, and anything else is a NOTE that restarts and requests nothing."""
    base = team.m.get("base", "main")
    if not attached:
        note = _detached_move_note(ports, team, base, old, tip)
    elif error := _follow_attached_error(ports, team, base, old, attached, tip):
        owed = _owed_wording(*_owed_restarts(ports, team, old, tip))
        note = (f"live checkout {team.repo} not confirmed on {base} at {tip[:10]}: {error}. Nothing was reset or "
                f"discarded; it was clean at {attached[1][:10]} before the publish. Preserve any work and move aside "
                f"what is in the way. If HEAD is still on {base} with index and files at that commit, first run git "
                f"checkout --detach --no-overwrite-ignore {attached[1]} there. Then run git checkout --detach "
                f"--no-overwrite-ignore {tip}{owed}")
    else:
        note = ""
    if note:
        promote_note(ports, team, note)
        return
    loops, buildq, runners = _owed_restarts(ports, team, old, tip)
    if loops:
        try:
            restart_repo_loops(ports, team, tip)
        except OSError as ex:
            promote_note(ports, team, f"codeteam2 loops not restarted at {tip[:10]}: {ex!r}; restart them by hand")
    if runners is None or runners:
        try:
            request_runner_restarts(ports, team, tip, runners)
        except OSError as ex:
            promote_note(ports, team, f"landing runners not restarted at {tip[:10]}: {ex!r}; restart them by hand")
    if buildq is not None:
        try:
            request_buildq_restart(ports, ports.buildq_dir(), tip, buildq)
        except OSError as ex:
            promote_note(ports, team, f"build queue restart not requested at {tip[:10]}: {ex!r}; restart it by hand")


def _detached_move_note(ports: LandingPorts, team: Team, base: str, old: str | None, tip: str) -> str:
    """Move a checkout whose git status is clean but for kept LFS files onto base; else the NOTE saying why not."""
    stayed = f"live checkout {team.repo} not moved to {base} at {tip[:10]}"
    try:
        dirty = uncommitted(ports, {"tree": str(team.repo), "paths": ["."]}, except_records=True)
    except (SystemExit, OSError, ProcessError) as ex:
        return f"{stayed}: its git status failed: {ex!r}"
    kept = {line: pointer for line in dirty.splitlines() if (pointer := lfs_pointer_kept(ports, team.repo, base, line))}
    paths = [path for line in dirty.splitlines() if line not in kept for path in line[3:].split(" -> ")]
    if paths:
        owed = _owed_wording(*_owed_restarts(ports, team, old, tip))
        return (f"{stayed}: commit or restore its uncommitted changes, then run git checkout --detach {base} "
                f"there{owed}. Changed: {' '.join(paths)}")
    try:
        error = _move_live_checkout_error(ports, team, base,
                                          {team.repo / line[3:]: pointer for line, pointer in kept.items()})
    except OSError as ex:
        return (f"live checkout {team.repo} at {tip[:10]}: an LFS file's content was not written back after the move: "
                f"{ex!r}; run git lfs checkout there")
    return f"{stayed}: {error}" if error else ""


def _attached_state_error(ports: LandingPorts, team: Team, base: str, expected: str | None,
                          attached: tuple[str, str]) -> str:
    """Why attached, the (base ref, commit) from before the publish, is not what this publish moved, or git diff cannot
    see every edit in the checkout; "" when neither."""
    ref, old = attached
    if ref != f"refs/heads/{base}" or expected not in (None, old):
        return "the publish did not move the base it was clean on"
    listed = git(ports, team.repo, "ls-files", "-v", "-z", check=False)
    if listed.returncode:
        return f"git ls-files failed: {listed.stderr.strip()}"
    if hidden := [row[2:] for row in listed.stdout.split("\0") if row[:1] == "S" or row[:1].islower()]:
        return f"git diff cannot see edits to {' '.join(hidden)}"
    return ""


def _folded(path: str) -> str:
    """path as a file system that ignores case and Unicode normalization compares it."""
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", path).casefold())


def _collision_error(ports: LandingPorts, team: Team, old: str, tip: str) -> str:
    """Why a path tip adds to old cannot be written: an untracked file, ignored ones included, is at it, at one of its
    folders or under it; "" when none is. Paths compare _folded."""
    added = {_folded(item.path) for item in ports.git_history.changes(str(team.repo), old, tip) if item.status == "A"}
    if not added:
        return ""
    others = git(ports, team.repo, "ls-files", "--others", "-z", check=False)
    if others.returncode:
        return f"git ls-files failed: {others.stderr.strip()}"
    folders = {folder for path in added for folder in list(accumulate(path.split("/"), "{}/{}".format))[:-1]}
    blocking = []
    for name in filter(None, others.stdout.split("\0")):
        parts = list(accumulate(_folded(name.rstrip("/")).split("/"), "{}/{}".format))
        if parts[-1] in folders or not added.isdisjoint(parts):
            blocking.append(name)
    return f"untracked or ignored files are in the way of what it adds: {' '.join(blocking)}" if blocking else ""


def _follow_attached_error(ports: LandingPorts, team: Team, base: str, expected: str | None,
                           attached: tuple[str, str], tip: str) -> str:
    """Move a checkout that was clean on base, before base moved to tip, to a detached tip; "" when its HEAD, base,
    index and tracked files then match tip, else the reason. git checks out the old commit, where the index and files
    already are, which detaches HEAD from base without writing them, then checks out tip. With --no-overwrite-ignore
    git refuses rather than overwrite an ignored file, also one that appears after _collision_error looked."""
    history, repo, (ref, old) = ports.git_history, str(team.repo), attached
    try:
        if reason := (_attached_state_error(ports, team, base, expected, attached)
                      or _collision_error(ports, team, old, tip)):
            return reason
        for commit, head in ((old, (ref, tip)), (tip, (None, old))):
            if (history.symbolic_ref(repo), history.resolve(repo), history.resolve(repo, ref)) != (*head, tip):
                return f"its HEAD or {base} is not where this publish left it"
            if changed := tracked_changes(ports, repo, old, commit):
                return f"it changed since it was clean, at {' '.join(sorted(changed))}"
            moved = git(ports, team.repo, "checkout", "-q", "--detach", "--no-overwrite-ignore", commit, check=False)
            if moved.returncode:
                return (f"git checkout of {commit[:10]} failed, leaving HEAD at {history.resolve(repo)[:10]} and "
                        f"{base} at {history.resolve(repo, ref)[:10]}: {moved.stderr.strip()}")
        if (history.symbolic_ref(repo), history.resolve(repo), history.resolve(repo, ref)) != (None, tip, tip):
            return f"its HEAD or {base} is not at that commit after the checkout"
        if changed := tracked_changes(ports, repo, tip, tip):
            return f"after the checkout it still differs at {' '.join(sorted(changed))}"
    except (GitError, ProcessError, OSError, ValueError) as ex:
        return str(ex)
    return ""


def _move_live_checkout_error(ports: LandingPorts, team: Team, base: str, kept: dict[Path, str]) -> str:
    """Move the checkout to base, restoring the index and working tree to HEAD if checkout fails.
    Write the kept LFS files back before returning an error or an empty string on success."""
    saved = {}
    try:
        for file, pointer in kept.items():
            saved[file] = ports.files.read_bytes(file)
            ports.files.write_text(file, pointer)
        moved = git(ports, team.repo, "checkout", "-q", "--detach", base, check=False)
        if not moved.returncode:
            return ""
        error = moved.stderr.strip() or f"git checkout exited {moved.returncode}"
        restored = git(ports, team.repo, "read-tree", "-q", "--reset", "-u", "HEAD", check=False)
        if restored.returncode:
            return f"{error}; restoring the index failed: {restored.stderr.strip()}"
        return error
    except (OSError, ProcessError) as ex:
        return str(ex)
    finally:
        for file, content in saved.items():
            ports.files.write(file, content)


def _owed_restarts(ports: LandingPorts, team: Team, old: str | None, tip: str) -> tuple[bool, list[str] | None, set[Path] | None]:
    """What the publish from old to tip owes, from one diff (changed_since; a rename counts where it was): whether
    restart_repo_loops should restart the codeteam2 loops running from the checkout (the checkout holds v2/bin/codeteam2
    and restart_targets reports that the diff touches loop code), the changed build-queue files (buildq_restart_files)
    when the build queue's restart
    is owed (own_checkout and restart_targets' buildq), else None, and which landing runners are asked to restart:
    None for every one (the checkout holds bin/codeteam-land and restart_targets' runners), else the resolved paths
    of the checkout's teams/<team>.toml files the diff changed, whose runners are asked (empty when it does not hold
    bin/codeteam-land). When old is None or the diff, or a program file restart_targets reads, cannot be read, all
    three are owed, since it cannot tell, with the files it knows."""
    loops_gate = is_file(team.repo / "v2" / "bin" / "codeteam2", ports=ports)
    runners_gate = is_file(team.repo / "bin" / "codeteam-land", ports=ports)
    own = own_checkout(ports, team)
    if not (loops_gate or runners_gate or own):
        return False, None, set()
    files, runs, targets = None, set(), None
    try:
        files = None if old is None else changed_since(ports, team, old, tip)
        runs = ports.program_modules(team.repo, "bin/codeteam-buildq") if own else set()
        targets = None if files is None else restart_targets(ports, files, team.repo)
    # restart_targets and program_modules read the repo's programs: one they cannot read (OSError) or decode
    # (ValueError) leaves it unable to tell, as a failed diff does, so every restart is owed rather than raised.
    except (OSError, ValueError):
        pass
    loops = loops_gate and (targets is None or targets["loops"])
    runners: set[Path] | None = set()
    if runners_gate:
        runners = None if targets is None or targets["runners"] else {
            ports.files.resolve(team.repo / path) for path in files
            if path.startswith("teams/") and path.count("/") == 1 and path.endswith(".toml")}
    if not own or (targets is not None and not targets["buildq"]):
        return loops, None, runners
    return loops, buildq_restart_files(files or [], runs), runners


def _owed_wording(loops: bool, buildq: list[str] | None, runners: set[Path] | None) -> str:
    """The dirty-checkout NOTE's tail naming the restarts owed once it has moved (the landing runners when every one,
    or some, is owed); "" when none is."""
    owed = [name for name, due in (("its codeteam2 loops", loops), ("its landing runners", runners is None or runners),
                                   ("the build queue", buildq is not None)) if due]
    if not owed:
        return ""
    listed = owed[0] if len(owed) == 1 else f"{', '.join(owed[:-1])} and {owed[-1]}"
    return f" and restart {listed}, since their code may have changed"


def after_promote(ports: LandingPorts, team: Team, old: str, new: str) -> None:
    """Restart what runs the programs a promote changed. Only a checkout of codeteam's tools has any: this one, or a
    fork whose runners and loops other teams run (codeteam-jj's: D413, Orc-Codeteam-jj #4589, D544), so a product's
    promote does nothing here. The runners and loops are found by the program they run, wherever their manifests
    live. Lanes and the build queue are this checkout's own: a fork's promote leaves them to the fork."""
    if not is_file(team.repo / "bin" / "codeteam-land", ports=ports):
        return
    files = out(ports, team.repo, "diff", "--name-only", old, new).splitlines()
    if own_checkout(ports, team):
        refresh_team_lanes(ports, team, files, new)
    targets = restart_targets(ports, files, team.repo)
    if targets["runners"]:
        request_runner_restarts(ports, team, new)
    if targets["loops"]:
        restart_repo_loops(ports, team, new)
    if targets["buildq"] and own_checkout(ports, team):
        runs = ports.program_modules(team.repo, "bin/codeteam-buildq")
        request_buildq_restart(ports, ports.buildq_dir(), new, buildq_restart_files(files, runs))
