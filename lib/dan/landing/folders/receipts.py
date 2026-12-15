from __future__ import annotations

from pathlib import Path

from dan.manifest.reader import runs_ccjin
from dan.ports.landing import LandingPorts
from dan.zone.storage import is_file


def carry_receipts(ports: LandingPorts, team, rec: dict) -> None:
    """Put the ccjin receipts a request folder holds uncommitted (new, changed or deleted) into the request's
    commits. Receipts are work and ride the request's commits to the zone (S-92), so join must not refuse them as
    uncommitted. A team whose root files lack jin.toml (the marker of a team that runs ccjin, §5) costs no call. When
    every path git's status lists (modified, new or deleted) is under validation/jin/, they are saved with one
    `ccwuji save receipts` naming each path, as a `receipts` commit that join brings with the request's commits.
    ccwuji's save commits every changed path that passes its checks, named or not (Wuji SPEC-cli 02), so a folder
    holding any other change is not saved and is left for join to refuse; with no change there is no save. A refused
    save raises the seam's JjError."""
    if not runs_ccjin(team):
        return
    tree = Path(rec["tree"])
    status = ports.history_report(["status", "--porcelain", "-uall", "--no-renames"], tree).stdout.splitlines()
    receipts = [line[3:] for line in status if line[3:].startswith("validation/jin/")]
    if receipts and len(receipts) == len(status):
        ports.history.save_paths(tree, receipts, "receipts")


def receipt_files(ports: LandingPorts, folder: Path) -> dict[str, bytes]:
    """{path relative to folder: content} for every file on disk under folder's validation/jin/, tracked or not:
    ccjin writes its receipts untracked, so a capture reads the disk, never git (SPEC-tatertot-stage5 §2, "A receipts
    file set"). A folder without validation/jin/ has none."""
    receipts = folder / "validation" / "jin"
    return {path.relative_to(folder).as_posix(): ports.files.read_bytes(path)
            for path in sorted(ports.files.walk_files(receipts)) if is_file(path, ports=ports)}


def receipts_file_set(before: dict[str, bytes], after: dict[str, bytes]) -> dict[str, bytes | None]:
    """The receipts file set from two receipt_files captures (SPEC-tatertot-stage5 §2, "A receipts file set"): each
    path new or changed in after with its content, and each path gone from after with None."""
    changed = {path: content for path, content in after.items() if before.get(path) != content}
    return {**changed, **{path: None for path in before if path not in after}}


def replay_receipts(ports: LandingPorts, folder: Path, file_set: dict[str, bytes | None]) -> None:
    """Replay a receipts file set (receipts_file_set) in folder: write each new or changed file, its folders made,
    and delete each removed file only if it is still there. A receipt's name is its content's hash, so replaying a
    set twice, or onto a folder that already holds part of it, changes nothing more (SPEC-tatertot-stage5 §2)."""
    for path, content in file_set.items():
        target = folder / path
        if content is None:
            ports.files.remove(target, missing_ok=True)
            continue
        ports.files.ensure_folder(target.parent)
        ports.files.write(target, content)
